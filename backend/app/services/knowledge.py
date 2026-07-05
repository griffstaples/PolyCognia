import json
import math
from sqlmodel import Session, select
from app.models import (
    Topic, KnowledgeNode, KnowledgeEdge, TopicConceptLink,
    UserKnowledge, utcnow,
)
from app.services.llm import chat_structured, CONCEPT_MATCHING_SYSTEM, CONCEPT_MATCHING_SCHEMA


# ── Decay Formula ──────────────────────────────────────────

def effective_mastery(stored_mastery: float, stability: float, days_since_review: float) -> float:
    """Compute decayed mastery using an exponential forgetting curve.

    stability is the half-life in days: when days_since_review == stability,
    the returned value is stored_mastery * 0.5.
    """
    if days_since_review <= 0 or stability <= 0:
        return stored_mastery
    decay = math.exp(-days_since_review * math.log(2) / stability)
    return stored_mastery * decay


def get_effective_mastery(uk: UserKnowledge) -> float:
    """Convenience wrapper that computes effective mastery from a UserKnowledge record."""
    if uk.created_at is None:
        return 0.0
    now = utcnow()
    created = uk.created_at
    # SQLite returns naive datetimes; ensure both sides match
    if created.tzinfo is None:
        from datetime import timezone
        created = created.replace(tzinfo=timezone.utc)
    days = (now - created).total_seconds() / 86400
    return effective_mastery(uk.mastery_score, uk.stability, days)


def is_due_for_review(uk: UserKnowledge, threshold: float = 0.5) -> bool:
    """A concept is due when its effective mastery drops below threshold."""
    return get_effective_mastery(uk) < threshold


# ── Latest Record Query ───────────────────────────────────

def get_latest_knowledge(node_id: int, db: Session) -> UserKnowledge | None:
    """Get the most recent UserKnowledge record for a given concept."""
    return db.exec(
        select(UserKnowledge)
        .where(UserKnowledge.node_id == node_id)
        .order_by(UserKnowledge.created_at.desc())
    ).first()


def get_all_latest_knowledge(db: Session) -> list[UserKnowledge]:
    """Get the most recent UserKnowledge record for each concept the user has studied."""
    all_records = db.exec(
        select(UserKnowledge).order_by(UserKnowledge.created_at.desc())
    ).all()
    seen = set()
    latest = []
    for uk in all_records:
        if uk.node_id not in seen:
            seen.add(uk.node_id)
            latest.append(uk)
    return latest


# ── Knowledge Helpers ──────────────────────────────────────

def get_or_create_knowledge_for_topic(topic_id: int, db: Session) -> tuple[UserKnowledge, KnowledgeNode]:
    """Resolve topic -> concept -> latest user knowledge, creating lazily if needed.

    Returns (UserKnowledge, KnowledgeNode). Creates KnowledgeNode + TopicConceptLink
    if the topic has no linked concept yet (fallback for topics created before
    the concept matching system was added).
    """
    # Find existing link
    link = db.exec(
        select(TopicConceptLink).where(TopicConceptLink.topic_id == topic_id)
    ).first()

    if link:
        node = db.get(KnowledgeNode, link.node_id)
    else:
        # Lazy creation: topic has no linked concept yet
        topic = db.get(Topic, topic_id)
        node = KnowledgeNode(name=topic.title, description=topic.description)
        db.add(node)
        db.commit()
        db.refresh(node)
        link = TopicConceptLink(topic_id=topic_id, node_id=node.id)
        db.add(link)
        db.commit()

    # Get latest UserKnowledge or create initial record
    uk = get_latest_knowledge(node.id, db)
    if not uk:
        uk = UserKnowledge(node_id=node.id)
        db.add(uk)
        db.commit()
        db.refresh(uk)

    return uk, node


def update_knowledge_from_quiz(
    node_id: int, composite_score: float, weak_points: list[str], db: Session
) -> UserKnowledge:
    """Create a new UserKnowledge record after a quiz attempt.

    The new record captures the updated mastery state as a snapshot,
    preserving the previous record as history.
    """
    prev = get_latest_knowledge(node_id, db)

    # Compute new values from previous state (or defaults)
    prev_mastery = prev.mastery_score if prev else 0.0
    prev_stability = prev.stability if prev else 1.0
    prev_count = prev.review_count if prev else 0
    prev_weak = prev.weak_points if prev else []

    # Weighted moving average for mastery
    new_mastery = 0.6 * prev_mastery + 0.4 * composite_score

    # Update weak points
    all_weak = list(set(prev_weak + weak_points))
    if composite_score > 0.8:
        all_weak = [w for w in all_weak if w in weak_points]

    # Spaced repetition: update stability (half-life)
    if composite_score >= 0.7:
        new_stability = min(prev_stability * 2.5, 365)
    elif composite_score >= 0.4:
        new_stability = max(prev_stability * 0.8, 0.5)
    else:
        new_stability = 0.5

    # Create new snapshot record
    uk = UserKnowledge(
        node_id=node_id,
        mastery_score=new_mastery,
        stability=new_stability,
        review_count=prev_count + 1,
        weak_points_json=json.dumps(all_weak),
    )
    db.add(uk)
    db.commit()
    db.refresh(uk)
    return uk


def format_next_review(stability: float) -> str:
    """Human-readable string for when the next review is expected."""
    days = stability  # stability IS the half-life, so review is due in ~stability days
    if days < 1:
        return "later today"
    elif days < 2:
        return "tomorrow"
    elif days < 7:
        return f"in {int(days)} days"
    elif days < 30:
        return f"in {int(days / 7)} weeks"
    else:
        return f"in {int(days / 30)} months"


# ── LLM Concept Matching ──────────────────────────────────

def _get_leaf_topics(curriculum_id: int, db: Session) -> list[Topic]:
    """Get leaf topics (no children) for a curriculum."""
    all_topics = db.exec(
        select(Topic).where(Topic.curriculum_id == curriculum_id)
    ).all()
    parent_ids = {t.parent_id for t in all_topics if t.parent_id is not None}
    return [t for t in all_topics if t.id not in parent_ids]


def match_topics_to_concepts(curriculum_id: int, db: Session) -> None:
    """Match curriculum topics to existing or new KnowledgeNodes via LLM."""
    leaf_topics = _get_leaf_topics(curriculum_id, db)
    if not leaf_topics:
        return

    # Get existing nodes
    existing_nodes = db.exec(select(KnowledgeNode)).all()
    existing_list = [
        {"id": n.id, "name": n.name, "description": n.description}
        for n in existing_nodes
    ]

    # Batch topics (up to 20 per call)
    batch_size = 20
    for i in range(0, len(leaf_topics), batch_size):
        batch = leaf_topics[i:i + batch_size]
        topics_list = [
            {"slug": t.slug, "title": t.title, "description": t.description}
            for t in batch
        ]

        prompt = (
            f"Match these curriculum topics to existing knowledge concepts, "
            f"or propose new concepts if no match exists.\n\n"
            f"Curriculum topics:\n{json.dumps(topics_list, indent=2)}\n\n"
            f"Existing knowledge concepts:\n{json.dumps(existing_list, indent=2)}"
        )

        result = chat_structured(
            messages=[{"role": "user", "content": prompt}],
            system=CONCEPT_MATCHING_SYSTEM,
            schema=CONCEPT_MATCHING_SCHEMA,
            schema_name="concept_matching",
        )

        # Build slug -> topic lookup
        slug_to_topic = {t.slug: t for t in batch}

        for match in result.get("matches", []):
            topic = slug_to_topic.get(match["topic_slug"])
            if not topic:
                continue

            # Skip if link already exists
            existing_link = db.exec(
                select(TopicConceptLink).where(TopicConceptLink.topic_id == topic.id)
            ).first()
            if existing_link:
                continue

            if match.get("matched_node_id") is not None:
                # Link to existing node
                node_id = match["matched_node_id"]
                # Verify node exists
                if db.get(KnowledgeNode, node_id):
                    link = TopicConceptLink(
                        topic_id=topic.id,
                        node_id=node_id,
                        relevance=match.get("relevance", 1.0),
                    )
                    db.add(link)
            else:
                # Create new node
                node = KnowledgeNode(
                    name=match.get("new_node_name", topic.title),
                    description=match.get("new_node_description", topic.description),
                )
                db.add(node)
                db.commit()
                db.refresh(node)

                link = TopicConceptLink(
                    topic_id=topic.id,
                    node_id=node.id,
                    relevance=match.get("relevance", 1.0),
                )
                db.add(link)

                # Add to existing list for subsequent batches
                existing_list.append(
                    {"id": node.id, "name": node.name, "description": node.description}
                )

        db.commit()

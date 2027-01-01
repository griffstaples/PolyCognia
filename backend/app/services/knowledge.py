"""The knowledge model: what the user knows about each concept, and when to review it.

For each concept we keep a series of UserKnowledge snapshots (newest = current):
  mastery_score  0-1, how well they understood it at the last assessment
  stability      memory half-life in days. It grows after good answers and shrinks
                 after bad ones. It doubles as the review interval.
  strengths / weak_points   short phrases kept up to date by the grader

Two derived values:
  retention      = 0.5 ** (days since review / stability). Estimated chance they still remember.
  effective mastery = mastery_score * retention. What we show in the UI.
A concept is due for review once `stability` days have passed since the last review.
"""
import json
from datetime import timezone

from sqlmodel import Session, select

from app.models import Topic, KnowledgeNode, TopicConceptLink, UserKnowledge, utcnow
from app.services.llm import ask_json, CONCEPT_MATCHING_SYSTEM, CONCEPT_MATCHING_SCHEMA


# ── Reading the current state ──────────────────────────────

def days_since_review(uk: UserKnowledge) -> float:
    reviewed = uk.last_reviewed_at or uk.created_at
    if reviewed.tzinfo is None:  # SQLite hands back naive datetimes
        reviewed = reviewed.replace(tzinfo=timezone.utc)
    return (utcnow() - reviewed).total_seconds() / 86400


def retention(uk: UserKnowledge) -> float:
    return 0.5 ** (days_since_review(uk) / max(uk.stability, 0.1))


def get_effective_mastery(uk: UserKnowledge) -> float:
    return uk.mastery_score * retention(uk)


def is_due(uk: UserKnowledge) -> bool:
    return days_since_review(uk) >= uk.stability


def days_until_due(uk: UserKnowledge) -> float:
    return uk.stability - days_since_review(uk)


def format_days(days: float) -> str:
    if days <= 0:
        return "now"
    if days < 1:
        return "later today"
    if days < 2:
        return "tomorrow"
    if days < 14:
        return f"in {int(days)} days"
    if days < 60:
        return f"in {int(days / 7)} weeks"
    return f"in {int(days / 30)} months"


def get_latest_knowledge(node_id: int, db: Session) -> UserKnowledge | None:
    return db.exec(
        select(UserKnowledge)
        .where(UserKnowledge.node_id == node_id)
        .order_by(UserKnowledge.created_at.desc())
    ).first()


def get_all_latest_knowledge(db: Session) -> list[UserKnowledge]:
    """The newest snapshot for every concept."""
    rows = db.exec(select(UserKnowledge).order_by(UserKnowledge.created_at.desc())).all()
    latest = {}
    for uk in rows:
        latest.setdefault(uk.node_id, uk)
    return list(latest.values())


def get_node_for_topic(topic_id: int, db: Session) -> KnowledgeNode:
    """The concept a topic teaches. Creates one if concept matching never linked it."""
    link = db.exec(select(TopicConceptLink).where(TopicConceptLink.topic_id == topic_id)).first()
    if link:
        return db.get(KnowledgeNode, link.node_id)

    topic = db.get(Topic, topic_id)
    node = KnowledgeNode(name=topic.title, description=topic.description)
    db.add(node)
    db.commit()
    db.refresh(node)
    db.add(TopicConceptLink(topic_id=topic_id, node_id=node.id))
    db.commit()
    return node


def describe_knowledge(uk: UserKnowledge | None) -> str:
    """What we know about the learner on one concept, as text for an LLM prompt."""
    if uk is None or (uk.review_count == 0 and not uk.strengths and not uk.weak_points):
        return "Not assessed yet."
    return (
        f"Mastery: {uk.mastery_score:.0%} after {uk.review_count} review(s)\n"
        f"Strengths: {json.dumps(uk.strengths)}\n"
        f"Weak points: {json.dumps(uk.weak_points)}"
    )


# ── Updating after an exam question or homework ─────────────

def record_assessment(
    node_id: int,
    score: float,  # 0-1
    strengths: list[str],
    weak_points: list[str],
    db: Session,
    is_review: bool = True,
) -> UserKnowledge:
    """Save a new knowledge snapshot after the user was graded on this concept.

    is_review=True  (oral exam): this was a memory test, so also update the review
                    schedule and restart the forgetting clock.
    is_review=False (homework): done untimed with notes allowed, so it updates mastery
                    and strengths/gaps but leaves the review schedule alone.
    """
    prev = get_latest_knowledge(node_id, db)
    prev_mastery = prev.mastery_score if prev else 0.0
    prev_stability = max(prev.stability, 1.0) if prev else 1.0  # 1 day minimum to grow from
    prev_count = prev.review_count if prev else 0
    prev_reviewed_at = (prev.last_reviewed_at or prev.created_at) if prev else None

    # Blend the new score into mastery. The first assessment counts fully; later
    # ones count less, but never under 35% so mastery can still move quickly.
    weight = max(1 / (prev_count + 1), 0.35)
    mastery = prev_mastery + weight * (score - prev_mastery)

    if is_review:
        if score >= 0.7:
            stability = min(prev_stability * 2.5, 180)  # solid: wait much longer
        elif score >= 0.4:
            stability = prev_stability * 1.2  # shaky: wait a little longer
        else:
            stability = 1.0  # didn't know it: review tomorrow
        review_count = prev_count + 1
        reviewed_at = utcnow()
    else:
        stability, review_count, reviewed_at = prev_stability, prev_count, prev_reviewed_at

    uk = UserKnowledge(
        node_id=node_id,
        mastery_score=mastery,
        stability=stability,
        review_count=review_count,
        strengths_json=json.dumps(strengths),
        weak_points_json=json.dumps(weak_points),
        last_reviewed_at=reviewed_at,
    )
    db.add(uk)
    db.commit()
    db.refresh(uk)
    return uk


def mark_studied(node_id: int, db: Session) -> None:
    """After a lecture: put the concept in the review queue if it isn't already."""
    if get_latest_knowledge(node_id, db) is None:
        # stability=0 means "due right away", so it shows up for the next exam.
        db.add(UserKnowledge(node_id=node_id, mastery_score=0.1, stability=0.0))
        db.commit()


# ── Linking curriculum topics to concepts ──────────────────

def match_topics_to_concepts(curriculum_id: int, db: Session) -> None:
    """Ask the LLM which concept each not-yet-linked leaf topic teaches, reusing
    existing concepts (from any curriculum) where possible."""
    topics = db.exec(select(Topic).where(Topic.curriculum_id == curriculum_id)).all()
    parent_ids = {t.parent_id for t in topics}
    linked_ids = set(db.exec(select(TopicConceptLink.topic_id)).all())
    unlinked_leaves = [t for t in topics if t.id not in parent_ids and t.id not in linked_ids]

    concepts = [{"id": n.id, "name": n.name, "description": n.description}
                for n in db.exec(select(KnowledgeNode)).all()]

    for i in range(0, len(unlinked_leaves), 20):  # 20 topics per LLM call
        batch = {t.slug: t for t in unlinked_leaves[i:i + 20]}
        prompt = (
            "Curriculum topics:\n"
            + json.dumps([{"slug": t.slug, "title": t.title, "description": t.description}
                          for t in batch.values()], indent=2)
            + "\n\nExisting concepts:\n" + json.dumps(concepts, indent=2)
        )
        result = ask_json(prompt, CONCEPT_MATCHING_SYSTEM, CONCEPT_MATCHING_SCHEMA)

        for match in result["matches"]:
            topic = batch.pop(match["topic_slug"], None)  # pop: ignore duplicates
            if topic is None:
                continue
            node_id = match["matched_node_id"]
            if node_id is None or db.get(KnowledgeNode, node_id) is None:
                node = KnowledgeNode(name=match["new_node_name"] or topic.title,
                                     description=match["new_node_description"])
                db.add(node)
                db.commit()
                db.refresh(node)
                node_id = node.id
                concepts.append({"id": node.id, "name": node.name, "description": node.description})
            db.add(TopicConceptLink(topic_id=topic.id, node_id=node_id, relevance=match["relevance"]))
        db.commit()

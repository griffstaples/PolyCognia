"""Curricula: generate one from a short description, view it, revise it in plain language."""
import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import get_current_user
from app.database import get_session
from app.models import Curriculum, Topic, TopicConceptLink
from app.services.knowledge import match_topics_to_concepts
from app.services.llm import ask_json, CURRICULUM_SYSTEM, CURRICULUM_REVISE_SYSTEM, CURRICULUM_SCHEMA

router = APIRouter(prefix="/api/curricula", tags=["curricula"], dependencies=[Depends(get_current_user)])


class CurriculumOut(BaseModel):
    id: int
    title: str
    description: str
    created_at: str


class TopicOut(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    importance: str
    estimated_hours: float | None
    difficulty: int | None
    prerequisites: list[str]
    outcomes: list[str]
    children: list["TopicOut"] = []


@router.get("", response_model=list[CurriculumOut])
def list_curricula(db: Session = Depends(get_session)):
    rows = db.exec(select(Curriculum).order_by(Curriculum.created_at.desc())).all()
    return [_curriculum_out(c) for c in rows]


@router.get("/{curriculum_id}", response_model=CurriculumOut)
def get_curriculum(curriculum_id: int, db: Session = Depends(get_session)):
    return _curriculum_out(_get_or_404(curriculum_id, db))


@router.get("/{curriculum_id}/topics", response_model=list[TopicOut])
def get_topics(curriculum_id: int, db: Session = Depends(get_session)):
    """The topic tree (a list of root topics, each with nested children)."""
    topics = db.exec(select(Topic).where(Topic.curriculum_id == curriculum_id).order_by(Topic.order)).all()
    by_id = {t.id: TopicOut(
        id=t.id, slug=t.slug, title=t.title, description=t.description,
        importance=t.importance, estimated_hours=t.estimated_hours, difficulty=t.difficulty,
        prerequisites=t.prerequisites, outcomes=t.outcomes,
    ) for t in topics}
    roots = []
    for t in topics:
        if t.parent_id in by_id:
            by_id[t.parent_id].children.append(by_id[t.id])
        else:
            roots.append(by_id[t.id])
    return roots


@router.delete("/{curriculum_id}")
def delete_curriculum(curriculum_id: int, db: Session = Depends(get_session)):
    """Deletes the curriculum and its topics. What the user learned (knowledge
    nodes and their history) is kept, since concepts can be shared across curricula."""
    curriculum = _get_or_404(curriculum_id, db)
    for topic in db.exec(select(Topic).where(Topic.curriculum_id == curriculum_id)).all():
        _delete_topic(topic, db)
    db.delete(curriculum)
    db.commit()
    return {"ok": True}


# ── Generate and revise ─────────────────────────────────────

class GenerateRequest(BaseModel):
    goal: str  # free text: what they want to learn, why, their background, etc.


class ReviseRequest(BaseModel):
    instruction: str  # e.g. "go deeper on routing, drop the history section"


@router.post("/generate", response_model=CurriculumOut)
def generate_curriculum(req: GenerateRequest, db: Session = Depends(get_session)):
    data = ask_json(req.goal, CURRICULUM_SYSTEM, CURRICULUM_SCHEMA, max_tokens=16384)

    curriculum = Curriculum(title=data["title"], description=data["description"])
    db.add(curriculum)
    db.commit()
    db.refresh(curriculum)

    _save_topic_tree(curriculum, data["topics"], db)
    match_topics_to_concepts(curriculum.id, db)
    return _curriculum_out(curriculum)


@router.post("/{curriculum_id}/revise", response_model=CurriculumOut)
def revise_curriculum(curriculum_id: int, req: ReviseRequest, db: Session = Depends(get_session)):
    curriculum = _get_or_404(curriculum_id, db)
    current = {
        "title": curriculum.title,
        "description": curriculum.description,
        "topics": [_as_llm_json(t) for t in get_topics(curriculum_id, db)],
    }
    prompt = f"Current curriculum:\n{json.dumps(current, indent=1)}\n\nRequested change:\n{req.instruction}"
    data = ask_json(prompt, CURRICULUM_REVISE_SYSTEM, CURRICULUM_SCHEMA, max_tokens=16384)

    curriculum.title = data["title"]
    curriculum.description = data["description"]
    db.add(curriculum)
    _save_topic_tree(curriculum, data["topics"], db)
    match_topics_to_concepts(curriculum.id, db)
    return _curriculum_out(curriculum)


# ── Helpers ─────────────────────────────────────────────────

def _save_topic_tree(curriculum: Curriculum, tree: list[dict], db: Session) -> None:
    """Make the curriculum's topics match `tree` (the LLM's JSON).

    Topics are matched by slug: existing ones are updated in place (so their
    concept links, and therefore the user's progress, survive a revision), new
    slugs are inserted, and topics no longer in the tree are deleted.
    """
    existing = {t.slug: t for t in db.exec(select(Topic).where(Topic.curriculum_id == curriculum.id)).all()}
    seen = set()

    def save(nodes: list[dict], parent_id: int | None):
        for position, node in enumerate(nodes):
            if node["id"] in seen:  # the LLM repeated a slug; keep the first one
                continue
            seen.add(node["id"])
            topic = existing.get(node["id"]) or Topic(curriculum_id=curriculum.id, slug=node["id"], title="")
            topic.parent_id = parent_id
            topic.order = position
            topic.title = node["title"]
            topic.description = node["description"]
            topic.importance = node["importance"]
            topic.difficulty = node["difficulty"]
            topic.estimated_hours = node["estimated_hours"]
            topic.prerequisites_json = json.dumps(node["prerequisites"])
            topic.outcomes_json = json.dumps(node["outcomes"])
            db.add(topic)
            db.commit()
            db.refresh(topic)
            save(node["children"], topic.id)

    save(tree, None)

    for slug, topic in existing.items():
        if slug not in seen:
            _delete_topic(topic, db)
    db.commit()


def _as_llm_json(topic: TopicOut) -> dict:
    """A topic in the same shape the LLM produces (slug goes in "id")."""
    fields = topic.model_dump(exclude={"id", "slug", "children"})
    return {"id": topic.slug, **fields, "children": [_as_llm_json(c) for c in topic.children]}


def _delete_topic(topic: Topic, db: Session) -> None:
    for link in db.exec(select(TopicConceptLink).where(TopicConceptLink.topic_id == topic.id)).all():
        db.delete(link)
    db.delete(topic)


def _get_or_404(curriculum_id: int, db: Session) -> Curriculum:
    curriculum = db.get(Curriculum, curriculum_id)
    if not curriculum:
        raise HTTPException(404, "Curriculum not found")
    return curriculum


def _curriculum_out(c: Curriculum) -> CurriculumOut:
    return CurriculumOut(id=c.id, title=c.title, description=c.description, created_at=c.created_at.isoformat())

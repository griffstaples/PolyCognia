"""Read-only overviews: dashboard stats and the knowledge model."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import get_current_user
from app.database import get_session
from app.models import Curriculum, KnowledgeNode, Topic, TopicConceptLink
from app.services.knowledge import (
    days_until_due, format_days, get_all_latest_knowledge, get_effective_mastery, is_due,
)

router = APIRouter(prefix="/api", tags=["dashboard"], dependencies=[Depends(get_current_user)])


class ConceptOut(BaseModel):
    node_id: int
    name: str
    topic_id: int | None  # a topic that teaches this concept (to start an exam on it)
    curriculum_title: str
    mastery: float  # effective mastery (after forgetting)
    review_count: int
    due: bool
    next_review: str
    strengths: list[str]
    weak_points: list[str]


class CurriculumStats(BaseModel):
    id: int
    title: str
    topic_count: int
    studied_count: int
    mastery: float


class DashboardOut(BaseModel):
    concepts_due: int
    concepts_studied: int
    curricula: list[CurriculumStats]


@router.get("/knowledge", response_model=list[ConceptOut])
def list_knowledge(db: Session = Depends(get_session)):
    """Every concept the user has engaged with, most urgent first."""
    result = []
    for uk in get_all_latest_knowledge(db):
        node = db.get(KnowledgeNode, uk.node_id)
        link = db.exec(select(TopicConceptLink).where(TopicConceptLink.node_id == uk.node_id)).first()
        topic = db.get(Topic, link.topic_id) if link else None
        curriculum = db.get(Curriculum, topic.curriculum_id) if topic else None
        result.append(ConceptOut(
            node_id=uk.node_id,
            name=node.name if node else "?",
            topic_id=topic.id if topic else None,
            # Concepts without a curriculum topic came from free play.
            curriculum_title=curriculum.title if curriculum else "Free play",
            mastery=round(get_effective_mastery(uk), 3),
            review_count=uk.review_count,
            due=is_due(uk),
            next_review=format_days(days_until_due(uk)),
            strengths=uk.strengths,
            weak_points=uk.weak_points,
        ))
    result.sort(key=lambda c: (not c.due, c.mastery))
    return result


@router.get("/dashboard", response_model=DashboardOut)
def get_dashboard(db: Session = Depends(get_session)):
    knowledge = {uk.node_id: uk for uk in get_all_latest_knowledge(db)}
    links = db.exec(select(TopicConceptLink)).all()

    curricula = []
    for c in db.exec(select(Curriculum).order_by(Curriculum.created_at.desc())).all():
        topic_ids = set(db.exec(select(Topic.id).where(Topic.curriculum_id == c.id)).all())
        node_ids = {link.node_id for link in links if link.topic_id in topic_ids and link.node_id in knowledge}
        masteries = [get_effective_mastery(knowledge[n]) for n in node_ids]
        curricula.append(CurriculumStats(
            id=c.id, title=c.title, topic_count=len(topic_ids), studied_count=len(node_ids),
            mastery=round(sum(masteries) / len(masteries), 2) if masteries else 0.0,
        ))

    return DashboardOut(
        concepts_due=sum(1 for uk in knowledge.values() if is_due(uk)),
        concepts_studied=len(knowledge),
        curricula=curricula,
    )

from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import Curriculum, Topic, TopicConceptLink
from app.services.knowledge import get_effective_mastery, get_all_latest_knowledge

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])


class DashboardStats(BaseModel):
    total_curricula: int
    total_topics: int
    topics_studied: int
    topics_due: int
    average_mastery: float
    curricula: list[dict]


@router.get("", response_model=DashboardStats)
def get_dashboard(db: Session = Depends(get_session)):
    curricula = db.exec(select(Curriculum)).all()
    all_topics = db.exec(select(Topic)).all()
    all_uk = get_all_latest_knowledge(db)
    all_links = db.exec(select(TopicConceptLink)).all()

    # Compute effective mastery for all knowledge records
    eff_masteries = {uk.node_id: get_effective_mastery(uk) for uk in all_uk}

    topics_due = sum(1 for eff in eff_masteries.values() if eff < 0.5)
    avg_mastery = (
        sum(eff_masteries.values()) / len(eff_masteries)
        if eff_masteries else 0.0
    )

    # Build node_id -> topic_ids mapping
    node_to_topics = {}
    for link in all_links:
        node_to_topics.setdefault(link.node_id, []).append(link.topic_id)

    curricula_info = []
    for c in curricula:
        topic_ids = {t.id for t in all_topics if t.curriculum_id == c.id}
        # Find knowledge records linked to this curriculum's topics
        relevant_nodes = [
            node_id for node_id, t_ids in node_to_topics.items()
            if any(tid in topic_ids for tid in t_ids)
        ]
        relevant_eff = [eff_masteries[nid] for nid in relevant_nodes if nid in eff_masteries]
        c_mastery = sum(relevant_eff) / len(relevant_eff) if relevant_eff else 0.0
        curricula_info.append({
            "id": c.id,
            "title": c.title,
            "topic_count": len(topic_ids),
            "studied_count": len(relevant_eff),
            "mastery": round(c_mastery, 2),
        })

    return DashboardStats(
        total_curricula=len(curricula),
        total_topics=len(all_topics),
        topics_studied=len(all_uk),
        topics_due=topics_due,
        average_mastery=round(avg_mastery, 2),
        curricula=curricula_info,
    )

from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import Curriculum, Topic, UserTopicRecord, utcnow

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
    all_records = db.exec(select(UserTopicRecord)).all()
    now = utcnow()

    topics_due = sum(1 for r in all_records if r.next_review_at.replace(tzinfo=now.tzinfo) <= now)
    avg_mastery = (
        sum(r.mastery_score for r in all_records) / len(all_records)
        if all_records else 0.0
    )

    curricula_info = []
    for c in curricula:
        topics = [t for t in all_topics if t.curriculum_id == c.id]
        records = [r for r in all_records if r.topic_id in {t.id for t in topics}]
        c_mastery = (
            sum(r.mastery_score for r in records) / len(records)
            if records else 0.0
        )
        curricula_info.append({
            "id": c.id,
            "title": c.title,
            "topic_count": len(topics),
            "studied_count": len(records),
            "mastery": round(c_mastery, 2),
        })

    return DashboardStats(
        total_curricula=len(curricula),
        total_topics=len(all_topics),
        topics_studied=len(all_records),
        topics_due=topics_due,
        average_mastery=round(avg_mastery, 2),
        curricula=curricula_info,
    )

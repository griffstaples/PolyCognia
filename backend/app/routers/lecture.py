"""Lectures: a tutoring conversation about one topic."""
import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import get_current_user
from app.database import get_session
from app.models import ChatMessage, ChatSession, Topic, utcnow
from app.services.knowledge import describe_knowledge, get_latest_knowledge, get_node_for_topic, mark_studied
from app.services.llm import LECTURE_SYSTEM, chat

router = APIRouter(prefix="/api/lecture", tags=["lecture"], dependencies=[Depends(get_current_user)])


class LectureChatRequest(BaseModel):
    message: str
    topic_id: int
    session_id: int | None = None


class LectureChatResponse(BaseModel):
    reply: str
    session_id: int


@router.get("/topic/{topic_id}")
def get_lecture_topic(topic_id: int, db: Session = Depends(get_session)):
    topic = _get_topic_or_404(topic_id, db)
    return {"id": topic.id, "title": topic.title, "description": topic.description}


@router.post("/chat", response_model=LectureChatResponse)
def lecture_chat(req: LectureChatRequest, db: Session = Depends(get_session)):
    topic = _get_topic_or_404(req.topic_id, db)

    if req.session_id:
        session = db.get(ChatSession, req.session_id)
        if not session:
            raise HTTPException(404, "Session not found")
    else:
        session = ChatSession(session_type="lecture", topic_id=topic.id,
                              curriculum_id=topic.curriculum_id, title=f"Lecture: {topic.title}")
        db.add(session)
        db.commit()
        db.refresh(session)

    db.add(ChatMessage(session_id=session.id, role="user", content=req.message))
    db.commit()

    # Prerequisites are stored as slugs of other topics in the same curriculum.
    prereq_titles = db.exec(select(Topic.title).where(
        Topic.curriculum_id == topic.curriculum_id, Topic.slug.in_(topic.prerequisites),
    )).all()
    node = get_node_for_topic(topic.id, db)
    system = (
        f"{LECTURE_SYSTEM}\n"
        f"--- Topic ---\n{topic.title}: {topic.description}\n"
        f"Learning outcomes: {json.dumps(topic.outcomes)}\n"
        f"Prerequisites: {', '.join(prereq_titles) or 'none'}\n"
        f"--- What we know about the learner on this topic ---\n"
        f"{describe_knowledge(get_latest_knowledge(node.id, db))}"
    )

    history = db.exec(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at)
    ).all()
    reply = chat([{"role": m.role, "content": m.content} for m in history], system=system)

    db.add(ChatMessage(session_id=session.id, role="assistant", content=reply))
    session.updated_at = utcnow()
    db.add(session)
    db.commit()
    return LectureChatResponse(reply=reply, session_id=session.id)


@router.post("/mark-studied/{topic_id}")
def mark_topic_studied(topic_id: int, db: Session = Depends(get_session)):
    _get_topic_or_404(topic_id, db)
    mark_studied(get_node_for_topic(topic_id, db).id, db)
    return {"ok": True}


def _get_topic_or_404(topic_id: int, db: Session) -> Topic:
    topic = db.get(Topic, topic_id)
    if not topic:
        raise HTTPException(404, "Topic not found")
    return topic

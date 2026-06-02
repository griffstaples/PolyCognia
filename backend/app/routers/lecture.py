from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import Topic, ChatSession, ChatMessage, UserTopicRecord, utcnow
from app.services.llm import chat_stream, LECTURE_SYSTEM

router = APIRouter(prefix="/api/lecture", tags=["lecture"], dependencies=[Depends(get_current_user)])


class LectureChatRequest(BaseModel):
    message: str
    topic_id: int
    session_id: int | None = None


class LectureChatResponse(BaseModel):
    reply: str
    session_id: int


@router.post("/chat", response_model=LectureChatResponse)
def lecture_chat(req: LectureChatRequest, db: Session = Depends(get_session)):
    topic = db.get(Topic, req.topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Get or create session
    if req.session_id:
        session = db.get(ChatSession, req.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    else:
        session = ChatSession(
            session_type="lecture",
            topic_id=topic.id,
            curriculum_id=topic.curriculum_id,
            title=f"Lecture: {topic.title}",
        )
        db.add(session)
        db.commit()
        db.refresh(session)

    # Save user message
    user_msg = ChatMessage(session_id=session.id, role="user", content=req.message)
    db.add(user_msg)
    db.commit()

    # Build context with topic info
    topic_context = f"Topic: {topic.title}\nDescription: {topic.description}"

    # Get prerequisites info
    prereq_ids = topic.prerequisites
    if prereq_ids:
        prereqs = [db.get(Topic, pid) for pid in prereq_ids]
        prereq_names = [p.title for p in prereqs if p]
        topic_context += f"\nPrerequisites: {', '.join(prereq_names)}"

    system = f"{LECTURE_SYSTEM}\n\n--- Current Topic Context ---\n{topic_context}"

    # Build message history
    all_msgs = db.exec(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)
    ).all()
    messages = [{"role": m.role, "content": m.content} for m in all_msgs if m.role != "system"]

    # Collect streamed response
    chunks = []
    for chunk in chat_stream(messages, system=system):
        chunks.append(chunk)
    reply = "".join(chunks)

    # Save assistant message
    asst_msg = ChatMessage(session_id=session.id, role="assistant", content=reply)
    db.add(asst_msg)
    session.updated_at = utcnow()
    db.commit()

    return LectureChatResponse(reply=reply, session_id=session.id)


@router.post("/mark-studied/{topic_id}")
def mark_topic_studied(topic_id: int, db: Session = Depends(get_session)):
    topic = db.get(Topic, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    record = db.exec(
        select(UserTopicRecord).where(UserTopicRecord.topic_id == topic_id)
    ).first()

    if not record:
        record = UserTopicRecord(
            topic_id=topic_id,
            mastery_score=0.1,  # Studied but not yet tested
            last_reviewed_at=utcnow(),
            next_review_at=utcnow(),  # Available for quiz immediately
        )
        db.add(record)
    else:
        record.last_reviewed_at = utcnow()

    db.commit()
    return {"ok": True}

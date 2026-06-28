import json
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import Curriculum, Topic, ChatSession, ChatMessage, utcnow
from app.services.llm import chat, CURRICULUM_SYSTEM

router = APIRouter(prefix="/api/curricula", tags=["curricula"], dependencies=[Depends(get_current_user)])


class CurriculumOut(BaseModel):
    id: int
    title: str
    description: str
    created_at: str
    topic_count: int = 0


class TopicOut(BaseModel):
    id: int
    title: str
    description: str
    order: int
    parent_id: int | None
    children: list["TopicOut"] = []


@router.get("", response_model=list[CurriculumOut])
def list_curricula(db: Session = Depends(get_session)):
    curricula = db.exec(select(Curriculum).order_by(Curriculum.created_at.desc())).all()
    result = []
    for c in curricula:
        count = db.exec(select(Topic).where(Topic.curriculum_id == c.id)).all()
        result.append(CurriculumOut(
            id=c.id, title=c.title, description=c.description,
            created_at=c.created_at.isoformat(), topic_count=len(count),
        ))
    return result


@router.get("/{curriculum_id}", response_model=CurriculumOut)
def get_curriculum(curriculum_id: int, db: Session = Depends(get_session)):
    c = db.get(Curriculum, curriculum_id)
    if not c:
        raise HTTPException(status_code=404)
    count = db.exec(select(Topic).where(Topic.curriculum_id == c.id)).all()
    return CurriculumOut(
        id=c.id, title=c.title, description=c.description,
        created_at=c.created_at.isoformat(), topic_count=len(count),
    )


@router.get("/{curriculum_id}/topics", response_model=list[TopicOut])
def get_topics(curriculum_id: int, db: Session = Depends(get_session)):
    topics = db.exec(
        select(Topic).where(Topic.curriculum_id == curriculum_id).order_by(Topic.order)
    ).all()

    # Build tree
    by_id = {t.id: TopicOut(id=t.id, title=t.title, description=t.description, order=t.order, parent_id=t.parent_id) for t in topics}
    roots = []
    for t in topics:
        node = by_id[t.id]
        if t.parent_id and t.parent_id in by_id:
            by_id[t.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


@router.delete("/{curriculum_id}")
def delete_curriculum(curriculum_id: int, db: Session = Depends(get_session)):
    c = db.get(Curriculum, curriculum_id)
    if not c:
        raise HTTPException(status_code=404)
    # Delete associated topics
    topics = db.exec(select(Topic).where(Topic.curriculum_id == curriculum_id)).all()
    for t in topics:
        db.delete(t)
    db.delete(c)
    db.commit()
    return {"ok": True}


# ── Chat-based curriculum builder ───────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: int | None = None


class ChatResponse(BaseModel):
    reply: str
    session_id: int
    curriculum_created: bool = False
    curriculum_id: int | None = None


@router.post("/chat", response_model=ChatResponse)
def curriculum_chat(req: ChatRequest, db: Session = Depends(get_session)):
    # Get or create session
    if req.session_id:
        session = db.get(ChatSession, req.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    else:
        session = ChatSession(session_type="curriculum", title="New Curriculum")
        db.add(session)
        db.commit()
        db.refresh(session)

    # Save user message
    user_msg = ChatMessage(session_id=session.id, role="user", content=req.message)
    db.add(user_msg)
    db.commit()

    # Build message history
    all_msgs = db.exec(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)
    ).all()
    messages = [{"role": m.role, "content": m.content} for m in all_msgs if m.role != "system"]

    # Call LLM
    reply = chat(messages, system=CURRICULUM_SYSTEM, max_tokens=10000)

    # Save assistant message
    asst_msg = ChatMessage(session_id=session.id, role="assistant", content=reply)
    db.add(asst_msg)
    session.updated_at = utcnow()
    db.commit()

    # Check if curriculum JSON was generated
    curriculum_created = False
    curriculum_id = None
    match = re.search(r"<curriculum_json>(.*?)</curriculum_json>", reply, re.DOTALL)
    if match:
        try:
            raw = match.group(1).strip()
            # Strip markdown code fences if present (e.g. ```json ... ```)
            raw = re.sub(r"^```\w*\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw).strip()
            data = json.loads(raw)
            curriculum_id = _save_curriculum(data, session, db)
            curriculum_created = True
        except (json.JSONDecodeError, KeyError):
            pass  # LLM didn't produce valid JSON, that's ok

    return ChatResponse(
        reply=reply, session_id=session.id,
        curriculum_created=curriculum_created, curriculum_id=curriculum_id,
    )


def _save_curriculum(data: dict, session: ChatSession, db: Session) -> int:
    curriculum = Curriculum(title=data["title"], description=data.get("description", ""))
    db.add(curriculum)
    db.commit()
    db.refresh(curriculum)

    session.curriculum_id = curriculum.id
    session.title = data["title"]

    def save_topics(topics: list[dict], parent_id: int | None = None):
        for t in topics:
            topic = Topic(
                curriculum_id=curriculum.id,
                parent_id=parent_id,
                title=t["title"],
                description=t.get("description", ""),
                order=t.get("order", 0),
                prerequisites_json=json.dumps(t.get("prerequisites", [])),
                related_json=json.dumps(t.get("related", [])),
            )
            db.add(topic)
            db.commit()
            db.refresh(topic)
            if t.get("children"):
                save_topics(t["children"], topic.id)

    save_topics(data.get("topics", []))
    db.commit()
    return curriculum.id

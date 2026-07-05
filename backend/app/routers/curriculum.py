import json
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import Curriculum, Topic, ChatSession, ChatMessage, utcnow
from app.services.llm import (
    chat, chat_structured,
    CURRICULUM_SYSTEM, CURRICULUM_HIERARCHY_SYSTEM, CURRICULUM_EXPAND_SYSTEM,
    CURRICULUM_HIERARCHY_SCHEMA, CURRICULUM_EXPANDED_SCHEMA,
)
from app.services.knowledge import match_topics_to_concepts

router = APIRouter(prefix="/api/curricula", tags=["curricula"], dependencies=[Depends(get_current_user)])


class CurriculumOut(BaseModel):
    id: int
    title: str
    description: str
    created_at: str
    topic_count: int = 0


class TopicOut(BaseModel):
    id: int
    slug: str
    title: str
    description: str
    order: int
    importance: str
    estimated_hours: float | None
    difficulty: int | None
    prerequisites: list[str]
    outcomes: list[str]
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
    by_id = {t.id: TopicOut(
        id=t.id, slug=t.slug, title=t.title, description=t.description,
        order=t.order, importance=t.importance,
        estimated_hours=t.estimated_hours, difficulty=t.difficulty,
        prerequisites=t.prerequisites, outcomes=t.outcomes,
        parent_id=t.parent_id,
    ) for t in topics}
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


@router.post("/chat", response_model=ChatResponse)
def curriculum_chat(req: ChatRequest, db: Session = Depends(get_session)):
    """Conversational endpoint — no structured output, just discussion."""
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

    # Call LLM (conversational, no structured output)
    reply = chat(messages, system=CURRICULUM_SYSTEM)

    # Save assistant message
    asst_msg = ChatMessage(session_id=session.id, role="assistant", content=reply)
    db.add(asst_msg)
    session.updated_at = utcnow()
    db.commit()

    return ChatResponse(reply=reply, session_id=session.id)


# ── Generate hierarchy (structured output) ──────────────────

class GenerateHierarchyRequest(BaseModel):
    session_id: int


class GenerateHierarchyResponse(BaseModel):
    hierarchy: dict
    session_id: int


@router.post("/generate-hierarchy", response_model=GenerateHierarchyResponse)
def generate_hierarchy(req: GenerateHierarchyRequest, db: Session = Depends(get_session)):
    """Step 1: Generate topic hierarchy using structured output."""
    session = db.get(ChatSession, req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Build context from conversation history
    all_msgs = db.exec(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)
    ).all()

    # Summarize the conversation for the hierarchy generator
    conversation_summary = "\n".join(
        f"{m.role}: {m.content}" for m in all_msgs if m.role != "system"
    )
    prompt = (
        f"Based on the following conversation, generate a comprehensive curriculum hierarchy.\n\n"
        f"{conversation_summary}"
    )

    # Structured output call — guaranteed valid JSON matching the schema
    hierarchy = chat_structured(
        messages=[{"role": "user", "content": prompt}],
        system=CURRICULUM_HIERARCHY_SYSTEM,
        schema=CURRICULUM_HIERARCHY_SCHEMA,
        schema_name="curriculum_hierarchy",
    )

    # Store the hierarchy in chat history so expand can find it
    store_msg = ChatMessage(
        session_id=session.id, role="assistant",
        content=json.dumps(hierarchy),
    )
    db.add(store_msg)
    session.updated_at = utcnow()
    db.commit()

    return GenerateHierarchyResponse(hierarchy=hierarchy, session_id=session.id)


# ── Expand hierarchy (structured output) ────────────────────

class ExpandRequest(BaseModel):
    session_id: int
    hierarchy: dict | None = None  # optionally pass hierarchy directly (e.g. after edits)


class ExpandResponse(BaseModel):
    curriculum_id: int


@router.post("/expand", response_model=ExpandResponse)
def expand_curriculum(req: ExpandRequest, db: Session = Depends(get_session)):
    """Step 2: Expand hierarchy with full details using structured output, then save."""
    session = db.get(ChatSession, req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Use provided hierarchy, or find the most recent one from chat history
    hierarchy_data = req.hierarchy
    if not hierarchy_data:
        all_msgs = db.exec(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at.desc())
        ).all()
        for msg in all_msgs:
            try:
                parsed = json.loads(msg.content)
                if isinstance(parsed, dict) and "title" in parsed and "topics" in parsed:
                    hierarchy_data = parsed
                    break
            except (json.JSONDecodeError, ValueError):
                continue

    if not hierarchy_data:
        raise HTTPException(status_code=400, detail="No hierarchy found. Generate one first.")

    prompt = (
        f"Here is the curriculum hierarchy. Expand ALL topics with full details "
        f"(description, order, importance, estimated_hours, difficulty, prerequisites, outcomes) "
        f"and all children recursively.\n\n"
        f"{json.dumps(hierarchy_data, indent=2)}"
    )

    # Structured output call — guaranteed valid JSON
    expanded = chat_structured(
        messages=[{"role": "user", "content": prompt}],
        system=CURRICULUM_EXPAND_SYSTEM,
        schema=CURRICULUM_EXPANDED_SCHEMA,
        schema_name="curriculum_expanded",
    )

    # Save to database
    curriculum_id = _save_curriculum(expanded, session, db)

    # Match topics to knowledge graph concepts
    match_topics_to_concepts(curriculum_id, db)

    return ExpandResponse(curriculum_id=curriculum_id)


# ── Save curriculum to DB ───────────────────────────────────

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
                slug=t.get("id", ""),
                title=t["title"],
                description=t.get("description", ""),
                order=t.get("order", 0),
                importance=t.get("importance", "core"),
                estimated_hours=t.get("estimated_hours"),
                difficulty=t.get("difficulty"),
                prerequisites_json=json.dumps(t.get("prerequisites", [])),
                related_json=json.dumps(t.get("related", [])),
                outcomes_json=json.dumps(t.get("outcomes", [])),
            )
            db.add(topic)
            db.commit()
            db.refresh(topic)
            if t.get("children"):
                save_topics(t["children"], topic.id)

    save_topics(data.get("topics", []))
    db.commit()
    return curriculum.id

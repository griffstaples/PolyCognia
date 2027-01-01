"""Free play: the chat on the home screen, the main way to use Polycognia.

You say what you want ("I'm prepping for a humanoid robotics interview, quiz me",
"teach me Kalman filters", "what should I work on?") and it teaches, answers questions
about your curricula and progress, and asks questions one at a time. No curriculum needed.

Each turn the LLM returns its reply plus `assessments`: a grade for every question it
just wrapped up (usually zero or one). Each grade names a concept, either one already
in the knowledge model or a new one, and is saved exactly like an exam grade.

  POST /api/freeplay          send a message (starts a new conversation without session_id)
  GET  /api/freeplay          past conversations
  GET  /api/freeplay/{id}     one conversation's messages
"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import get_current_user
from app.database import get_session
from app.models import (
    ChatMessage, ChatSession, Curriculum, HomeworkProblem, KnowledgeNode, Topic, TopicConceptLink, utcnow,
)
from app.services import llm
from app.services.knowledge import (
    days_until_due, format_days, get_all_latest_knowledge, get_effective_mastery, is_due,
    record_assessment,
)

router = APIRouter(prefix="/api/freeplay", tags=["freeplay"], dependencies=[Depends(get_current_user)])

HISTORY_LIMIT = 40  # messages sent to the LLM; older ones are dropped to keep prompts small


class MessageRequest(BaseModel):
    message: str
    session_id: int | None = None


class SavedOut(BaseModel):
    concept: str
    score: float  # 0-10, average of accuracy, depth, clarity
    mastery: float  # 0-1, after this answer
    next_review: str


class MessageOut(BaseModel):
    role: str
    content: str
    saved: list[SavedOut]


class SendResponse(BaseModel):
    session_id: int
    reply: MessageOut


class SessionSummary(BaseModel):
    id: int
    title: str
    updated_at: datetime


class ConversationOut(BaseModel):
    id: int
    title: str
    messages: list[MessageOut]


# ── Endpoints ───────────────────────────────────────────────

@router.post("", response_model=SendResponse)
def send_message(req: MessageRequest, db: Session = Depends(get_session)):
    if req.session_id:
        session = _get_session_or_404(req.session_id, db)
    else:
        title = req.message.strip().splitlines()[0][:80] if req.message.strip() else "Free play"
        session = ChatSession(session_type="freeplay", title=title)
        db.add(session)
        db.commit()
        db.refresh(session)

    db.add(ChatMessage(session_id=session.id, role="user", content=req.message))
    db.commit()

    history = db.exec(
        select(ChatMessage).where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.desc()).limit(HISTORY_LIMIT)
    ).all()
    history.reverse()  # oldest first
    # Rebuilt every turn, so it includes grades saved earlier in this chat.
    system = (llm.FREE_PLAY_SYSTEM + llm.FREE_PLAY_LINKS
              + "\n--- The learner's curricula and homework ---\n" + app_overview(db)
              + "\n\n--- Concepts in the knowledge model ---\n" + learner_profile(db))
    result = llm.chat_json([{"role": m.role, "content": m.content} for m in history],
                           system, llm.FREE_PLAY_SCHEMA)

    saved = [save_concept_grade(a, db) for a in result["assessments"]]
    reply = ChatMessage(session_id=session.id, role="assistant", content=result["reply"],
                        saved_json=json.dumps(saved))
    db.add(reply)
    session.updated_at = utcnow()
    db.add(session)
    db.commit()
    return SendResponse(session_id=session.id, reply=_message_out(reply))


@router.get("", response_model=list[SessionSummary])
def list_conversations(db: Session = Depends(get_session)):
    sessions = db.exec(
        select(ChatSession).where(ChatSession.session_type == "freeplay")
        .order_by(ChatSession.updated_at.desc()).limit(30)
    ).all()
    return [SessionSummary(id=s.id, title=s.title, updated_at=s.updated_at) for s in sessions]


@router.get("/{session_id}", response_model=ConversationOut)
def get_conversation(session_id: int, db: Session = Depends(get_session)):
    session = _get_session_or_404(session_id, db)
    messages = db.exec(
        select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)
    ).all()
    return ConversationOut(id=session.id, title=session.title, messages=[_message_out(m) for m in messages])


# ── Helpers (the connector uses app_overview, learner_profile and save_concept_grade too) ──

def app_overview(db: Session) -> str:
    """The learner's curricula (as topic trees) and open homework, as text for a prompt,
    so the chat can answer "what are my curricula?" or "what should I study next?".
    Each topic shows its id (for links) and the concept it teaches (see learner_profile)."""
    links = {link.topic_id: link.node_id for link in db.exec(select(TopicConceptLink)).all()}
    lines = []
    for c in db.exec(select(Curriculum).order_by(Curriculum.created_at)).all():
        lines.append(f'Curriculum "{c.title}" (curriculum_id {c.id}): {c.description}')
        topics = db.exec(select(Topic).where(Topic.curriculum_id == c.id).order_by(Topic.order)).all()

        def add_children(parent_id, depth):
            for t in topics:
                if t.parent_id == parent_id:
                    concept = f", concept [{links[t.id]}]" if t.id in links else ""
                    lines.append(f"{'  ' * depth}- {t.title} (topic_id {t.id}, {t.importance}{concept})")
                    add_children(t.id, depth + 1)

        add_children(None, 1)

    if not lines:
        lines.append("(no curricula yet)")
    open_homework = db.exec(select(HomeworkProblem).where(HomeworkProblem.score == None)).all()  # noqa: E711
    lines.append(f"Open homework problems: {len(open_homework)}"
                 + "".join(f"\n  - {p.title}" for p in open_homework))
    return "\n".join(lines)


def learner_profile(db: Session) -> str:
    """Every concept in the knowledge model, one line each, with its id so the LLM
    can attach new grades to it. Sending everything is fine for a few hundred
    concepts; past that we'd need to send only the relevant ones."""
    knowledge = {uk.node_id: uk for uk in get_all_latest_knowledge(db)}
    lines = []
    for node in db.exec(select(KnowledgeNode).order_by(KnowledgeNode.name)).all():
        uk = knowledge.get(node.id)
        if uk is None or uk.review_count == 0:
            lines.append(f"[{node.id}] {node.name}: not assessed yet")
            continue
        line = f"[{node.id}] {node.name}: mastery {get_effective_mastery(uk):.0%}"
        if is_due(uk):
            line += ", DUE for review"
        if uk.strengths:
            line += f"; strengths: {'; '.join(uk.strengths)}"
        if uk.weak_points:
            line += f"; gaps: {'; '.join(uk.weak_points)}"
        lines.append(line)
    return "\n".join(lines) or "(nothing yet: this is a new learner)"


def save_concept_grade(assessment: dict, db: Session) -> dict:
    """Save one graded answer to the knowledge model, creating the concept if it's new.

    `assessment` has: concept_id (or None), new_concept_name, new_concept_description,
    accuracy, depth, clarity (0-10), strengths, weak_points.
    Returns a short summary for the UI.
    """
    node = db.get(KnowledgeNode, assessment["concept_id"]) if assessment["concept_id"] else None
    if node is None:
        name = assessment["new_concept_name"].strip() or "Untitled concept"
        # Reuse a concept with the same name rather than creating a duplicate.
        node = next((n for n in db.exec(select(KnowledgeNode)).all() if n.name.lower() == name.lower()), None)
        if node is None:
            node = KnowledgeNode(name=name, description=assessment["new_concept_description"])
            db.add(node)
            db.commit()
            db.refresh(node)

    score = (assessment["accuracy"] + assessment["depth"] + assessment["clarity"]) / 3  # 0-10
    uk = record_assessment(node.id, score / 10, assessment["strengths"], assessment["weak_points"], db)
    return {"concept": node.name, "score": round(score, 1), "mastery": round(uk.mastery_score, 2),
            "next_review": format_days(days_until_due(uk))}


def _get_session_or_404(session_id: int, db: Session) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if not session or session.session_type != "freeplay":
        raise HTTPException(404, "Conversation not found")
    return session


def _message_out(m: ChatMessage) -> MessageOut:
    return MessageOut(role=m.role, content=m.content, saved=[SavedOut(**s) for s in m.saved])

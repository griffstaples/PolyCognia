import json
import re
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import (
    Topic, ChatSession, ChatMessage, UserTopicRecord,
    QuizAttempt, Curriculum, utcnow,
)
from app.services.llm import chat, QUIZ_SYSTEM

router = APIRouter(prefix="/api/quiz", tags=["quiz"], dependencies=[Depends(get_current_user)])


class QuizStartRequest(BaseModel):
    topic_id: int | None = None  # None = auto-select from due topics


class QuizStartResponse(BaseModel):
    session_id: int
    topic_id: int
    topic_title: str
    question: str
    question_type: str


class QuizAnswerRequest(BaseModel):
    session_id: int
    answer: str


class QuizAnswerResponse(BaseModel):
    accuracy: float
    concision: float
    completeness: float
    feedback: str
    weak_points: list[str]
    correct_answer: str
    mastery_score: float
    next_review_in: str


class DueTopicOut(BaseModel):
    topic_id: int
    topic_title: str
    curriculum_title: str
    mastery_score: float
    last_reviewed: str | None
    urgency: str  # "overdue" | "due" | "upcoming"


@router.get("/due", response_model=list[DueTopicOut])
def get_due_topics(db: Session = Depends(get_session)):
    """Get topics due for review, ordered by urgency."""
    records = db.exec(
        select(UserTopicRecord).order_by(UserTopicRecord.next_review_at)
    ).all()

    now = utcnow()
    result = []
    for r in records:
        topic = db.get(Topic, r.topic_id)
        if not topic:
            continue
        curriculum = db.get(Curriculum, topic.curriculum_id)

        if r.next_review_at <= now:
            urgency = "overdue" if (now - r.next_review_at).days > 1 else "due"
        else:
            urgency = "upcoming"

        result.append(DueTopicOut(
            topic_id=r.topic_id,
            topic_title=topic.title,
            curriculum_title=curriculum.title if curriculum else "",
            mastery_score=r.mastery_score,
            last_reviewed=r.last_reviewed_at.isoformat() if r.last_reviewed_at else None,
            urgency=urgency,
        ))

    return result


@router.post("/start", response_model=QuizStartResponse)
def start_quiz(req: QuizStartRequest, db: Session = Depends(get_session)):
    if req.topic_id:
        topic = db.get(Topic, req.topic_id)
        if not topic:
            raise HTTPException(status_code=404, detail="Topic not found")
    else:
        # Auto-select most due topic
        record = db.exec(
            select(UserTopicRecord)
            .where(UserTopicRecord.next_review_at <= utcnow())
            .order_by(UserTopicRecord.next_review_at)
        ).first()
        if not record:
            raise HTTPException(status_code=404, detail="No topics due for review")
        topic = db.get(Topic, record.topic_id)

    # Get current mastery
    record = db.exec(
        select(UserTopicRecord).where(UserTopicRecord.topic_id == topic.id)
    ).first()
    mastery = record.mastery_score if record else 0.0
    weak_points = record.weak_points if record else []

    # Determine question type based on mastery
    if mastery < 0.3:
        q_type = "recall"
    elif mastery < 0.6:
        q_type = "synthesis"
    elif mastery < 0.8:
        q_type = "derivation"
    else:
        q_type = "teach_back"

    # Create quiz session
    session = ChatSession(
        session_type="quiz",
        topic_id=topic.id,
        curriculum_id=topic.curriculum_id,
        title=f"Quiz: {topic.title}",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # Generate question
    context = f"""Topic: {topic.title}
Description: {topic.description}
Current mastery: {mastery:.1%}
Required question type: {q_type}
Known weak points: {json.dumps(weak_points) if weak_points else 'None identified yet'}

Generate a {q_type} question for this topic. Focus on weak points if any are known."""

    messages = [{"role": "user", "content": context}]
    reply = chat(messages, system=QUIZ_SYSTEM)

    # Parse question from response
    question_text = reply
    match = re.search(r"<quiz_question>(.*?)</quiz_question>", reply, re.DOTALL)
    if match:
        try:
            q_data = json.loads(match.group(1))
            question_text = q_data.get("question", reply)
            q_type = q_data.get("question_type", q_type)
        except json.JSONDecodeError:
            pass

    # Save messages
    db.add(ChatMessage(session_id=session.id, role="user", content=context))
    db.add(ChatMessage(session_id=session.id, role="assistant", content=reply))

    # Create quiz attempt record
    attempt = QuizAttempt(
        topic_id=topic.id,
        session_id=session.id,
        question_type=q_type,
        question=question_text,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return QuizStartResponse(
        session_id=session.id,
        topic_id=topic.id,
        topic_title=topic.title,
        question=question_text,
        question_type=q_type,
    )


@router.post("/answer", response_model=QuizAnswerResponse)
def submit_answer(req: QuizAnswerRequest, db: Session = Depends(get_session)):
    session = db.get(ChatSession, req.session_id)
    if not session:
        raise HTTPException(status_code=404)

    # Get the quiz attempt for this session
    attempt = db.exec(
        select(QuizAttempt).where(QuizAttempt.session_id == session.id)
    ).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="No quiz attempt found")

    topic = db.get(Topic, attempt.topic_id)

    # Save user answer
    db.add(ChatMessage(session_id=session.id, role="user", content=req.answer))
    db.commit()

    # Build evaluation request
    eval_context = f"""The student was asked ({attempt.question_type} question):
{attempt.question}

The student answered:
{req.answer}

Topic: {topic.title}
Description: {topic.description}

Evaluate this answer for accuracy, concision, and completeness."""

    # Get all messages for context
    all_msgs = db.exec(
        select(ChatMessage).where(ChatMessage.session_id == session.id).order_by(ChatMessage.created_at)
    ).all()
    messages = [{"role": m.role, "content": m.content} for m in all_msgs if m.role != "system"]
    messages.append({"role": "user", "content": eval_context})

    reply = chat(messages, system=QUIZ_SYSTEM)

    # Parse evaluation
    accuracy, concision, completeness = 5.0, 5.0, 5.0
    feedback = reply
    weak_points = []
    correct_answer = ""

    match = re.search(r"<quiz_evaluation>(.*?)</quiz_evaluation>", reply, re.DOTALL)
    if match:
        try:
            ev = json.loads(match.group(1))
            accuracy = float(ev.get("accuracy", 5))
            concision = float(ev.get("concision", 5))
            completeness = float(ev.get("completeness", 5))
            feedback = ev.get("feedback", reply)
            weak_points = ev.get("weak_points", [])
            correct_answer = ev.get("correct_answer", "")
        except (json.JSONDecodeError, ValueError):
            pass

    # Update attempt
    attempt.user_answer = req.answer
    attempt.score_accuracy = accuracy
    attempt.score_concision = concision
    attempt.score_completeness = completeness
    attempt.feedback = feedback

    # Save assistant message
    db.add(ChatMessage(session_id=session.id, role="assistant", content=reply))

    # Update knowledge model
    composite_score = (accuracy + concision + completeness) / 30.0  # 0-1
    record = db.exec(
        select(UserTopicRecord).where(UserTopicRecord.topic_id == attempt.topic_id)
    ).first()

    if not record:
        record = UserTopicRecord(topic_id=attempt.topic_id)
        db.add(record)

    # Weighted moving average for mastery
    old_weight = 0.6
    record.mastery_score = old_weight * record.mastery_score + (1 - old_weight) * composite_score
    record.review_count += 1
    record.last_reviewed_at = utcnow()

    # Update weak points
    existing_weak = record.weak_points
    all_weak = list(set(existing_weak + weak_points))
    # Remove weak points if score is high enough
    if composite_score > 0.8:
        all_weak = [w for w in all_weak if w in weak_points]
    record.weak_points_json = json.dumps(all_weak)

    # Spaced repetition: update stability and next review
    if composite_score >= 0.7:
        record.stability = min(record.stability * 2.5, 365)  # Cap at 1 year
    elif composite_score >= 0.4:
        record.stability = max(record.stability * 0.8, 0.5)
    else:
        record.stability = 0.5  # Reset to half a day

    record.next_review_at = utcnow() + timedelta(days=record.stability)

    db.commit()

    # Format next review for display
    days = record.stability
    if days < 1:
        next_review_str = "later today"
    elif days < 2:
        next_review_str = "tomorrow"
    elif days < 7:
        next_review_str = f"in {int(days)} days"
    elif days < 30:
        next_review_str = f"in {int(days / 7)} weeks"
    else:
        next_review_str = f"in {int(days / 30)} months"

    return QuizAnswerResponse(
        accuracy=accuracy,
        concision=concision,
        completeness=completeness,
        feedback=feedback,
        weak_points=weak_points,
        correct_answer=correct_answer,
        mastery_score=record.mastery_score,
        next_review_in=next_review_str,
    )

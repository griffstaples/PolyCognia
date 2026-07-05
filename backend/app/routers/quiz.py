import json
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from pydantic import BaseModel
from app.database import get_session
from app.auth import get_current_user
from app.models import (
    Topic, ChatSession, ChatMessage, TopicConceptLink,
    QuizAttempt, Curriculum,
)
from app.services.llm import (
    chat_structured, QUIZ_SYSTEM, QUIZ_EVAL_SYSTEM,
    QUIZ_QUESTION_SCHEMA, QUIZ_EVALUATION_SCHEMA,
)
from app.services.knowledge import (
    get_effective_mastery, is_due_for_review,
    get_or_create_knowledge_for_topic, update_knowledge_from_quiz,
    get_all_latest_knowledge, format_next_review,
)

router = APIRouter(prefix="/api/quiz", tags=["quiz"], dependencies=[Depends(get_current_user)])


class QuizStartRequest(BaseModel):
    topic_id: int | None = None  # None = auto-select from due topics


class QuizStartResponse(BaseModel):
    session_id: int
    topic_id: int
    topic_title: str
    question: str
    question_type: str


class NextQuestionRequest(BaseModel):
    session_id: int


class NextQuestionResponse(BaseModel):
    question: str
    question_type: str
    question_number: int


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
    question_number: int


class DueTopicOut(BaseModel):
    topic_id: int
    topic_title: str
    curriculum_title: str
    mastery_score: float
    last_reviewed: str | None
    urgency: str  # "overdue" | "due" | "upcoming"


@router.get("/due", response_model=list[DueTopicOut])
def get_due_topics(db: Session = Depends(get_session)):
    """Get topics due for review, ordered by effective mastery (lowest first)."""
    records = get_all_latest_knowledge(db)

    result = []
    for uk in records:
        eff_mastery = get_effective_mastery(uk)

        # Find a topic linked to this concept
        link = db.exec(
            select(TopicConceptLink).where(TopicConceptLink.node_id == uk.node_id)
        ).first()
        if not link:
            continue
        topic = db.get(Topic, link.topic_id)
        if not topic:
            continue
        curriculum = db.get(Curriculum, topic.curriculum_id)

        if eff_mastery < 0.3:
            urgency = "overdue"
        elif eff_mastery < 0.5:
            urgency = "due"
        else:
            urgency = "upcoming"

        result.append(DueTopicOut(
            topic_id=link.topic_id,
            topic_title=topic.title,
            curriculum_title=curriculum.title if curriculum else "",
            mastery_score=round(eff_mastery, 3),
            last_reviewed=uk.created_at.isoformat() if uk.created_at else None,
            urgency=urgency,
        ))

    # Sort by mastery ascending (most urgent first)
    result.sort(key=lambda x: x.mastery_score)
    return result


def _question_type_for_mastery(mastery: float) -> str:
    if mastery < 0.3:
        return "recall"
    elif mastery < 0.6:
        return "synthesis"
    elif mastery < 0.8:
        return "derivation"
    return "teach_back"


def _generate_question(
    topic: Topic, mastery: float, weak_points: list[str],
    session_id: int, previous_questions: list[str], db: Session,
) -> tuple[str, str]:
    """Generate a quiz question, save messages and attempt. Returns (question_text, question_type)."""
    q_type = _question_type_for_mastery(mastery)

    # Build context with weak points emphasis
    weak_section = "None identified yet"
    if weak_points:
        weak_section = "\n".join(f"  - {wp}" for wp in weak_points)

    prev_section = ""
    if previous_questions:
        prev_section = (
            "\n\nPrevious questions already asked in this quiz (do NOT repeat these):\n"
            + "\n".join(f"  - {q}" for q in previous_questions)
        )

    context = f"""Topic: {topic.title}
Description: {topic.description}
Current mastery: {mastery:.1%}
Required question type: {q_type}

Known weak points (prioritize these):
{weak_section}{prev_section}

Generate a {q_type} question for this topic. Focus on the weak points listed above — these are the areas the student struggles with most."""

    messages = [{"role": "user", "content": context}]
    q_data = chat_structured(
        messages, system=QUIZ_SYSTEM,
        schema=QUIZ_QUESTION_SCHEMA, schema_name="quiz_question",
    )
    question_text = q_data["question"]
    q_type = q_data.get("question_type", q_type)

    # Save messages
    db.add(ChatMessage(session_id=session_id, role="user", content=context))
    db.add(ChatMessage(session_id=session_id, role="assistant", content=json.dumps(q_data)))

    # Create quiz attempt record
    attempt = QuizAttempt(
        topic_id=topic.id,
        session_id=session_id,
        question_type=q_type,
        question=question_text,
    )
    db.add(attempt)
    db.commit()

    return question_text, q_type


@router.post("/start", response_model=QuizStartResponse)
def start_quiz(req: QuizStartRequest, db: Session = Depends(get_session)):
    if req.topic_id:
        topic = db.get(Topic, req.topic_id)
        if not topic:
            raise HTTPException(status_code=404, detail="Topic not found")
    else:
        # Auto-select concept with lowest effective mastery
        all_uk = get_all_latest_knowledge(db)
        due = [(uk, get_effective_mastery(uk)) for uk in all_uk if is_due_for_review(uk)]
        if not due:
            raise HTTPException(status_code=404, detail="No topics due for review")
        due.sort(key=lambda x: x[1])
        best_uk = due[0][0]
        link = db.exec(
            select(TopicConceptLink).where(TopicConceptLink.node_id == best_uk.node_id)
        ).first()
        if not link:
            raise HTTPException(status_code=404, detail="No topics due for review")
        topic = db.get(Topic, link.topic_id)

    # Get current mastery (with decay)
    uk, _node = get_or_create_knowledge_for_topic(topic.id, db)
    mastery = get_effective_mastery(uk)
    weak_points = uk.weak_points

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

    question_text, q_type = _generate_question(
        topic, mastery, weak_points, session.id, [], db,
    )

    return QuizStartResponse(
        session_id=session.id,
        topic_id=topic.id,
        topic_title=topic.title,
        question=question_text,
        question_type=q_type,
    )


@router.post("/next", response_model=NextQuestionResponse)
def next_question(req: NextQuestionRequest, db: Session = Depends(get_session)):
    """Generate the next question within an existing quiz session."""
    session = db.get(ChatSession, req.session_id)
    if not session or session.session_type != "quiz":
        raise HTTPException(status_code=404, detail="Quiz session not found")

    topic = db.get(Topic, session.topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Get latest mastery (may have been updated by previous answers in this session)
    uk, _node = get_or_create_knowledge_for_topic(topic.id, db)
    mastery = get_effective_mastery(uk)
    weak_points = uk.weak_points

    # Collect previous questions in this session to avoid repeats
    existing_attempts = db.exec(
        select(QuizAttempt)
        .where(QuizAttempt.session_id == session.id)
        .order_by(QuizAttempt.created_at)
    ).all()
    previous_questions = [a.question for a in existing_attempts]

    question_text, q_type = _generate_question(
        topic, mastery, weak_points, session.id, previous_questions, db,
    )

    return NextQuestionResponse(
        question=question_text,
        question_type=q_type,
        question_number=len(previous_questions) + 1,
    )


@router.post("/answer", response_model=QuizAnswerResponse)
def submit_answer(req: QuizAnswerRequest, db: Session = Depends(get_session)):
    session = db.get(ChatSession, req.session_id)
    if not session:
        raise HTTPException(status_code=404)

    # Get the latest unanswered quiz attempt for this session
    attempt = db.exec(
        select(QuizAttempt)
        .where(QuizAttempt.session_id == session.id, QuizAttempt.user_answer == "")
        .order_by(QuizAttempt.created_at.desc())
    ).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="No unanswered quiz attempt found")

    # Count which question number this is
    all_attempts = db.exec(
        select(QuizAttempt)
        .where(QuizAttempt.session_id == session.id)
        .order_by(QuizAttempt.created_at)
    ).all()
    question_number = next(
        (i + 1 for i, a in enumerate(all_attempts) if a.id == attempt.id), 1
    )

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

    ev = chat_structured(
        messages, system=QUIZ_EVAL_SYSTEM,
        schema=QUIZ_EVALUATION_SCHEMA, schema_name="quiz_evaluation",
    )

    accuracy = float(ev["accuracy"])
    concision = float(ev["concision"])
    completeness = float(ev["completeness"])
    feedback = ev["feedback"]
    weak_points = ev["weak_points"]
    correct_answer = ev["correct_answer"]

    # Update attempt
    attempt.user_answer = req.answer
    attempt.score_accuracy = accuracy
    attempt.score_concision = concision
    attempt.score_completeness = completeness
    attempt.feedback = feedback

    # Save assistant message
    db.add(ChatMessage(session_id=session.id, role="assistant", content=json.dumps(ev)))

    # Update knowledge model
    composite_score = (accuracy + concision + completeness) / 30.0  # 0-1

    uk, node = get_or_create_knowledge_for_topic(attempt.topic_id, db)
    attempt.node_id = node.id
    uk = update_knowledge_from_quiz(node.id, composite_score, weak_points, db)

    return QuizAnswerResponse(
        accuracy=accuracy,
        concision=concision,
        completeness=completeness,
        feedback=feedback,
        weak_points=weak_points,
        correct_answer=correct_answer,
        mastery_score=uk.mastery_score,
        next_review_in=format_next_review(uk.stability),
        question_number=question_number,
    )

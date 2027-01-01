"""Oral exams.

Flow:
  POST /start              pick a topic, ask an opening question
  POST /{id}/answer        examiner either asks a follow-up or grades the question
  POST /{id}/next          next opening question (possibly on another topic)
  GET  /{id}               results so far (for the end-of-exam summary)
  POST /transcribe         speech to text for spoken answers

Each question is a QuizAttempt holding the whole exchange (opening question,
student answers, follow-ups). Grading it updates the knowledge model.
"""
import json
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import get_current_user
from app.database import get_session
from app.models import ChatSession, Curriculum, QuizAttempt, Topic, TopicConceptLink, UserKnowledge
from app.services import llm
from app.services.knowledge import (
    describe_knowledge, format_days, get_all_latest_knowledge, get_effective_mastery,
    get_latest_knowledge, get_node_for_topic, is_due, record_assessment, days_until_due,
)

router = APIRouter(prefix="/api/exam", tags=["exam"], dependencies=[Depends(get_current_user)])

MAX_FOLLOW_UPS = 2  # per opening question


class StartRequest(BaseModel):
    topic_id: int | None = None
    curriculum_id: int | None = None
    # neither set = review whatever is due


class QuestionOut(BaseModel):
    topic_id: int
    topic_title: str
    question: str
    question_type: str


class StartResponse(BaseModel):
    session_id: int
    title: str
    question: QuestionOut


class AnswerRequest(BaseModel):
    answer: str
    move_on: bool = False  # True = grade now, no more follow-ups


class GradeOut(BaseModel):
    accuracy: float
    depth: float
    clarity: float
    feedback: str
    model_answer: str
    strengths: list[str]
    weak_points: list[str]
    mastery: float
    next_review: str


class AnswerResponse(BaseModel):
    follow_up: str | None = None  # set if the examiner wants to probe further
    grade: GradeOut | None = None  # set if the question is finished


class ResultOut(BaseModel):
    topic_title: str
    question: str
    accuracy: float
    depth: float
    clarity: float


class SessionOut(BaseModel):
    title: str
    results: list[ResultOut]


# ── Endpoints ───────────────────────────────────────────────

@router.post("/start", response_model=StartResponse)
def start_exam(req: StartRequest, db: Session = Depends(get_session)):
    session = create_session(req.topic_id, req.curriculum_id, db)
    attempt = _ask_new_question(session, db)
    return StartResponse(session_id=session.id, title=session.title, question=_question_out(attempt, db))


@router.post("/{session_id}/answer", response_model=AnswerResponse)
def answer(session_id: int, req: AnswerRequest, db: Session = Depends(get_session)):
    attempt = db.exec(
        select(QuizAttempt)
        .where(QuizAttempt.session_id == session_id, QuizAttempt.graded == False)  # noqa: E712
        .order_by(QuizAttempt.created_at.desc())
    ).first()
    if not attempt:
        raise HTTPException(404, "No open question in this exam")
    topic = db.get(Topic, attempt.topic_id)

    transcript = attempt.transcript + [{"role": "student", "text": req.answer}]
    follow_ups_left = MAX_FOLLOW_UPS - (sum(1 for t in transcript if t["role"] == "examiner") - 1)
    must_grade = req.move_on or follow_ups_left <= 0

    prompt = (
        f"{topic_context(topic)}\n\n"
        f"What we knew about the learner before this question:\n"
        f"{describe_knowledge(get_latest_knowledge(attempt.node_id, db))}\n\n"
        f"Exchange so far:\n"
        + "\n\n".join(f"{t['role'].upper()}: {t['text']}" for t in transcript)
        + f"\n\nFollow-ups remaining: {max(follow_ups_left, 0)}."
        + (" You must grade now." if must_grade else "")
    )
    result = llm.ask_json(prompt, llm.EXAMINER_SYSTEM, llm.EXAMINER_SCHEMA)

    # Examiner wants to probe further.
    if result["decision"] == "follow_up" and not must_grade and result["follow_up"].strip():
        transcript.append({"role": "examiner", "text": result["follow_up"]})
        attempt.transcript_json = json.dumps(transcript)
        db.add(attempt)
        db.commit()
        return AnswerResponse(follow_up=result["follow_up"])

    # Otherwise the question is finished: save the grade.
    uk = save_grade(attempt, transcript, result, db)
    return AnswerResponse(grade=GradeOut(
        accuracy=result["accuracy"], depth=result["depth"], clarity=result["clarity"],
        feedback=result["feedback"], model_answer=result["model_answer"],
        strengths=result["strengths"], weak_points=result["weak_points"],
        mastery=uk.mastery_score, next_review=format_days(days_until_due(uk)),
    ))


@router.post("/{session_id}/next", response_model=QuestionOut)
def next_question(session_id: int, db: Session = Depends(get_session)):
    session = db.get(ChatSession, session_id)
    if not session or session.session_type != "exam":
        raise HTTPException(404, "Exam not found")
    return _question_out(_ask_new_question(session, db), db)


@router.get("/{session_id}", response_model=SessionOut)
def get_exam(session_id: int, db: Session = Depends(get_session)):
    session = db.get(ChatSession, session_id)
    if not session:
        raise HTTPException(404, "Exam not found")
    attempts = db.exec(
        select(QuizAttempt)
        .where(QuizAttempt.session_id == session_id, QuizAttempt.graded == True)  # noqa: E712
        .order_by(QuizAttempt.created_at)
    ).all()
    return SessionOut(title=session.title, results=[ResultOut(
        topic_title=_topic_title(a.topic_id, db), question=a.question,
        accuracy=a.score_accuracy or 0, depth=a.score_depth or 0, clarity=a.score_clarity or 0,
    ) for a in attempts])


@router.post("/transcribe")
async def transcribe(audio: UploadFile, hint: str = Form("")):
    text = llm.transcribe(audio.filename or "answer.webm", await audio.read(), hint)
    return {"text": text}


# ── Helpers (also used by the Claude connector, connector.py) ──

def create_session(topic_id: int | None, curriculum_id: int | None, db: Session) -> ChatSession:
    """A new exam. topic_id = one topic, curriculum_id = comprehensive, neither = review."""
    if topic_id:
        topic = db.get(Topic, topic_id)
        if not topic:
            raise HTTPException(404, "Topic not found")
        title = f"Exam: {topic.title}"
    elif curriculum_id:
        curriculum = db.get(Curriculum, curriculum_id)
        if not curriculum:
            raise HTTPException(404, "Curriculum not found")
        title = f"Comprehensive exam: {curriculum.title}"
    else:
        title = "Review"

    session = ChatSession(session_type="exam", topic_id=topic_id, curriculum_id=curriculum_id, title=title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def recent_questions(node_id: int, db: Session) -> list[str]:
    """Opening questions already asked on a concept (newest first), so they aren't repeated."""
    return list(db.exec(
        select(QuizAttempt.question).where(QuizAttempt.node_id == node_id)
        .order_by(QuizAttempt.created_at.desc()).limit(15)
    ).all())


def save_grade(attempt: QuizAttempt, transcript: list[dict], grade: dict, db: Session) -> UserKnowledge:
    """Store a finished, graded question and update the knowledge model.

    `grade` has: accuracy, depth, clarity (0-10), feedback, model_answer, strengths, weak_points.
    """
    attempt.transcript_json = json.dumps(transcript)
    attempt.user_answer = "\n\n".join(t["text"] for t in transcript if t["role"] == "student")
    attempt.graded = True
    attempt.score_accuracy = grade["accuracy"]
    attempt.score_depth = grade["depth"]
    attempt.score_clarity = grade["clarity"]
    attempt.feedback = grade["feedback"]
    attempt.model_answer = grade["model_answer"]
    db.add(attempt)
    db.commit()

    score = (grade["accuracy"] + grade["depth"] + grade["clarity"]) / 30  # 0-1
    return record_assessment(attempt.node_id, score, grade["strengths"], grade["weak_points"], db)


def _ask_new_question(session: ChatSession, db: Session) -> QuizAttempt:
    topic = pick_topic(session, db)
    node = get_node_for_topic(topic.id, db)

    recent = recent_questions(node.id, db)
    prompt = (
        f"{topic_context(topic)}\n\n"
        f"What we know about the learner:\n{describe_knowledge(get_latest_knowledge(node.id, db))}\n\n"
        f"Questions already asked on this concept (don't repeat):\n"
        + ("\n".join(f"- {q}" for q in recent) or "(none)")
    )
    q = llm.ask_json(prompt, llm.QUESTION_SYSTEM, llm.QUESTION_SCHEMA)

    attempt = QuizAttempt(
        topic_id=topic.id, session_id=session.id, node_id=node.id,
        question_type=q["question_type"], question=q["question"],
        transcript_json=json.dumps([{"role": "examiner", "text": q["question"]}]),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


def pick_topic(session: ChatSession, db: Session) -> Topic:
    """Which topic to ask about next, based on the exam's scope."""
    if session.topic_id:
        return db.get(Topic, session.topic_id)

    if session.curriculum_id:
        # Comprehensive exam: any leaf topic in the curriculum.
        topics = db.exec(select(Topic).where(Topic.curriculum_id == session.curriculum_id)).all()
        parent_ids = {t.parent_id for t in topics}
        candidates = [t for t in topics if t.id not in parent_ids]
    else:
        # Review: one topic for each concept that's due. Concepts from free play
        # have no topic, so they're reviewed in free play instead.
        candidates, due_without_topic = [], 0
        for uk in get_all_latest_knowledge(db):
            if is_due(uk):
                link = db.exec(select(TopicConceptLink).where(TopicConceptLink.node_id == uk.node_id)).first()
                topic = db.get(Topic, link.topic_id) if link else None
                if topic:
                    candidates.append(topic)
                else:
                    due_without_topic += 1
        if not candidates and due_without_topic:
            raise HTTPException(404, f"{due_without_topic} concept(s) from free play are due. "
                                     "Ask for a review in free play.")

    if not candidates:
        raise HTTPException(404, "Nothing is due for review. You're all caught up.")

    asked_this_session = set(db.exec(
        select(QuizAttempt.topic_id).where(QuizAttempt.session_id == session.id)
    ).all())

    # Priority: not yet asked this exam > due or never assessed > lowest effective mastery.
    def priority(topic: Topic):
        link = db.exec(select(TopicConceptLink).where(TopicConceptLink.topic_id == topic.id)).first()
        uk = get_latest_knowledge(link.node_id, db) if link else None
        needs_review = uk is None or is_due(uk)
        mastery = get_effective_mastery(uk) if uk else 0.0
        return (topic.id in asked_this_session, not needs_review, mastery)

    return min(candidates, key=priority)


def topic_context(topic: Topic) -> str:
    return (
        f"Topic: {topic.title}\n"
        f"Description: {topic.description}\n"
        f"Learning outcomes: {json.dumps(topic.outcomes)}"
    )


def _topic_title(topic_id: int, db: Session) -> str:
    topic = db.get(Topic, topic_id)
    return topic.title if topic else "(deleted topic)"


def _question_out(attempt: QuizAttempt, db: Session) -> QuestionOut:
    return QuestionOut(
        topic_id=attempt.topic_id, topic_title=_topic_title(attempt.topic_id, db),
        question=attempt.question, question_type=attempt.question_type,
    )

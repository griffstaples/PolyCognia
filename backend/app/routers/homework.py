"""Optional homework: longer written problems generated from an exam, done on your own time.

  POST /generate            make 2-4 problems from an exam's results
  GET  /                    all problems, newest first
  POST /{id}/submit         grade a written answer (updates the knowledge model)
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.auth import get_current_user
from app.database import get_session
from app.models import HomeworkProblem, QuizAttempt, Topic, utcnow
from app.services import llm
from app.services.knowledge import describe_knowledge, get_latest_knowledge, get_node_for_topic, record_assessment

router = APIRouter(prefix="/api/homework", tags=["homework"], dependencies=[Depends(get_current_user)])


class GenerateRequest(BaseModel):
    session_id: int  # the exam to base the homework on


class SubmitRequest(BaseModel):
    answer: str


class ProblemOut(BaseModel):
    id: int
    topic_title: str
    title: str
    kind: str
    prompt: str
    user_answer: str
    score: float | None
    feedback: str
    model_solution: str
    created_at: str


@router.post("/generate", response_model=list[ProblemOut])
def generate_homework(req: GenerateRequest, db: Session = Depends(get_session)):
    attempts = db.exec(
        select(QuizAttempt).where(QuizAttempt.session_id == req.session_id, QuizAttempt.graded == True)  # noqa: E712
    ).all()
    if not attempts:
        raise HTTPException(400, "Answer at least one exam question first.")

    # Describe each topic covered in the exam and how the student did on it.
    sections = []
    for topic_id in {a.topic_id for a in attempts}:
        topic = db.get(Topic, topic_id)
        if not topic:
            continue
        node = get_node_for_topic(topic_id, db)
        results = "\n".join(
            f"  Q: {a.question}\n  Scores: accuracy {a.score_accuracy}, depth {a.score_depth}, "
            f"clarity {a.score_clarity}\n  Feedback: {a.feedback}"
            for a in attempts if a.topic_id == topic_id
        )
        sections.append(
            f"topic_id {topic.id}: {topic.title}\n{topic.description}\n"
            f"Learner: {describe_knowledge(get_latest_knowledge(node.id, db))}\n"
            f"Exam results:\n{results}"
        )
    data = llm.ask_json("\n\n".join(sections), llm.HOMEWORK_SYSTEM, llm.HOMEWORK_SCHEMA, max_tokens=8192)

    valid_topic_ids = {a.topic_id for a in attempts}
    created = []
    for p in data["problems"]:
        topic_id = p["topic_id"] if p["topic_id"] in valid_topic_ids else attempts[0].topic_id
        problem = HomeworkProblem(session_id=req.session_id, topic_id=topic_id,
                                  title=p["title"], kind=p["kind"], prompt=p["prompt"])
        db.add(problem)
        created.append(problem)
    db.commit()
    return [_problem_out(p, db) for p in created]


@router.get("", response_model=list[ProblemOut])
def list_homework(db: Session = Depends(get_session)):
    problems = db.exec(select(HomeworkProblem).order_by(HomeworkProblem.created_at.desc())).all()
    return [_problem_out(p, db) for p in problems]


@router.post("/{problem_id}/submit", response_model=ProblemOut)
def submit_homework(problem_id: int, req: SubmitRequest, db: Session = Depends(get_session)):
    problem = db.get(HomeworkProblem, problem_id)
    if not problem:
        raise HTTPException(404, "Problem not found")
    node = get_node_for_topic(problem.topic_id, db)

    prompt = (
        f"Problem: {problem.title}\n{problem.prompt}\n\n"
        f"Student's answer:\n{req.answer}\n\n"
        f"What we knew about the learner on this concept:\n{describe_knowledge(get_latest_knowledge(node.id, db))}"
    )
    result = llm.ask_json(prompt, llm.HOMEWORK_GRADE_SYSTEM, llm.HOMEWORK_GRADE_SCHEMA, max_tokens=8192)

    save_homework_grade(problem, req.answer, result, db)
    return _problem_out(problem, db)


def save_homework_grade(problem: HomeworkProblem, answer: str, grade: dict, db: Session) -> None:
    """Store a graded homework answer and update the knowledge model. Also used by
    the Claude connector. `grade` has: score (0-10), feedback, model_solution,
    strengths, weak_points."""
    problem.user_answer = answer
    problem.score = grade["score"]
    problem.feedback = grade["feedback"]
    problem.model_solution = grade["model_solution"]
    problem.submitted_at = utcnow()
    db.add(problem)
    db.commit()

    node = get_node_for_topic(problem.topic_id, db)
    # is_review=False: homework is untimed, so it doesn't change the review schedule.
    record_assessment(node.id, grade["score"] / 10, grade["strengths"], grade["weak_points"], db, is_review=False)


def _problem_out(p: HomeworkProblem, db: Session) -> ProblemOut:
    topic = db.get(Topic, p.topic_id)
    return ProblemOut(
        id=p.id, topic_title=topic.title if topic else "(deleted topic)",
        title=p.title, kind=p.kind, prompt=p.prompt, user_answer=p.user_answer,
        score=p.score, feedback=p.feedback, model_solution=p.model_solution,
        created_at=p.created_at.isoformat(),
    )

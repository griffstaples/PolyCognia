"""Claude connector: use Polycognia from the Claude app (e.g. with dictation).

This is an MCP server (the protocol Claude uses to call external tools), served by the
same backend at /mcp/<key>. Add that URL in Claude as a custom connector. In this mode
*Claude* asks the questions and grades your answers (following llm.CONNECTOR_GUIDE),
and these tools load topics and save results into the same knowledge model the web app
uses. No OpenAI calls are made.

Security: the URL contains a random secret key; anyone with the URL can use your
Polycognia, so don't share it. The key is generated once and stored in the database.

Claude reaches the server over the internet, so the backend must be publicly
reachable (e.g. deployed on Railway), not just running on localhost.
"""
import secrets
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError  # its message is shown to Claude
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel
from sqlmodel import Session, select
from starlette.responses import PlainTextResponse
from starlette.routing import get_route_path

from app.auth import get_current_user, get_setting, set_setting
from app.database import engine
from app.models import ChatSession, HomeworkProblem, KnowledgeNode, QuizAttempt, Topic
from app.routers import curriculum as curriculum_router, dashboard, exam, freeplay, homework
from app.services import llm
from app.services.knowledge import (
    days_until_due, describe_knowledge, format_days, get_latest_knowledge, get_node_for_topic,
)

mcp = MCPServer("Polycognia", instructions=llm.CONNECTOR_GUIDE)


class Turn(BaseModel):
    role: Literal["examiner", "student"]
    text: str


class NewProblem(BaseModel):
    topic_id: int
    title: str
    kind: Literal["calculation", "derivation", "essay", "problem"]
    prompt: str  # markdown


# ── Tools ───────────────────────────────────────────────────

@mcp.tool()
def get_overview() -> dict:
    """Start here, and call it again to answer questions like "what are my curricula?",
    "what should I study?" or "what needs work?". Returns the learner's curricula as
    topic trees (with topic_ids), open homework, and every concept in the knowledge model
    with its id, mastery, whether it's due, strengths and gaps. It's the same overview
    the web app's chat sees. about_learner is what the learner wrote about themselves:
    use it to pitch level and examples, but never to soften grades."""
    with Session(engine) as db:
        return {"about_learner": get_setting("about_me") or "",
                "curricula_and_homework": freeplay.app_overview(db),
                "concepts": freeplay.learner_profile(db)}


@mcp.tool()
def list_topics(curriculum_id: int) -> list[dict]:
    """All topics in a curriculum (nested via depth), to pick a specific one to examine."""
    flat = []

    def walk(topics, depth):
        for t in topics:
            flat.append({"id": t.id, "title": t.title, "depth": depth})
            walk(t.children, depth + 1)

    with Session(engine) as db:
        walk(curriculum_router.get_topics(curriculum_id, db), 0)
    return flat


@mcp.tool()
def next_exam_topic(session_id: int | None = None, topic_id: int | None = None,
                    curriculum_id: int | None = None) -> dict:
    """Get the topic for the next exam question, with what the learner already knows
    about it and the questions asked before (don't repeat them).

    To start a new exam leave session_id empty and set topic_id (one topic),
    curriculum_id (comprehensive exam), or neither (review what's due). Pass the returned
    session_id on every later call in the same exam.
    """
    with Session(engine) as db:
        new_exam = session_id is None
        try:
            session = exam.create_session(topic_id, curriculum_id, db) if new_exam else db.get(ChatSession, session_id)
            if session is None:
                raise ToolError(f"No exam with session_id {session_id}")
            topic = exam.pick_topic(session, db)
        except HTTPException as e:  # e.g. "Nothing is due for review"
            raise ToolError(e.detail)
        node = get_node_for_topic(topic.id, db)
        result = {
            "session_id": session.id,
            "topic_id": topic.id,
            "topic": exam.topic_context(topic),
            "learner": describe_knowledge(get_latest_knowledge(node.id, db)),
            "questions_already_asked": exam.recent_questions(node.id, db),
        }
        if new_exam:  # repeat the rules and the learner's background at the start of every exam
            result["exam_rules"] = llm.CONNECTOR_GUIDE
            result["about_learner"] = get_setting("about_me") or ""
        return result


@mcp.tool()
def record_exam_result(
    session_id: int, topic_id: int, transcript: list[Turn],
    accuracy: float, depth: float, clarity: float,
    feedback: str, model_answer: str, strengths: list[str], weak_points: list[str],
) -> dict:
    """Save a graded exam question. transcript is the whole exchange in order: your
    opening question, the student's answers (verbatim), and your follow-ups. Scores are
    0-10. strengths and weak_points are the UPDATED lists for this concept."""
    with Session(engine) as db:
        node = get_node_for_topic(topic_id, db)
        attempt = QuizAttempt(topic_id=topic_id, session_id=session_id, node_id=node.id,
                              question_type="claude", question=transcript[0].text)
        uk = exam.save_grade(attempt, [t.model_dump() for t in transcript], {
            "accuracy": accuracy, "depth": depth, "clarity": clarity,
            "feedback": feedback, "model_answer": model_answer,
            "strengths": strengths, "weak_points": weak_points,
        }, db)
        return {"mastery": round(uk.mastery_score, 2), "next_review": format_days(days_until_due(uk))}


@mcp.tool()
def record_concept_result(
    question: str, accuracy: float, depth: float, clarity: float,
    strengths: list[str], weak_points: list[str],
    node_id: int | None = None, new_concept_name: str = "", new_concept_description: str = "",
) -> dict:
    """Free play: save a graded answer that isn't tied to a curriculum topic. Use node_id
    (the concept's [id] in get_overview) if an existing concept covers it; otherwise leave it empty and give
    a specific new_concept_name (e.g. "Inverse kinematics") and a one-sentence description.
    Scores are 0-10. strengths and weak_points are the UPDATED lists for the concept."""
    with Session(engine) as db:
        if node_id is not None and db.get(KnowledgeNode, node_id) is None:
            raise ToolError(f"No concept with node_id {node_id}")
        if node_id is None and not new_concept_name.strip():
            raise ToolError("Give either node_id or new_concept_name")
        return freeplay.save_concept_grade({
            "concept_id": node_id, "new_concept_name": new_concept_name,
            "new_concept_description": new_concept_description, "question": question,
            "accuracy": accuracy, "depth": depth, "clarity": clarity,
            "strengths": strengths, "weak_points": weak_points,
        }, db)


@mcp.tool()
def get_knowledge() -> list[dict]:
    """Everything the learner has been assessed on: mastery (0-1, after forgetting),
    whether it's due, strengths, and gaps. Most urgent first."""
    with Session(engine) as db:
        return [c.model_dump() for c in dashboard.list_knowledge(db)]


@mcp.tool()
def create_homework(problems: list[NewProblem], session_id: int | None = None) -> list[dict]:
    """Save optional homework problems (2-4, written by you) for the learner to do later,
    in the Polycognia web app or here. session_id is the exam they came from, if any."""
    with Session(engine) as db:
        saved = []
        for p in problems:
            if db.get(Topic, p.topic_id) is None:
                raise ToolError(f"No topic with id {p.topic_id}")
            problem = HomeworkProblem(session_id=session_id, **p.model_dump())
            db.add(problem)
            saved.append(problem)
        db.commit()
        return [{"id": p.id, "title": p.title} for p in saved]


@mcp.tool()
def list_homework(include_done: bool = False) -> dict:
    """Homework problems (open ones by default), each with what the learner knows about
    its concept, plus the rules for grading an answer."""
    with Session(engine) as db:
        query = select(HomeworkProblem).order_by(HomeworkProblem.created_at.desc())
        if not include_done:
            query = query.where(HomeworkProblem.score == None)  # noqa: E711
        problems = []
        for p in db.exec(query).all():
            node = get_node_for_topic(p.topic_id, db)
            problems.append({
                "id": p.id, "title": p.title, "kind": p.kind, "prompt": p.prompt, "score": p.score,
                "learner": describe_knowledge(get_latest_knowledge(node.id, db)),
            })
        return {"problems": problems, "grading_rules": llm.HOMEWORK_GRADE_SYSTEM}


@mcp.tool()
def record_homework_grade(problem_id: int, answer: str, score: float, feedback: str,
                          model_solution: str, strengths: list[str], weak_points: list[str]) -> str:
    """Save the grade for a homework answer. score is 0-10. strengths and weak_points
    are the UPDATED lists for the problem's concept."""
    with Session(engine) as db:
        problem = db.get(HomeworkProblem, problem_id)
        if problem is None:
            raise ToolError(f"No homework problem with id {problem_id}")
        homework.save_homework_grade(problem, answer, {
            "score": score, "feedback": feedback, "model_solution": model_solution,
            "strengths": strengths, "weak_points": weak_points,
        }, db)
        return "Saved."


# ── Serving it at /mcp/<key> ────────────────────────────────

def connector_key() -> str:
    key = get_setting("connector_key")
    if not key:
        key = secrets.token_urlsafe(24)
        set_setting("connector_key", key)
    return key


_mcp_app = mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,  # no per-client state, so restarts don't break Claude's connection
    json_response=True,
    # The SDK's Host-header check only allows localhost by default, which would reject
    # requests to the deployed domain. The secret key in the URL protects us instead.
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


async def mcp_asgi_app(scope, receive, send):
    """Mounted at /mcp. Checks the key in /mcp/<key>, then hands the request to the MCP server."""
    if scope["type"] == "http":
        if not secrets.compare_digest(get_route_path(scope).strip("/"), connector_key()):
            await PlainTextResponse("Not found", status_code=404)(scope, receive, send)
            return
        # Make the MCP app see the request as arriving at its own root ("/").
        scope = {**scope, "path": scope.get("root_path", "") + "/", "raw_path": None}
    await _mcp_app(scope, receive, send)


# For the web app: shows the connector URL on the dashboard (login required).
router = APIRouter(prefix="/api", tags=["connector"], dependencies=[Depends(get_current_user)])


@router.get("/connector")
def get_connector():
    return {"path": f"/mcp/{connector_key()}"}

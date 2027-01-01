"""Database tables.

How the pieces fit together:

  Curriculum ─< Topic                 a generated syllabus (tree of topics)
  Topic >─ TopicConceptLink ─< KnowledgeNode
                                      topics from different curricula can point at the
                                      same underlying concept (e.g. "Rotation Matrices")
  KnowledgeNode ─< UserKnowledge      what the user knows about a concept. One row per
                                      update; the newest row is the current state and
                                      older rows are the history.
  QuizAttempt                         one exam question (plus follow-ups) and its grade
  ChatSession ─< ChatMessage          lecture and free-play conversations
  HomeworkProblem                     an optional long-form problem and its grade

JSON lists are stored as text columns (`*_json`) and read through small properties.
"""
from sqlmodel import SQLModel, Field
from datetime import datetime, timezone
import json


def utcnow():
    return datetime.now(timezone.utc)


# ── Curriculum ──────────────────────────────────────────────

class Curriculum(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    description: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class Topic(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    curriculum_id: int = Field(foreign_key="curriculum.id")
    parent_id: int | None = Field(default=None, foreign_key="topic.id")
    slug: str = ""  # stable id from the LLM, e.g. "linear_algebra"; prerequisites refer to slugs
    title: str
    description: str = ""
    order: int = 0  # position among siblings
    importance: str = "core"  # "core" | "recommended" | "optional"
    estimated_hours: float | None = None
    difficulty: int | None = None  # 1-5
    prerequisites_json: str = Field(default="[]")
    outcomes_json: str = Field(default="[]")  # learning objectives
    related_json: str = Field(default="[]")  # unused; kept because the column already exists

    @property
    def prerequisites(self) -> list[str]:
        return json.loads(self.prerequisites_json)

    @property
    def outcomes(self) -> list[str]:
        return json.loads(self.outcomes_json)


# ── Knowledge model ─────────────────────────────────────────

class KnowledgeNode(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str  # canonical concept name
    description: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class TopicConceptLink(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    topic_id: int = Field(foreign_key="topic.id")
    node_id: int = Field(foreign_key="knowledgenode.id")
    relevance: float = 1.0


class UserKnowledge(SQLModel, table=True):
    """A snapshot of what the user knows about one concept. See services/knowledge.py."""
    id: int | None = Field(default=None, primary_key=True)
    node_id: int = Field(foreign_key="knowledgenode.id")
    mastery_score: float = 0.0  # 0-1: how well the user understood it when last assessed
    stability: float = 1.0  # memory half-life in days; also the review interval
    review_count: int = 0
    strengths_json: str = Field(default="[]")  # things the user has shown they understand
    weak_points_json: str = Field(default="[]")  # gaps and misconceptions
    last_reviewed_at: datetime | None = None  # when the forgetting clock last restarted
    created_at: datetime = Field(default_factory=utcnow)

    @property
    def strengths(self) -> list[str]:
        return json.loads(self.strengths_json or "[]")

    @property
    def weak_points(self) -> list[str]:
        return json.loads(self.weak_points_json or "[]")


# ── Sessions ────────────────────────────────────────────────

class ChatSession(SQLModel, table=True):
    """A lecture conversation, an exam, or a free-play conversation.

    For exams the scope comes from which ids are set:
      topic_id set        -> exam on that one topic
      only curriculum_id  -> comprehensive exam over the whole curriculum
      neither             -> review whatever is due
    """
    id: int | None = Field(default=None, primary_key=True)
    session_type: str  # "lecture" | "exam" | "freeplay"  (older rows: "curriculum" | "quiz")
    curriculum_id: int | None = Field(default=None, foreign_key="curriculum.id")
    topic_id: int | None = Field(default=None, foreign_key="topic.id")
    title: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class ChatMessage(SQLModel, table=True):
    """Lecture and free-play messages. (Exams keep their back-and-forth on QuizAttempt instead.)"""
    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="chatsession.id")
    role: str  # "user" | "assistant"
    content: str
    # Free play: grades saved to the knowledge model with this reply,
    # [{"concept": ..., "score": 0-10, "mastery": 0-1, "next_review": ...}, ...]
    saved_json: str = Field(default="[]")
    created_at: datetime = Field(default_factory=utcnow)

    @property
    def saved(self) -> list[dict]:
        return json.loads(self.saved_json or "[]")


# ── Exams and homework ──────────────────────────────────────

class QuizAttempt(SQLModel, table=True):
    """One exam question, the follow-ups the examiner asked, and the final grade."""
    id: int | None = Field(default=None, primary_key=True)
    topic_id: int = Field(foreign_key="topic.id")
    session_id: int | None = Field(default=None, foreign_key="chatsession.id")
    node_id: int | None = Field(default=None, foreign_key="knowledgenode.id")
    question_type: str
    question: str
    # Full exchange: [{"role": "examiner" | "student", "text": "..."}, ...]
    transcript_json: str = Field(default="[]")
    user_answer: str = ""  # all of the student's answers joined together
    graded: bool = False
    score_accuracy: float | None = None  # 0-10: is it correct?
    score_depth: float | None = None  # 0-10: do they understand why?
    score_clarity: float | None = None  # 0-10: could they explain it clearly?
    feedback: str = ""
    model_answer: str = ""
    created_at: datetime = Field(default_factory=utcnow)

    @property
    def transcript(self) -> list[dict]:
        return json.loads(self.transcript_json or "[]")


class HomeworkProblem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: int | None = Field(default=None, foreign_key="chatsession.id")  # the exam it came from
    topic_id: int = Field(foreign_key="topic.id")
    title: str
    prompt: str  # markdown
    kind: str = "problem"  # "calculation" | "derivation" | "essay" | "problem"
    user_answer: str = ""
    score: float | None = None  # 0-10, set once submitted
    feedback: str = ""
    model_solution: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    submitted_at: datetime | None = None


# ── App settings ────────────────────────────────────────────

class Setting(SQLModel, table=True):
    """Key/value store: the login password hash, the JWT signing secret, the connector key,
    and "about_me" (the learner's background from the Profile page)."""
    key: str = Field(primary_key=True)
    value: str

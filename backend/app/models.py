from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime, timezone
from typing import Optional
import json


def utcnow():
    return datetime.now(timezone.utc)


# ── Topic Tree ──────────────────────────────────────────────

class Curriculum(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    description: str = ""
    created_at: datetime = Field(default_factory=utcnow)

    topics: list["Topic"] = Relationship(back_populates="curriculum")


class Topic(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    curriculum_id: int = Field(foreign_key="curriculum.id")
    parent_id: int | None = Field(default=None, foreign_key="topic.id")
    title: str
    description: str = ""
    order: int = 0
    # JSON arrays of topic IDs
    prerequisites_json: str = Field(default="[]")
    related_json: str = Field(default="[]")

    curriculum: Curriculum | None = Relationship(back_populates="topics")
    children: list["Topic"] = Relationship(
        back_populates="parent",
        sa_relationship_kwargs={"foreign_keys": "[Topic.parent_id]"},
    )
    parent: Optional["Topic"] = Relationship(
        back_populates="children",
        sa_relationship_kwargs={"remote_side": "[Topic.id]"},
    )

    @property
    def prerequisites(self) -> list[int]:
        return json.loads(self.prerequisites_json)

    @property
    def related(self) -> list[int]:
        return json.loads(self.related_json)


# ── User Knowledge Model ────────────────────────────────────

class UserTopicRecord(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    topic_id: int = Field(foreign_key="topic.id", unique=True)
    mastery_score: float = 0.0  # 0.0–1.0
    stability: float = 1.0  # days until next review
    last_reviewed_at: datetime | None = None
    next_review_at: datetime = Field(default_factory=utcnow)
    review_count: int = 0
    weak_points_json: str = Field(default="[]")  # JSON array of strings

    @property
    def weak_points(self) -> list[str]:
        return json.loads(self.weak_points_json)


# ── Chat Sessions ───────────────────────────────────────────

class ChatSession(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_type: str  # "curriculum" | "lecture" | "quiz"
    curriculum_id: int | None = Field(default=None, foreign_key="curriculum.id")
    topic_id: int | None = Field(default=None, foreign_key="topic.id")
    title: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class ChatMessage(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="chatsession.id")
    role: str  # "user" | "assistant" | "system"
    content: str
    created_at: datetime = Field(default_factory=utcnow)


# ── Quiz ────────────────────────────────────────────────────

class QuizAttempt(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    topic_id: int = Field(foreign_key="topic.id")
    session_id: int | None = Field(default=None, foreign_key="chatsession.id")
    question_type: str  # "recall" | "synthesis" | "derivation" | "teach_back"
    question: str
    user_answer: str = ""
    score_accuracy: float | None = None
    score_concision: float | None = None
    score_completeness: float | None = None
    feedback: str = ""
    created_at: datetime = Field(default_factory=utcnow)

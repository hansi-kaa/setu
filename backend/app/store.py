"""In-memory store with the same shape as the Supabase tables.

Swap for a Supabase-backed class with the same methods (Member 2, day 2-3).
Everything resets when the server restarts.
"""

from __future__ import annotations

import secrets
import string
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .learner_model import TermScore
from .schemas import Student, StudentCreate


def now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Event:
    student_id: str
    kind: str  # read, view, tap_easier, audio, explain
    sentence_id: str
    level: int | None  # level the sentence was shown at
    created_at: datetime


@dataclass
class AnswerRow:
    student_id: str
    client_id: str
    question_id: str
    type: str
    correct: bool
    time_ms: int | None
    created_at: datetime


@dataclass
class Store:
    students: dict[str, Student] = field(default_factory=dict)
    term_scores: dict[str, dict[str, TermScore]] = field(default_factory=dict)  # student -> term -> score
    last_levels: dict[str, dict[str, int]] = field(default_factory=dict)  # student -> sentence -> level
    answers: list[AnswerRow] = field(default_factory=list)
    seen_client_ids: set[str] = field(default_factory=set)
    events: list[Event] = field(default_factory=list)
    writing_attempts: dict[str, int] = field(default_factory=dict)  # student -> count

    def create_student(self, data: StudentCreate) -> Student:
        prefix = "".join(c for c in data.name.upper() if c.isalpha())[:4] or "STU"
        suffix = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(3))
        st = Student(
            id=str(uuid.uuid4()),
            code=f"{prefix}-{suffix}",
            name=data.name,
            language=data.language,
            class_=data.class_,
            created_at=now(),
        )
        self.students[st.id] = st
        self.term_scores[st.id] = {}
        self.last_levels[st.id] = {}
        return st

    def by_code(self, code: str) -> Student | None:
        return next((s for s in self.students.values() if s.code == code.upper()), None)


store = Store()

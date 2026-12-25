"""Shared data shapes: the team's SHARED CONTRACT, in code.

Chapter JSON (built by the Colab pipeline) and every API request/response.
Do not change without telling the whole team. Fields marked "ADDITION" are
optional extras beyond the written contract; nothing in the contract breaks
without them.
`python -m app.export_schemas` writes content/chapter.schema.json from this file.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Lang = Literal["hi", "mr", "as"]


# ---- chapter_{lang}.json -------------------------------------------------------


class GlossaryEntry(BaseModel):
    id: str = Field(examples=["momentum"])
    en: str = Field(examples=["momentum"])
    hi: str = ""
    mr: str = ""
    # "as" is a Python keyword, so the attribute is as_ but the JSON key is "as".
    as_: str = Field("", alias="as")

    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    def native(self, lang: str) -> str:
        return {"hi": self.hi, "mr": self.mr, "as": self.as_}.get(lang, "")


class Sentence(BaseModel):
    id: str = Field(examples=["l1p1s1"])
    terms: list[str] = Field(default_factory=list, description="Glossary term ids in this sentence")
    levels: dict[str, str] = Field(description="'1'..'6' -> text; '6' is the original English")
    glosses: dict[str, str] = Field(default_factory=dict, description="term id -> mother-tongue gloss")
    audio: dict[str, str] = Field(default_factory=dict, description="'1'..'3' -> audio URL")


class Question(BaseModel):
    id: str = Field(examples=["l1p1q1"])
    type: Literal["subject", "english"]
    lang: str = Field(description="'hi'/'mr'/'as' for subject questions, 'en' for english ones")
    text: str
    options: list[str]
    answer_index: int
    terms: list[str]
    explanation: str = ""


class Paragraph(BaseModel):
    id: str
    sentences: list[Sentence]
    questions: list[Question]


class Lesson(BaseModel):
    id: str
    title: dict[str, str] = Field(examples=[{"en": "Force and inertia", "hi": "बल और जड़त्व"}])
    paragraphs: list[Paragraph]


class WritingPrompt(BaseModel):
    id: str
    question: dict[str, str] = Field(description="'en' and mother tongue")
    model_answer_en: str
    terms: list[str] = Field(default_factory=list)


class Chapter(BaseModel):
    chapter_id: str = Field(examples=["phy11_laws_of_motion"])
    language: Lang
    glossary: list[GlossaryEntry]
    lessons: list[Lesson]
    # ADDITION: writing-dial exam questions, so they work offline.
    writing_prompts: list[WritingPrompt] = Field(default_factory=list)


# ---- API -----------------------------------------------------------------------


class StudentCreate(BaseModel):
    name: str
    language: Lang
    class_: int = Field(11, alias="class")
    model_config = ConfigDict(populate_by_name=True)


class StudentCreated(BaseModel):
    student_id: str
    code: str = Field(examples=["RAVI-7Q2"])


class Student(BaseModel):
    id: str
    code: str
    name: str
    language: Lang
    class_: int = Field(11, alias="class")
    xp: int = 0
    streak: int = 0
    last_active: date | None = Field(None, description="Last day (IST) the student answered")
    created_at: datetime
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)


class AnswerItem(BaseModel):
    client_id: str = Field(description="Made on the phone; resending the same id is ignored")
    question_id: str
    correct: bool
    time_ms: int | None = None
    answered_at: datetime | None = Field(None, description="ADDITION: when it was answered (offline)")


class PlacementAnswer(BaseModel):
    question_id: str
    term_id: str
    type: Literal["subject", "english"]
    correct: bool


class PlacementIn(BaseModel):
    student_id: str
    answers: list[PlacementAnswer] = Field(description="Placement questions live in the app")
    chapter_id: str | None = Field(None, description="ADDITION: defaults to the demo chapter")


class TermScore(BaseModel):
    term_id: str
    subject_score: float
    english_score: float
    subject_attempts: int = 0
    english_attempts: int = 0


class TermScoreFull(BaseModel):
    subject_score: float
    english_score: float
    subject_attempts: int
    english_attempts: int


class ScoresOut(BaseModel):
    scores: dict[str, TermScoreFull] = Field(description="term_id -> scores")


class LevelsOut(BaseModel):
    levels: dict[str, int] = Field(description="sentence_id -> level 1..6")
    explain: list[str] = Field(description="sentence ids whose Explain button should glow")


class AnswersIn(BaseModel):
    student_id: str
    answers: list[AnswerItem] = Field(description="One answer, or a batch synced after offline use")
    chapter_id: str | None = Field(None, description="ADDITION: defaults to the demo chapter")


class AnswersOut(LevelsOut):
    scores: dict[str, TermScoreFull] = Field(description="term_id -> scores")
    xp: int = Field(description="ADDITION: student's total XP after these answers")


class ExplainIn(BaseModel):
    student_id: str
    sentence_id: str
    lang: Lang


class ExplainOut(BaseModel):
    explanation: str
    mock: bool = False


HelpMode = Literal["rewrite", "hints", "score"]


class WriteIn(BaseModel):
    student_id: str
    question_id: str
    answer: str = Field(description="Any language mix, e.g. Hinglish")
    help_mode: HelpMode | None = Field(None, description="None = server picks from the student's history")


class WriteChange(BaseModel):
    from_: str = Field(alias="from")
    to: str
    reason: str = Field(description="One line, in the student's mother tongue")
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)


class WriteOut(BaseModel):
    improved: str = Field(description="Rewritten answer; in 'hints'/'score' mode the student's own answer")
    changes: list[WriteChange] = Field(default_factory=list)
    score: int = Field(ge=0, le=10)
    help_mode: HelpMode = Field(description="ADDITION: the mode actually used")
    hints: list[str] = Field(default_factory=list, description="ADDITION: only in 'hints' mode")
    mock: bool = False


class ScanOut(BaseModel):
    sentences: list[Sentence]
    warning: str = "Scanned pages are generated live and may contain errors."
    mock: bool = False


class ProgressOut(BaseModel):
    independence_pct: float = Field(description="% of sentences read at level 5-6 in the last 7 days")
    xp: int
    streak: int
    terms: list[TermScore]


class DashboardStudent(BaseModel):
    id: str
    name: str
    language: Lang
    independence_pct: float
    terms: list[TermScore]


class DashboardOut(BaseModel):
    students: list[DashboardStudent]

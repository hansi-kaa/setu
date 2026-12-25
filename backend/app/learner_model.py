"""SETU learner model: two scores per glossary term, and the level picker.

Every student has, for every glossary term, a Subject score (do they understand
the physics?) and an English score (can they read the English term?), both
between 0 and 1. All tuning numbers live in app/config.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal, Mapping

from .config import (
    CORRECT_STEP,
    DEFAULT_SCORE,
    INDEPENDENCE_MIN_LEVEL,
    L4_FROM,
    L5_ABOVE,
    L6_ABOVE,
    NO_TERM_LEVEL,
    STRONG_AFTER,
    WEAK_SUBJECT,
    WRONG_STEP,
)

MIN_LEVEL, MAX_LEVEL = 1, 6

ScoreType = Literal["subject", "english"]


@dataclass
class TermScore:
    subject: float = DEFAULT_SCORE
    english: float = DEFAULT_SCORE
    subject_attempts: int = 0
    english_attempts: int = 0

    @property
    def english_strong(self) -> bool:
        return self.english_attempts >= STRONG_AFTER

    @property
    def subject_strong(self) -> bool:
        return self.subject_attempts >= STRONG_AFTER


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def apply_answer(score: TermScore, kind: ScoreType, correct: bool) -> TermScore:
    """Update one term's score after one answer. Returns a new TermScore."""
    delta = CORRECT_STEP if correct else -WRONG_STEP
    s = TermScore(**score.__dict__)
    if kind == "subject":
        s.subject = round(clamp(s.subject + delta), 4)
        s.subject_attempts += 1
    else:
        s.english = round(clamp(s.english + delta), 4)
        s.english_attempts += 1
    return s


def target_level(english: float, english_attempts: int) -> int:
    if english > L6_ABOVE and english_attempts >= STRONG_AFTER:
        return 6
    if english > L5_ABOVE:
        return 5
    if english >= L4_FROM:
        return 4
    return 2


def step_towards(previous: int | None, target: int) -> int:
    """Levels never jump more than one step at a time."""
    if previous is None:
        return target
    if target > previous:
        return previous + 1
    if target < previous:
        return previous - 1
    return previous


@dataclass
class SentenceLevel:
    level: int
    target: int
    weakest_term: str | None
    explain_glow: bool


def sentence_level(
    terms: Iterable[str],
    scores: Mapping[str, TermScore],
    previous: int | None = None,
) -> SentenceLevel:
    """Pick the level for one sentence (mirrors sentenceTarget/stepToward/needsExplain).

    The weakest English score among the sentence's terms decides the target;
    a sentence with no glossary terms targets NO_TERM_LEVEL. Explain glows
    when a term the student has a score for is below WEAK_SUBJECT.
    """
    terms = list(terms)
    weakest = None
    target = NO_TERM_LEVEL
    if terms:
        term_scores = {t: scores.get(t) or TermScore() for t in terms}
        weakest = min(terms, key=lambda t: term_scores[t].english)
        ws = term_scores[weakest]
        target = target_level(ws.english, ws.english_attempts)
    glow = any(t in scores and scores[t].subject < WEAK_SUBJECT for t in terms)
    return SentenceLevel(
        level=step_towards(previous, target),
        target=target,
        weakest_term=weakest,
        explain_glow=glow,
    )


def english_independence(levels_read: Iterable[int]) -> float:
    """% of sentences the student read in English (level 5-6)."""
    levels = list(levels_read)
    if not levels:
        return 0.0
    return round(100 * sum(l >= INDEPENDENCE_MIN_LEVEL for l in levels) / len(levels), 1)

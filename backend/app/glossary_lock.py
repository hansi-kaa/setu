"""Glossary lock: every glossary term must appear in its official form.

Plain string matching, no AI. Used by the content pipeline (Colab) and by
/scan before any level is shown to a student.

Which form each level must contain:
  L1  mother-tongue term            (e.g. संवेग)
  L2  mother-tongue term AND English term (in brackets)
  L3  English term                  (code-mixed: English term, Hindi grammar)
  L4  English term                  (mother-tongue gloss is optional)
  L5  English term                  (simplified English keeps the same technical terms)
  L6  English term                  (original textbook sentence)

If a level fails, the pipeline regenerates it (max 2 retries), else falls back
to the nearest valid level (see nearest_valid_level).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .schemas import GlossaryEntry

REQUIRED: dict[int, tuple[bool, bool]] = {  # level -> (native required, english required)
    1: (True, False),
    2: (True, True),
    3: (False, True),
    4: (False, True),
    5: (False, True),
    6: (False, True),
}


@dataclass
class LockResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


def _has_english(text: str, term: str) -> bool:
    pattern = r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _has_native(text: str, form: str) -> bool:
    return bool(form) and form in text


def check_sentence(
    levels: dict[int, str], term_ids: list[str], glossary: dict[str, GlossaryEntry], lang: str
) -> LockResult:
    res = LockResult(ok=True)
    for level, text in sorted(levels.items()):
        need_native, need_en = REQUIRED[level]
        for tid in term_ids:
            term = glossary.get(tid)
            if term is None:
                res.errors.append(f"L{level}: unknown term id '{tid}'")
                continue
            if need_native and not _has_native(text, term.native(lang)):
                res.errors.append(f"L{level}: missing official '{lang}' term for '{term.en}'")
            if need_en and not _has_english(text, term.en):
                res.errors.append(f"L{level}: missing English term '{term.en}'")
    res.ok = not res.errors
    return res


def nearest_valid_level(level: int, valid: set[int]) -> int | None:
    """Fallback when a level still fails after retries: the closest level that
    passed, preferring the easier one (the student can still read it)."""
    for d in range(6):
        for cand in (level - d, level + d):
            if cand in valid:
                return cand
    return None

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
    """The term or its simple plural, as a whole word: force/forces, mass/masses,
    acceleration/accelerations, velocity/velocities. Same rule as the content pipeline (setu.py)."""
    alts = [re.escape(term) + r"(?:es|s)?"]
    if re.search(r"[^aeiou]y$", term, flags=re.IGNORECASE):
        alts.append(re.escape(term[:-1]) + "ies")
    pattern = r"(?<![A-Za-z])(?:" + "|".join(alts) + r")(?![A-Za-z])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _has_native(text: str, form: str) -> bool:
    # substring match, so inflected forms pass: Marathi चाल -> चालीने, वेग -> वेगाने, बल -> बलाने
    return bool(form) and form in text


# Marathi case endings are written joined to the noun (चालीने, बलाला, वेगामुळे). A locked term
# followed by a separate ending ("चाल ने") is a grammar error the model makes when told to keep
# the term "exactly", so such a level fails the lock and is regenerated. Hindi writes its
# postpositions as separate words (चाल से), so this check is Marathi only.
_MR_DETACHED = r"(?:ने|ला|ना|चा|ची|चे|च्या|त|मध्ये|मुळे|वर|शी|पेक्षा|साठी|कडे|हून)"  # not ही: "संवेग ही सदिश राशी आहे" is correct


_DEV = r"\u0900-\u097F"
_BRACKET = r"(\s*\([^)]*\))?"  # L2 puts the English term in brackets: "चाल (speed) ने"
_MR_OBLIQUE = {"चाल": "चाली"}  # feminine; the other glossary words take -ा (बल -> बला, वेग -> वेगा)
_HALANT_OR_VOWEL_SIGN = re.compile(r"[\u093E-\u094D\u0962\u0963]$")


def _detached_pattern(form: str) -> re.Pattern:
    return re.compile(r"(?<![" + _DEV + r"])" + re.escape(form) + _BRACKET + r"\s+" + _MR_DETACHED + r"(?![" + _DEV + r"])")


def _detached_ending(text: str, form: str, lang: str) -> bool:
    if lang != "mr" or not form:
        return False
    return _detached_pattern(form).search(text) is not None


def join_marathi_endings(text: str, forms: list[str]) -> str:
    """Repair "चाल ने" -> "चालीने" and "चाल (speed) ने" -> "चालीने (speed)" for locked Marathi terms.
    Deterministic, so a level doesn't have to fall back just because the model split the ending."""
    for form in sorted(filter(None, forms), key=len, reverse=True):
        last = form.split()[-1]
        if last in _MR_OBLIQUE:
            oblique = form[: -len(last)] + _MR_OBLIQUE[last]
        elif _HALANT_OR_VOWEL_SIGN.search(form):
            oblique = form  # ends in a vowel sign: the ending just attaches
        else:
            oblique = form + "ा"  # बल -> बला, वेग -> वेगा, घर्षण -> घर्षणा
        text = _detached_pattern(form).sub(
            lambda m: oblique + m.group(0)[len(form) + len(m.group(1) or ""):].lstrip() + (m.group(1) or ""), text)
    return text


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
            elif _detached_ending(text, term.native(lang), lang):
                res.errors.append(f"L{level}: case ending written apart from '{term.native(lang)}'")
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

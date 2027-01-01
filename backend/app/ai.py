"""GenAI features: explain a sentence, improve a written answer, scan a page.

Each feature calls Gemini through app/llm.py (JSON validated by pydantic,
timeout, one retry, model fallback) and caches the result. If Gemini is off or
fails, a deterministic fallback answers instead (marked "mock": true), so the
demo never shows an error.

Privacy rule: only textbook text and the student's answer text go to the LLM.
Never names, student codes or ids.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path

from pydantic import BaseModel, Field

from . import llm, persistence, prompts
from .config import AI_TIMEOUT_S, DEFAULT_CHAPTER, SCAN_BUDGET_S, SCAN_READ_TIMEOUT_S, SCAN_TIMEOUT_S
from .content import IndexedChapter, load_chapter
from .glossary_lock import check_sentence, join_marathi_endings, nearest_valid_level
from .schemas import ExplainOut, GlossaryEntry, HelpMode, ScanOut, Sentence, WriteChange, WriteOut

log = logging.getLogger("setu.ai")

EXAM_QUESTIONS: dict[str, dict] = json.loads(
    (Path(__file__).parent / "exam_questions.json").read_text(encoding="utf-8")
)
MAX_SCAN_SENTENCES = 12


def mode() -> str:
    return "gemini" if llm.enabled() else "mock"


# ---- cache: memory first, then Supabase (if configured) -------------------------

_cache: dict[str, dict] = {}


def _key(*parts: object) -> str:
    return hashlib.sha256("\x1f".join(map(str, parts)).encode()).hexdigest()[:32]


def _cache_get(key: str) -> dict | None:
    if key in _cache:
        return _cache[key]
    val = persistence.cache_get(key)
    if val is not None:
        _cache[key] = val
    return val


def _cache_set(key: str, val: dict) -> None:
    _cache[key] = val
    persistence.cache_set(key, val)


def _terms_text(ich: IndexedChapter, term_ids: list[str] | None, lang: str) -> str:
    ids = term_ids if term_ids is not None else list(ich.glossary)
    rows = [f"{ich.glossary[t].en} = {ich.glossary[t].native(lang) or '-'}" for t in ids if t in ich.glossary]
    return "; ".join(rows) or "-"


# ---- explain -------------------------------------------------------------------


class _ExplainLLM(BaseModel):
    explanation: str = Field(description="3-5 short sentences in the student's language")


def _explain_fallback(s: Sentence, ich: IndexedChapter, lang: str) -> str:
    terms = "\n".join(
        f"• {ich.glossary[t].native(lang) or ich.glossary[t].en} = {ich.glossary[t].en}"
        for t in s.terms
        if t in ich.glossary
    )
    intro = {"hi": "सरल शब्दों में", "mr": "सोप्या शब्दांत", "as": "সহজ ভাষাত"}.get(lang, "In simple words")
    key = {"hi": "मुख्य शब्द", "mr": "मुख्य शब्द", "as": "মূল শব্দ"}.get(lang, "Key terms")
    return f"{intro}: {s.levels.get('1', '')}" + (f"\n\n{key}:\n{terms}" if terms else "")


def explain(s: Sentence, ich: IndexedChapter, lang: str, level: int) -> ExplainOut:
    key = _key("explain", ich.chapter.chapter_id, s.id, lang, level)
    if (hit := _cache_get(key)) is not None:
        return ExplainOut(**hit)
    lang_name = prompts.LANG_NAME.get(lang, "Hindi")
    prompt = prompts.EXPLAIN.format(
        lang_name=lang_name,
        original=s.levels.get("6", ""),
        mother_tongue=s.levels.get("1", ""),
        terms=_terms_text(ich, s.terms, lang),
        level=level,
        mix_note=(
            f"The student is ready for English: write in {lang_name} but keep the English technical terms."
            if level >= 4
            else ""
        ),
    )
    out = llm.generate(prompt, _ExplainLLM, system=prompts.TUTOR_SYSTEM, timeout_s=AI_TIMEOUT_S)
    if out is None or not out.explanation.strip():
        return ExplainOut(explanation=_explain_fallback(s, ich, lang), mock=True)  # not cached: retry next time
    res = ExplainOut(explanation=out.explanation.strip())
    _cache_set(key, res.model_dump())
    return res


# ---- writing dial --------------------------------------------------------------


class _Change(BaseModel):
    from_text: str
    to_text: str
    reason: str


class _WriteLLM(BaseModel):
    improved: str
    changes: list[_Change] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    score: int = Field(ge=0, le=10)


def _shape(r: _WriteLLM, answer: str, help_mode: HelpMode, mock: bool) -> WriteOut:
    """Help fades: rewrite shows everything, hints hides the fixes, score shows only the score."""
    changes = [WriteChange(from_=c.from_text, to=c.to_text, reason=c.reason) for c in r.changes]
    if help_mode == "rewrite":
        return WriteOut(improved=r.improved, changes=changes, score=r.score, help_mode=help_mode, hints=r.hints, mock=mock)
    if help_mode == "hints":
        hidden = [WriteChange(from_=c.from_, to="", reason=c.reason) for c in changes]
        return WriteOut(improved=answer, changes=hidden, score=r.score, help_mode=help_mode, hints=r.hints, mock=mock)
    return WriteOut(improved=answer, changes=[], score=r.score, help_mode=help_mode, mock=mock)


def _write_fallback(answer: str, glossary: list[GlossaryEntry], lang: str) -> _WriteLLM:
    """Rule-based one-step improvement: official English terms, capital letter, full stop."""
    improved = answer.strip()
    changes: list[_Change] = []
    hints: list[str] = []
    for g in sorted(glossary, key=lambda g: -len(g.native(lang))):
        native = g.native(lang)
        if native and native in improved:
            improved = improved.replace(native, g.en)
            changes.append(_Change(from_text=native, to_text=g.en, reason=f"Exam में English term '{g.en}' लिखो।"))
            hints.append(f"'{native}' के लिए English term लिखो।")
    if improved and improved[0].islower():
        changes.append(_Change(from_text=improved[0], to_text=improved[0].upper(), reason="वाक्य capital letter से शुरू करो।"))
        improved = improved[0].upper() + improved[1:]
    if improved and not re.search(r"[.!?।]$", improved):
        changes.append(_Change(from_text="", to_text=".", reason="वाक्य के अंत में full stop लगाओ।"))
        improved += "."
    score = 0 if not answer.strip() else max(2, 8 - 2 * len(changes))
    return _WriteLLM(improved=improved, changes=changes, hints=hints[:3] or ["Textbook के English terms use करो।"], score=score)


def improve_writing(answer: str, question_id: str, lang: str, help_mode: HelpMode) -> WriteOut:
    ich = load_chapter(DEFAULT_CHAPTER, lang)
    glossary = list(ich.glossary.values()) if ich else []
    key = _key("write", question_id, lang, answer.strip())
    if (hit := _cache_get(key)) is not None:
        return _shape(_WriteLLM(**hit), answer, help_mode, mock=False)

    q = EXAM_QUESTIONS.get(question_id, {})
    lang_name = prompts.LANG_NAME.get(lang, "Hindi")
    prompt = prompts.WRITE.format(
        marks=q.get("marks", 2),
        question=q.get("en", "(question not given: judge the answer on its own)"),
        question_native=q.get(lang, "-"),
        lang_name=lang_name,
        answer=answer.strip()[:2000],
        terms=_terms_text(ich, None, lang) if ich else "-",
    )
    out = llm.generate(
        prompt, _WriteLLM, system=prompts.WRITE_SYSTEM.format(lang_name=lang_name), timeout_s=AI_TIMEOUT_S
    )
    if out is None:
        return _shape(_write_fallback(answer, glossary, lang), answer, help_mode, mock=True)
    _cache_set(key, out.model_dump())  # cache the full result once; every help mode reuses it
    return _shape(out, answer, help_mode, mock=False)


# ---- scan a page ---------------------------------------------------------------


class _ScanRead(BaseModel):
    sentences: list[str]


class _Levels(BaseModel):
    index: int
    l1: str
    l2: str
    l3: str
    l4: str
    l5: str


class _LevelsLLM(BaseModel):
    items: list[_Levels]


def tag_terms(text: str, glossary: dict[str, GlossaryEntry]) -> list[str]:
    """Glossary term ids in an English sentence (case-insensitive, simple plurals)."""
    found = []
    for tid, g in glossary.items():
        pattern = r"(?<![A-Za-z])" + re.escape(g.en) + r"(?:s|es)?(?![A-Za-z])"
        if re.search(pattern, text, flags=re.IGNORECASE):
            found.append(tid)
    # "net force" also matches "force": keep only the longest overlapping term
    return [t for t in found if not any(t != o and glossary[t].en in glossary[o].en for o in found)]


def _gen_levels(sentences: list[str], glossary_text: str, lang: str, deadline: float | None = None) -> dict[int, _Levels]:
    lang_name = prompts.LANG_NAME.get(lang, "Hindi")
    out = llm.generate(
        prompts.SCAN_LEVELS.format(
            levels_definition=prompts.LEVELS_DEFINITION,
            lang_name=lang_name,
            glossary=glossary_text,
            sentences="\n".join(f"{i}. {s}" for i, s in enumerate(sentences)),
        ),
        _LevelsLLM,
        system=prompts.SCAN_LEVELS_SYSTEM.format(lang_name=lang_name),
        timeout_s=SCAN_TIMEOUT_S,
        deadline=deadline,
    )
    return {it.index: it for it in out.items} if out else {}


_scanned: dict[str, Sentence] = {}

# Everyday physics words that real textbook pages use but our chapter glossary doesn't list.
# Scan adds them to the glossary lock so the model can't swap terms: "speed" is चाल, while वेग
# is reserved for velocity (as in our glossary and Lesson 1).
SCAN_EXTRA_TERMS: dict[str, GlossaryEntry] = {
    "speed": GlossaryEntry(id="speed", en="speed", hi="चाल", mr="चाल", **{"as": "দ্ৰুতি"}),
}


def scanned_sentence(sentence_id: str) -> Sentence | None:
    """Scanned sentences are not in the chapter; /explain finds them here."""
    return _scanned.get(sentence_id)


def _scan_fallback(lang: str, reason: str) -> ScanOut:
    ich = load_chapter(DEFAULT_CHAPTER, lang) or load_chapter(DEFAULT_CHAPTER, "hi")
    sentences = ich.chapter.lessons[0].paragraphs[0].sentences if ich else []
    return ScanOut(sentences=sentences, warning=reason, mock=True)


def scan_page(image: bytes, lang: str, mime: str = "image/jpeg") -> ScanOut:
    digest = hashlib.sha256(image).hexdigest()[:16]
    key = _key("scan", "v4", digest, lang)  # v4: endings repaired after brackets ("चाल (speed) ने"); also drops cached runaway text
    if (hit := _cache_get(key)) is not None:
        res = ScanOut(**hit)
        _scanned.update({s.id: s for s in res.sentences})
        return res
    if not llm.enabled():
        return _scan_fallback(lang, "Live scan is off on this server, so this is a sample page.")

    deadline = time.monotonic() + SCAN_BUDGET_S

    def read_page(prompt: str) -> list[str] | None:
        read = llm.generate(
            prompt.format(max_sentences=MAX_SCAN_SENTENCES),
            _ScanRead,
            system="You read textbook photos for students. Reply with JSON only.",
            timeout_s=SCAN_READ_TIMEOUT_S,
            image=(image, mime),
            attempts=1,
            deadline=deadline,
        )
        if read is None:
            return None
        # a textbook sentence is never 600+ characters; longer means the model looped
        return [s.strip() for s in read.sentences if s.strip() and len(s.strip()) <= 600][:MAX_SCAN_SENTENCES]

    english = read_page(prompts.SCAN_READ)
    if not english:
        # Empty list: the model skipped the text (e.g. an exercise). None: an empty/blocked reply
        # (word-for-word copying of a textbook can trip Gemini's RECITATION filter) or Google was busy.
        # Either way ask once more with a prompt that restates instead of copying.
        log.info("scan read %s (%s), trying the restate prompt",
                 "empty" if english is not None else "failed", llm.last_failure or "-")
        second = read_page(prompts.SCAN_READ_RESTATE)
        english = second if second is not None else english
    if english is None:
        log.warning("scan read failed twice: %s (see gemini lines above)", llm.last_failure or "unknown")
        return _scan_fallback(lang, "The reading service did not answer. Please try again in a minute.")
    if not english:
        log.info("scan read empty twice")
        return _scan_fallback(lang, "We could not read this page. Try a sharper photo with the text filling the frame.")

    ich = load_chapter(DEFAULT_CHAPTER, lang)
    glossary = {**SCAN_EXTRA_TERMS, **(ich.glossary if ich else {})}
    tags = [tag_terms(s, glossary) for s in english]
    used = sorted({t for ts in tags for t in ts})
    glossary_text = "\n".join(f"- {glossary[t].en} -> {glossary[t].native(lang)}" for t in used) or "- (none)"

    gen = _gen_levels(english, glossary_text, lang, deadline)
    # glossary lock: regenerate failing sentences once, then fall back to the nearest valid level
    def check(i: int) -> tuple[dict[int, str], set[int]]:
        g = gen.get(i)
        levels = {6: english[i]}
        if g:
            levels.update({1: g.l1, 2: g.l2, 3: g.l3, 4: g.l4, 5: g.l5})
            if lang == "mr":  # the model often splits the ending: "चाल (speed) ने" -> "चालीने (speed)"
                forms = [glossary[t].native(lang) for t in tags[i]]
                levels[1] = join_marathi_endings(levels[1], forms)
                levels[2] = join_marathi_endings(levels[2], forms)
        # a model stuck in a loop can return thousands of repeated words: drop any level far longer than the original
        limit = 3 * len(english[i]) + 80
        valid = {
            lv for lv, text in levels.items()
            if text and len(text) <= limit and check_sentence({lv: text}, tags[i], glossary, lang).ok
        }
        return levels, valid

    failing = [i for i in range(len(english)) if len(check(i)[1]) < 6]
    if failing:
        retry = _gen_levels([english[i] for i in failing], glossary_text, lang, deadline)
        for j, i in enumerate(failing):
            if j in retry:
                retry[j].index = i
                old_valid = check(i)[1]
                prev = gen.get(i)
                gen[i] = retry[j]
                if len(check(i)[1]) < len(old_valid) and prev:  # keep the better attempt
                    gen[i] = prev

    sentences: list[Sentence] = []
    passed_first = 0
    for i, text in enumerate(english):
        levels, valid = check(i)
        passed_first += len(valid) == 6
        final: dict[str, str] = {}
        for lv in range(1, 7):
            src = lv if lv in valid else nearest_valid_level(lv, valid)
            final[str(lv)] = levels.get(src, text) if src else text
            if len(final[str(lv)]) > 3 * len(text) + 80:  # never pass runaway text to the student
                final[str(lv)] = text
        sentences.append(
            Sentence(
                id=f"scan_{digest[:8]}_s{i + 1}",
                terms=tags[i],
                levels=final,
                glosses={t: glossary[t].native(lang) for t in tags[i]},
                audio={},
            )
        )
    log.info("scan done sentences=%d all_levels_valid=%d", len(sentences), passed_first)
    res = ScanOut(sentences=sentences)
    _scanned.update({s.id: s for s in sentences})
    _cache_set(key, res.model_dump(by_alias=True))
    return res

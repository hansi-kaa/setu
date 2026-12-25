"""Loads chapter JSON files from /content and indexes them for fast lookup."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .schemas import Chapter, GlossaryEntry, Question, Sentence

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTENT_DIR = Path(os.environ.get("SETU_CONTENT_DIR", REPO_ROOT / "content"))
# Until the pipeline's files land in content/, serve the app's own mock chapter.
FALLBACK_DIRS = [REPO_ROOT / "src" / "api" / "fixtures"]


@dataclass
class IndexedChapter:
    chapter: Chapter
    glossary: dict[str, GlossaryEntry]
    paragraph_of: dict[str, str]  # question id -> paragraph id
    paragraph_sentences: dict[str, list[str]]
    questions: dict[str, Question]
    sentences: dict[str, Sentence]
    sentence_order: list[str]


def _index(ch: Chapter) -> IndexedChapter:
    questions: dict[str, Question] = {}
    sentences: dict[str, Sentence] = {}
    order: list[str] = []
    paragraph_of: dict[str, str] = {}
    paragraph_sentences: dict[str, list[str]] = {}
    for lesson in ch.lessons:
        for p in lesson.paragraphs:
            paragraph_sentences[p.id] = [s.id for s in p.sentences]
            for q in p.questions:
                questions[q.id] = q
                paragraph_of[q.id] = p.id
            for s in p.sentences:
                sentences[s.id] = s
                order.append(s.id)
    return IndexedChapter(
        ch, {g.id: g for g in ch.glossary}, paragraph_of, paragraph_sentences, questions, sentences, order
    )


@lru_cache(maxsize=None)
def load_chapter(chapter_id: str, lang: str) -> IndexedChapter | None:
    """Prefer the pipeline output content/chapter_<lang>.json; fall back to the app's fixture."""
    for path in [CONTENT_DIR / f"chapter_{lang}.json", *(d / f"chapter_{lang}.json" for d in FALLBACK_DIRS)]:
        if path.exists():
            ch = Chapter.model_validate_json(path.read_text(encoding="utf-8"))
            if ch.chapter_id == chapter_id:
                return _index(ch)
    # Demo safety: before Marathi/Assamese content exists, serve the Hindi
    # fixture (as the app's mock does) instead of failing.
    if lang != "hi":
        for d in FALLBACK_DIRS:
            path = d / "chapter_hi.json"
            if path.exists():
                ch = Chapter.model_validate_json(path.read_text(encoding="utf-8"))
                if ch.chapter_id == chapter_id:
                    return _index(ch.model_copy(update={"language": lang}))
    return None

"""Supabase persistence (write-through).

The API serves everything from the in-memory store, so it stays fast and keeps
working if the database is slow or down. When SUPABASE_URL and
SUPABASE_SERVICE_KEY are set:
  - on startup, every student, score, level and answer is loaded back;
  - after each request, the rows it changed are written in the background.
Without them, the server runs in memory only (fine for local dev and tests).

Tables: backend/supabase/schema.sql. Only the backend holds the service key;
the app never talks to Supabase directly.
"""

from __future__ import annotations

import logging
import os
from typing import Any

log = logging.getLogger("setu.db")
_client = None


def enabled() -> bool:
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_KEY"))


def _db():
    global _client
    if _client is None:
        from supabase import create_client

        _client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    return _client


def _safe(what: str, fn) -> Any:
    if not enabled():
        return None
    try:
        return fn()
    except Exception as e:  # never break a request because of the database
        log.warning("supabase %s failed: %s", what, str(e)[:300])
        return None


# ---- writes (called from background tasks) -------------------------------------


def save_student(st) -> None:
    row = {
        "id": st.id, "code": st.code, "name": st.name, "language": st.language, "class": st.class_,
        "xp": st.xp, "streak": st.streak, "last_active": st.last_active.isoformat() if st.last_active else None,
        "created_at": st.created_at.isoformat(),
    }
    _safe("save_student", lambda: _db().table("students").upsert(row).execute())


def save_term_scores(student_id: str, scores: dict) -> None:
    rows = [
        {
            "student_id": student_id, "term_id": t, "subject_score": s.subject, "english_score": s.english,
            "subject_attempts": s.subject_attempts, "english_attempts": s.english_attempts,
        }
        for t, s in scores.items()
    ]
    if rows:
        _safe("save_term_scores", lambda: _db().table("term_scores").upsert(rows).execute())


def save_levels(student_id: str, levels: dict[str, int]) -> None:
    rows = [{"student_id": student_id, "sentence_id": s, "level": lv} for s, lv in levels.items()]
    if rows:
        _safe("save_levels", lambda: _db().table("sentence_levels").upsert(rows).execute())


def save_answers(rows: list) -> None:
    data = [
        {
            "student_id": a.student_id, "client_id": a.client_id, "question_id": a.question_id, "type": a.type,
            "correct": a.correct, "time_ms": a.time_ms, "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]
    if data:
        _safe(
            "save_answers",
            lambda: _db().table("answers").upsert(data, on_conflict="client_id", ignore_duplicates=True).execute(),
        )


def save_events(rows: list) -> None:
    data = [
        {"student_id": e.student_id, "kind": e.kind, "sentence_id": e.sentence_id, "level": e.level,
         "created_at": e.created_at.isoformat()}
        for e in rows
    ]
    if data:
        _safe("save_events", lambda: _db().table("events").insert(data).execute())


def save_writing_attempt(row: dict) -> None:
    _safe("save_writing_attempt", lambda: _db().table("writing_attempts").insert(row).execute())


def save_scan(row: dict) -> None:
    _safe("save_scan", lambda: _db().table("scans").insert(row).execute())


def upload_scan_image(path: str, data: bytes, mime: str) -> str | None:
    def up():
        _db().storage.from_("scans").upload(path, data, {"content-type": mime, "upsert": "true"})
        return path

    return _safe("upload_scan_image", up)


# ---- AI cache ------------------------------------------------------------------


def cache_get(key: str) -> dict | None:
    res = _safe("cache_get", lambda: _db().table("ai_cache").select("value").eq("key", key).limit(1).execute())
    return res.data[0]["value"] if res and res.data else None


def cache_set(key: str, value: dict) -> None:
    _safe("cache_set", lambda: _db().table("ai_cache").upsert({"key": key, "value": value}).execute())


# ---- load everything back on startup -------------------------------------------


def _all(table: str) -> list[dict]:
    out, start, page = [], 0, 1000
    while True:
        res = _db().table(table).select("*").range(start, start + page - 1).execute()
        out += res.data
        if len(res.data) < page:
            return out
        start += page


def load_into(store) -> None:
    from datetime import datetime

    from .learner_model import TermScore
    from .schemas import Student
    from .store import AnswerRow, Event

    if not enabled():
        return

    def load():
        for r in _all("students"):
            st = Student(
                id=r["id"], code=r["code"], name=r["name"], language=r["language"], class_=r["class"],
                xp=r["xp"], streak=r["streak"], created_at=datetime.fromisoformat(r["created_at"]),
                last_active=r.get("last_active"),
            )
            store.students[st.id] = st
            store.term_scores.setdefault(st.id, {})
            store.last_levels.setdefault(st.id, {})
        for r in _all("term_scores"):
            store.term_scores.setdefault(r["student_id"], {})[r["term_id"]] = TermScore(
                subject=r["subject_score"], english=r["english_score"],
                subject_attempts=r["subject_attempts"], english_attempts=r["english_attempts"],
            )
        for r in _all("sentence_levels"):
            store.last_levels.setdefault(r["student_id"], {})[r["sentence_id"]] = r["level"]
        for r in _all("answers"):
            store.answers.append(AnswerRow(
                r["student_id"], r["client_id"], r["question_id"], r["type"], r["correct"], r["time_ms"],
                datetime.fromisoformat(r["created_at"]),
            ))
            store.seen_client_ids.add(r["client_id"])
        for r in _all("events"):
            store.events.append(Event(
                r["student_id"], r["kind"], r["sentence_id"], r["level"], datetime.fromisoformat(r["created_at"])
            ))
        for r in _all("writing_attempts"):
            store.writing_attempts[r["student_id"]] = store.writing_attempts.get(r["student_id"], 0) + 1
        log.info("loaded %d students from supabase", len(store.students))

    _safe("load", load)

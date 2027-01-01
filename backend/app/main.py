"""SETU API. Run: uvicorn app.main:app --reload  (docs at /docs)

Shapes follow the team's shared contract (app/schemas.py, mirrors the app's
src/api/types.ts). Everything is served from memory; Supabase is written in the
background (app/persistence.py). Gemini features live in app/ai.py and always
fall back to a safe answer.
"""

from __future__ import annotations

import csv
import hmac
import io
import logging
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import timedelta
from zoneinfo import ZoneInfo

from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from . import ai, llm, persistence
from .config import (
    AI_CALLS_PER_MINUTE,
    ALLOWED_ORIGINS,
    DEFAULT_CHAPTER,
    MAX_ANSWER_CHARS,
    MAX_IMAGE_BYTES,
    STREAK_TZ,
    XP_CORRECT,
)
from .content import IndexedChapter, load_chapter
from .learner_model import (
    TermScore as Score,
    apply_answer,
    english_independence,
    sentence_level,
)
from .schemas import (
    AnswersIn,
    AnswersOut,
    Chapter,
    DashboardOut,
    DashboardStudent,
    ExplainIn,
    ExplainOut,
    Lang,
    LevelsOut,
    PlacementIn,
    ProgressOut,
    ScanOut,
    ScoresOut,
    TermScoreFull,
    Student,
    StudentCreate,
    StudentCreated,
    TermScore,
    WriteIn,
    WriteOut,
)
from .store import AnswerRow, Event, now, store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("setu.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await run_in_threadpool(persistence.load_into, store)
    yield


app = FastAPI(title="SETU API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"], allow_headers=["*"])

# One lock around score updates: requests run in a thread pool.
_lock = threading.Lock()

# Simple per-student limit on the Gemini endpoints (protects the free quota).
_ai_calls: dict[str, deque] = defaultdict(deque)


def _rate_limit(student_id: str) -> None:
    q, t = _ai_calls[student_id], time.monotonic()
    while q and t - q[0] > 60:
        q.popleft()
    if len(q) >= AI_CALLS_PER_MINUTE:
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    q.append(t)


_teacher_fails: dict[str, deque] = {}


def _teacher_only(key: str | None, who: str = "") -> None:
    """Class data (dashboard, CSV export) needs the teacher key.

    TEACHER_KEY must be set on the server. Without it nobody gets class data (503): the old
    default 2027 is public in the app's code. Wrong keys are limited to 10 a minute per
    caller, so a short PIN can't be guessed by trying them all.
    """
    want = os.environ.get("TEACHER_KEY", "")
    if not want:
        raise HTTPException(503, "TEACHER_KEY is not set on the server")
    q = _teacher_fails.setdefault(who, deque())
    t = time.monotonic()
    while q and t - q[0] > 60:
        q.popleft()
    if len(q) >= 10:
        raise HTTPException(429, "Too many wrong PINs. Wait a minute.")
    if not key or not hmac.compare_digest(key, want):
        q.append(t)
        raise HTTPException(401, "teacher key required")


def _touch_streak(st: Student) -> None:
    today = now().astimezone(ZoneInfo(STREAK_TZ)).date()
    if st.last_active == today:
        return
    st.streak = st.streak + 1 if st.last_active == today - timedelta(days=1) else 1
    st.last_active = today


# ---- helpers ------------------------------------------------------------------


def _student(student_id: str) -> Student:
    st = store.students.get(student_id)
    if st is None:
        raise HTTPException(404, "student not found")
    return st


def _chapter(chapter_id: str | None, lang: str) -> IndexedChapter:
    cid = chapter_id or DEFAULT_CHAPTER
    ich = load_chapter(cid, lang)
    if ich is None:
        raise HTTPException(404, f"chapter {cid} not available in '{lang}'")
    return ich


def _scores(student_id: str) -> list[TermScore]:
    return [
        TermScore(
            term_id=t,
            subject_score=s.subject,
            english_score=s.english,
            subject_attempts=s.subject_attempts,
            english_attempts=s.english_attempts,
        )
        for t, s in sorted(store.term_scores[student_id].items())
    ]


def _scores_map(student_id: str) -> dict[str, TermScoreFull]:
    return {
        t: TermScoreFull(
            subject_score=s.subject,
            english_score=s.english,
            subject_attempts=s.subject_attempts,
            english_attempts=s.english_attempts,
        )
        for t, s in sorted(store.term_scores[student_id].items())
    }


def _levels(student_id: str, ich: IndexedChapter) -> LevelsOut:
    """Compute every sentence's level and remember it, so the next change is one step."""
    scores = store.term_scores[student_id]
    last = store.last_levels[student_id]
    levels, explain = {}, []
    for sid in ich.sentence_order:
        sl = sentence_level(ich.sentences[sid].terms, scores, previous=last.get(sid))
        last[sid] = levels[sid] = sl.level
        if sl.explain_glow:
            explain.append(sid)
    return LevelsOut(levels=levels, explain=explain)


def _independence(student_id: str, since_days: int | None = 7) -> float:
    since = now() - timedelta(days=since_days) if since_days else None
    return english_independence(
        e.level
        for e in store.events
        if e.student_id == student_id and e.kind == "read" and e.level and (since is None or e.created_at >= since)
    )


# ---- endpoints ----------------------------------------------------------------


@app.get("/health")
def health() -> dict:
    """Cheap check for uptime pings (keeps a free server awake)."""
    return {"ok": True, "ai_mode": ai.mode(), "database": "supabase" if persistence.enabled() else "memory"}


@app.get("/health/ai")
def health_ai() -> dict:
    """Makes one tiny Gemini call. Run it before every demo."""
    return llm.ping()


@app.post("/students", response_model=StudentCreated)
def create_student(data: StudentCreate, bg: BackgroundTasks) -> StudentCreated:
    with _lock:
        st = store.create_student(data)
    bg.add_task(persistence.save_student, st)
    return StudentCreated(student_id=st.id, code=st.code)


@app.get("/students/by-code/{code}", response_model=Student)
def student_by_code(
    code: str, request: Request, key: str | None = None, x_teacher_key: str | None = Header(None)
) -> Student:
    """Teacher only: look a student up by code (name + id). Codes are short and guessable
    (name + 3 characters), and the student app doesn't use this, so it needs the teacher key."""
    _teacher_only(key or x_teacher_key, request.client.host if request.client else "")
    st = store.by_code(code)
    if st is None:
        raise HTTPException(404, "no student with that code")
    return st


@app.get("/chapters/{chapter_id}", response_model=Chapter)
def get_chapter(chapter_id: str, lang: Lang = "hi") -> Chapter:
    return _chapter(chapter_id, lang).chapter


@app.post("/placement", response_model=ScoresOut)
def placement(data: PlacementIn, bg: BackgroundTasks) -> ScoresOut:
    st = _student(data.student_id)
    ich = _chapter(data.chapter_id, st.language)
    # Fresh start: every term at the default score, then apply each placement
    # answer to its term, exactly like the app's mock does.
    scores = {t: Score() for t in ich.glossary}
    for a in data.answers:
        scores[a.term_id] = apply_answer(scores.get(a.term_id, Score()), a.type, a.correct)
    with _lock:
        store.term_scores[st.id] = scores
        store.last_levels[st.id] = {}
        out = ScoresOut(scores=_scores_map(st.id))
    bg.add_task(persistence.save_term_scores, st.id, dict(scores))
    return out


@app.get("/students/{student_id}/levels", response_model=LevelsOut)
def get_levels(bg: BackgroundTasks, student_id: str, chapter: str = DEFAULT_CHAPTER) -> LevelsOut:
    st = _student(student_id)
    with _lock:
        out = _levels(st.id, _chapter(chapter, st.language))
    bg.add_task(persistence.save_levels, st.id, dict(out.levels))
    return out


@app.post("/answers", response_model=AnswersOut)
def post_answers(data: AnswersIn, bg: BackgroundTasks) -> AnswersOut:
    """One answer, or a batch synced after the phone was offline.

    Idempotent: an answer whose client_id was already received is skipped,
    so the phone can safely resend its whole queue after a bad connection.
    Answering a paragraph's questions also records its sentences as "read"
    at the level they were shown, which feeds English independence %.
    """
    st = _student(data.student_id)
    ich = _chapter(data.chapter_id, st.language)
    # Question ids are the same in every language. A student who switched language in the app
    # (e.g. Assamese -> Hindi for lesson 2) answers questions that their own chapter lacks:
    # accept those from the other languages' chapters instead of rejecting the whole batch.
    others = [load_chapter(ich.chapter.chapter_id, lang) for lang in ("hi", "mr", "as") if lang != st.language]
    questions = {qid: q for c in others if c for qid, q in c.questions.items()} | ich.questions
    unknown = [a.question_id for a in data.answers if a.question_id not in questions]
    if unknown:
        # Skip, don't fail: one bad answer must not block every later answer queued on the phone.
        log.warning("answers: skipped %d unknown question(s), e.g. %s", len(unknown), unknown[0])
        data = data.model_copy(update={"answers": [a for a in data.answers if a.question_id in questions]})
    with _lock:
        return _apply_answers(st, ich, data, bg, questions)


def _apply_answers(
    st: Student, ich: IndexedChapter, data: AnswersIn, bg: BackgroundTasks, questions: dict | None = None
) -> AnswersOut:
    questions = questions or ich.questions
    scores = store.term_scores[st.id]
    last = store.last_levels[st.id]
    read_paragraphs: set[str] = set()
    n_answers, n_events = len(store.answers), len(store.events)
    for a in sorted(data.answers, key=lambda a: a.answered_at or now()):
        if a.client_id in store.seen_client_ids:
            continue
        q = questions[a.question_id]
        store.seen_client_ids.add(a.client_id)
        pid = ich.paragraph_of.get(q.id)
        if pid and pid not in read_paragraphs:
            read_paragraphs.add(pid)
            for sid in ich.paragraph_sentences[pid]:
                store.events.append(Event(st.id, "read", sid, last.get(sid), a.answered_at or now()))
        for t in q.terms:
            scores[t] = apply_answer(scores.get(t, Score()), q.type, a.correct)
        st.xp += XP_CORRECT if a.correct else 0
        store.answers.append(
            AnswerRow(st.id, a.client_id, q.id, q.type, a.correct, a.time_ms, a.answered_at or now())
        )
    new_answers, new_events = store.answers[n_answers:], store.events[n_events:]
    if new_answers:
        _touch_streak(st)
    lv = _levels(st.id, ich)
    bg.add_task(persistence.save_answers, list(new_answers))
    bg.add_task(persistence.save_events, list(new_events))
    bg.add_task(persistence.save_term_scores, st.id, dict(scores))
    bg.add_task(persistence.save_levels, st.id, dict(lv.levels))
    bg.add_task(persistence.save_student, st)
    return AnswersOut(levels=lv.levels, explain=lv.explain, scores=_scores_map(st.id), xp=st.xp)


@app.post("/explain", response_model=ExplainOut)
def explain(data: ExplainIn) -> ExplainOut:
    st = _student(data.student_id)
    ich = _chapter(None, data.lang)
    s = ich.sentences.get(data.sentence_id) or ai.scanned_sentence(data.sentence_id)
    if s is None:
        raise HTTPException(404, "sentence not found")
    _rate_limit(st.id)
    return ai.explain(s, ich, data.lang, store.last_levels[st.id].get(s.id, 1))


@app.post("/write", response_model=WriteOut)
def write(data: WriteIn, bg: BackgroundTasks) -> WriteOut:
    st = _student(data.student_id)
    if len(data.answer) > MAX_ANSWER_CHARS:
        raise HTTPException(413, f"answer longer than {MAX_ANSWER_CHARS} characters")
    if not data.answer.strip():
        raise HTTPException(422, "write an answer first")
    if data.question_id not in ai.EXAM_QUESTIONS:
        raise HTTPException(404, "unknown question")
    _rate_limit(st.id)
    n = store.writing_attempts.get(st.id, 0)
    store.writing_attempts[st.id] = n + 1
    mode = data.help_mode or ("rewrite" if n < 3 else "hints" if n < 6 else "score")
    out = ai.improve_writing(data.answer, data.question_id, st.language, mode)
    bg.add_task(persistence.save_writing_attempt, {
        "student_id": st.id, "question_id": data.question_id, "original": data.answer,
        "improved": out.improved, "help_mode": out.help_mode, "score": out.score,
    })
    return out


@app.post("/scan", response_model=ScanOut)
async def scan(
    bg: BackgroundTasks, student_id: str = Form(...), lang: Lang = Form(...), image: UploadFile = File(...)
) -> ScanOut:
    st = _student(student_id)
    mime = image.content_type or "image/jpeg"
    if not mime.startswith("image/"):
        raise HTTPException(415, "please upload a photo")
    data = await image.read()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "photo is too large (max 8 MB)")
    _rate_limit(st.id)
    out = await run_in_threadpool(ai.scan_page, data, lang, mime)

    def record() -> None:
        path = persistence.upload_scan_image(f"{st.id}/{int(time.time())}.jpg", data, mime)
        persistence.save_scan({
            "student_id": st.id, "image_url": path, "status": "sample" if out.mock else "done",
            "result_json": out.model_dump(by_alias=True),
        })

    bg.add_task(record)
    return out


@app.get("/students/{student_id}/progress", response_model=ProgressOut)
def progress(student_id: str) -> ProgressOut:
    st = _student(student_id)
    return ProgressOut(independence_pct=_independence(st.id), xp=st.xp, streak=st.streak, terms=_scores(st.id))


@app.get("/dashboard", response_model=DashboardOut)
def dashboard(request: Request, key: str | None = None, x_teacher_key: str | None = Header(None)) -> DashboardOut:
    _teacher_only(key or x_teacher_key, request.client.host if request.client else "")
    return DashboardOut(
        students=[
            DashboardStudent(
                id=st.id,
                name=st.name,
                language=st.language,
                independence_pct=_independence(st.id, since_days=None),
                terms=_scores(st.id),
            )
            for st in store.students.values()
        ]
    )


EXPORT_COLUMNS = [
    "record", "student_code", "language", "client_id", "question_id", "type", "correct", "time_ms",
    "created_at", "term_id", "subject_score", "english_score", "subject_attempts", "english_attempts",
]


@app.get("/export/answers", response_class=Response)
def export_answers(request: Request, key: str | None = None, x_teacher_key: str | None = Header(None)) -> Response:
    """CSV for the study analysis: every answer, then every term score.

    One long table; filter on the `record` column ("answer" or "term_score").
    Students appear only by their code; names are never exported.
    """
    _teacher_only(key or x_teacher_key, request.client.host if request.client else "")
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EXPORT_COLUMNS)
    w.writeheader()
    for a in store.answers:
        st = store.students.get(a.student_id)
        w.writerow({
            "record": "answer", "student_code": st.code if st else "", "language": st.language if st else "",
            "client_id": a.client_id, "question_id": a.question_id, "type": a.type, "correct": int(a.correct),
            "time_ms": a.time_ms if a.time_ms is not None else "", "created_at": a.created_at.isoformat(),
        })
    for sid, terms in store.term_scores.items():
        st = store.students[sid]
        for t in _scores(sid):
            w.writerow({"record": "term_score", "student_code": st.code, "language": st.language, **t.model_dump()})
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="setu_answers.csv"'},
    )

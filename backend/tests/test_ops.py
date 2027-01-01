"""Streak, teacher key, and Supabase write-through (with a fake client)."""
from datetime import timedelta

from fastapi.testclient import TestClient

from app import persistence
from app.main import app
from app.store import store

c = TestClient(app)


def _student():
    return c.post("/students", json={"name": "Meena", "language": "mr", "class": 11}).json()["student_id"]


def _answer(sid, cid):
    return c.post("/answers", json={"student_id": sid, "answers": [
        {"client_id": cid, "question_id": "l1p1q1", "correct": True, "time_ms": 1000}]}).json()


def test_streak_counts_consecutive_days():
    sid = _student()
    _answer(sid, f"{sid}-1")
    st = store.students[sid]
    assert st.streak == 1
    st.last_active = st.last_active - timedelta(days=1)  # pretend yesterday
    _answer(sid, f"{sid}-2")
    assert st.streak == 2
    st.last_active = st.last_active - timedelta(days=3)  # missed days
    _answer(sid, f"{sid}-3")
    assert st.streak == 1
    assert c.get(f"/students/{sid}/progress").json()["streak"] == 1


def test_dashboard_needs_teacher_key(monkeypatch):
    from app import main
    main._teacher_fails.clear()
    monkeypatch.delenv("TEACHER_KEY", raising=False)
    # no TEACHER_KEY on the server: refuse everyone (2027 is public in the app's code)
    assert c.get("/dashboard", headers={"X-Teacher-Key": "2027"}).status_code == 503
    monkeypatch.setenv("TEACHER_KEY", "4821")
    assert c.get("/dashboard").status_code == 401
    assert c.get("/dashboard", headers={"X-Teacher-Key": "2027"}).status_code == 401
    assert c.get("/dashboard", headers={"X-Teacher-Key": "4821"}).status_code == 200


def test_wrong_teacher_keys_are_limited(monkeypatch):
    from app import main
    main._teacher_fails.clear()
    monkeypatch.setenv("TEACHER_KEY", "4821")
    for k in range(10):
        assert c.get("/dashboard", params={"key": f"{k:04d}"}).status_code == 401
    assert c.get("/dashboard", params={"key": "4821"}).status_code == 429
    main._teacher_fails.clear()


def test_student_lookup_by_code_needs_teacher_key(monkeypatch):
    from app import main
    main._teacher_fails.clear()
    monkeypatch.setenv("TEACHER_KEY", "4821")
    code = c.post("/students", json={"name": "Meena", "language": "mr", "class": 11}).json()["code"]
    assert c.get(f"/students/by-code/{code}").status_code == 401
    assert c.get(f"/students/by-code/{code}", headers={"X-Teacher-Key": "4821"}).status_code == 200


def test_export_needs_teacher_key_when_set(monkeypatch):
    from app import main
    main._teacher_fails.clear()
    monkeypatch.setenv("TEACHER_KEY", "secret")
    assert c.get("/export/answers").status_code == 401
    assert c.get("/export/answers", params={"key": "secret"}).status_code == 200
    assert c.get("/export/answers", headers={"X-Teacher-Key": "secret"}).status_code == 200


class FakeTable:
    def __init__(self, db, name):
        self.db, self.name = db, name

    def upsert(self, rows, **kw):
        self.db.writes.append((self.name, "upsert", rows))
        return self

    def insert(self, rows):
        self.db.writes.append((self.name, "insert", rows))
        return self

    def execute(self):
        return type("R", (), {"data": []})()


class FakeDB:
    def __init__(self):
        self.writes = []

    def table(self, name):
        return FakeTable(self, name)


def test_answers_are_written_to_supabase_in_background(monkeypatch):
    db = FakeDB()
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "k")
    monkeypatch.setattr(persistence, "_db", lambda: db)
    sid = _student()
    _answer(sid, f"{sid}-sb")
    tables = {t for t, _, _ in db.writes}
    assert {"students", "answers", "term_scores", "sentence_levels", "events"} <= tables
    ans = next(rows for t, _, rows in db.writes if t == "answers")
    assert ans[0]["client_id"] == f"{sid}-sb" and "name" not in ans[0]


def test_database_errors_never_break_requests(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "k")

    def boom():
        raise RuntimeError("db down")

    monkeypatch.setattr(persistence, "_db", boom)
    sid = _student()
    assert _answer(sid, f"{sid}-down")["xp"] == 10

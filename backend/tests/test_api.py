"""API tests against the app's own fixture chapter (src/api/fixtures/chapter_hi.json),
using the same request shapes as the frontend's src/api/real.ts."""
from fastapi.testclient import TestClient

from app.config import DEFAULT_CHAPTER as CH
from app.main import app

c = TestClient(app)


def _student(name="Ravi", lang="hi"):
    r = c.post("/students", json={"name": name, "language": lang, "class": 11})
    assert r.status_code == 200, r.text
    return r.json()


def _chapter(lang="hi"):
    r = c.get(f"/chapters/{CH}", params={"lang": lang})
    assert r.status_code == 200, r.text
    return r.json()


def test_demo_flow():
    st = _student()
    sid = st["student_id"]
    assert st["code"].startswith("RAVI-")
    chapter = _chapter()

    # placement answers carry term_id and type, as in the app
    r = c.post("/placement", json={"student_id": sid, "answers": [
        {"question_id": "pq1", "term_id": "force", "type": "english", "correct": True},
        {"question_id": "pq2", "term_id": "force", "type": "subject", "correct": True},
    ]})
    assert r.status_code == 200, r.text
    scores = r.json()["scores"]
    assert scores["force"]["english_score"] == 0.45 and scores["force"]["english_attempts"] == 1
    assert scores["momentum"]["english_score"] == 0.3  # untouched term: default
    lv = c.get(f"/students/{sid}/levels", params={"chapter": CH}).json()
    # one right English answer (0.45) is not enough for L4: every sentence starts code-mixed (L3)
    assert set(lv["levels"].values()) == {3}
    # default subject_score 0.3 < WEAK_SUBJECT 0.4, so untested terms glow (same as the app)
    assert lv["explain"]

    # first paragraph: Hindi question right, English question wrong
    p = chapter["lessons"][0]["paragraphs"][0]
    qs = next(q for q in p["questions"] if q["type"] == "subject")
    qe = next(q for q in p["questions"] if q["type"] == "english")
    batch = {"student_id": sid, "answers": [
        {"client_id": "a1", "question_id": qs["id"], "correct": True, "time_ms": 3000},
        {"client_id": "a2", "question_id": qe["id"], "correct": False, "time_ms": 5000},
    ]}
    r = c.post("/answers", json=batch).json()
    assert r["xp"] == 10
    dropped = [s["id"] for s in p["sentences"] if set(s["terms"]) & set(qe["terms"])]
    assert dropped and all(r["levels"][sid_] == 2 for sid_ in dropped)  # 0.45 - 0.2 = 0.25 -> L2, one step from L3
    # resending the same queue (offline sync retry) changes nothing
    again = c.post("/answers", json=batch).json()
    assert again["xp"] == 10 and again["scores"] == r["scores"]

    prog = c.get(f"/students/{sid}/progress").json()
    assert prog["independence_pct"] == 0.0 and prog["xp"] == 10 and prog["terms"]

    s0 = p["sentences"][0]["id"]
    ex = c.post("/explain", json={"student_id": sid, "sentence_id": s0, "lang": "hi"}).json()
    assert ex["explanation"]
    for mode in ("rewrite", "hints", "score"):
        w = c.post("/write", json={"student_id": sid, "question_id": "w_l1_1", "answer": "momentum badalne ki rate",
                                   "help_mode": mode}).json()
        assert isinstance(w["improved"], str) and 0 <= w["score"] <= 10
    s = c.post("/scan", data={"student_id": sid, "lang": "hi"},
               files={"image": ("scan.jpg", b"x", "image/jpeg")}).json()
    assert s["sentences"]
    assert any(row["id"] == sid for row in c.get("/dashboard", headers={"X-Teacher-Key": "2027"}).json()["students"])


def test_marathi_falls_back_to_hindi_fixture_until_content_exists():
    assert _chapter("mr")["language"] == "mr"


def test_export_has_codes_not_names():
    st = _student("Sunita")
    c.post("/answers", json={"student_id": st["student_id"], "answers": [
        {"client_id": "x1", "question_id": "l1p1q2", "correct": True, "time_ms": 4200}]})
    r = c.get("/export/answers", params={"key": "2027"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.splitlines()
    assert lines[0].startswith("record,student_code")
    assert any(l.startswith("answer," + st["code"]) and ",l1p1q2," in l and ",1,4200," in l for l in lines)
    assert "Sunita" not in r.text


def test_unknown_student_404():
    assert c.get("/students/nope/levels").status_code == 404


def test_bad_answer_in_queue_does_not_block_the_rest():
    """Live: one unsendable answer kept the phone's whole queue stuck (400 on every retry)."""
    st = _student("Queue")
    r = c.post("/answers", json={"student_id": st["student_id"], "answers": [
        {"client_id": "q-bad", "question_id": "no_such_question", "correct": True, "time_ms": 1000},
        {"client_id": "q-ok", "question_id": "l1p1q2", "correct": True, "time_ms": 1000}]})
    assert r.status_code == 200 and r.json()["xp"] == 10


def test_student_who_switched_language_can_answer_other_lessons():
    """An Assamese student (1 lesson) who switches to Hindi answers lesson 2 questions."""
    st = _student("Bina", lang="as")
    hi = _chapter("hi")
    qid = hi["lessons"][1]["paragraphs"][0]["questions"][0]["id"]
    r = c.post("/answers", json={"student_id": st["student_id"], "answers": [
        {"client_id": "as-l2", "question_id": qid, "correct": True, "time_ms": 1000}]})
    assert r.status_code == 200 and r.json()["xp"] == 10

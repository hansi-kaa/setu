"""AI features with Gemini faked: shaping, caching, glossary lock, fallbacks."""
import pytest
from fastapi.testclient import TestClient

from app import ai, llm
from app.config import DEFAULT_CHAPTER
from app.content import load_chapter
from app.main import _ai_calls, app

c = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    ai._cache.clear()
    _ai_calls.clear()
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    yield


def fake(monkeypatch, answers):
    """answers: schema class name -> object or callable(prompt) returning one (or None)."""
    calls = []

    def generate(prompt, schema, *, system, timeout_s, image=None):
        calls.append(schema.__name__)
        a = answers.get(schema.__name__)
        a = a(prompt) if callable(a) else a
        return None if a is None else schema.model_validate(a)

    monkeypatch.setattr(llm, "generate", generate)
    return calls


def _student():
    return c.post("/students", json={"name": "Asha", "language": "hi", "class": 11}).json()["student_id"]


def test_explain_uses_gemini_and_caches(monkeypatch):
    calls = fake(monkeypatch, {"_ExplainLLM": {"explanation": "संवेग = द्रव्यमान × वेग।"}})
    sid = _student()
    sent = load_chapter(DEFAULT_CHAPTER, "hi").sentence_order[0]
    for _ in range(2):
        r = c.post("/explain", json={"student_id": sid, "sentence_id": sent, "lang": "hi"}).json()
        assert r == {"explanation": "संवेग = द्रव्यमान × वेग।", "mock": False}
    assert calls == ["_ExplainLLM"]  # second answer came from the cache


def test_explain_falls_back_when_gemini_fails(monkeypatch):
    fake(monkeypatch, {"_ExplainLLM": None})
    sid = _student()
    sent = load_chapter(DEFAULT_CHAPTER, "hi").sentence_order[0]
    r = c.post("/explain", json={"student_id": sid, "sentence_id": sent, "lang": "hi"}).json()
    assert r["mock"] and r["explanation"].startswith("सरल शब्दों में")


WRITE = {
    "improved": "Force is a push or pull. It can change the speed of a body.",
    "changes": [{"from_text": "dhakka ya khinchav", "to_text": "push or pull", "reason": "Exam में English शब्द।"}],
    "hints": ["'dhakka' के लिए English शब्द लिखो।"],
    "score": 4,
}


def test_write_help_fades_across_modes_with_one_gemini_call(monkeypatch):
    calls = fake(monkeypatch, {"_WriteLLM": WRITE})
    sid = _student()
    body = {"student_id": sid, "question_id": "w_l1_1", "answer": "force ek dhakka ya khinchav hai"}
    r = c.post("/write", json={**body, "help_mode": "rewrite"}).json()
    assert r["improved"] == WRITE["improved"] and r["changes"][0] == {
        "from": "dhakka ya khinchav", "to": "push or pull", "reason": "Exam में English शब्द।"}
    h = c.post("/write", json={**body, "help_mode": "hints"}).json()
    assert h["improved"] == body["answer"] and h["changes"][0]["to"] == "" and h["hints"]
    s = c.post("/write", json={**body, "help_mode": "score"}).json()
    assert s["changes"] == [] and s["score"] == 4
    assert calls == ["_WriteLLM"]


def test_write_prompt_has_question_but_no_student_identity(monkeypatch):
    seen = {}
    fake(monkeypatch, {"_WriteLLM": lambda p: seen.setdefault("p", p) and WRITE})
    sid = _student()
    c.post("/write", json={"student_id": sid, "question_id": "w_l1_1", "answer": "बल धक्का है", "help_mode": "rewrite"})
    assert "What is a force?" in seen["p"] and "Asha" not in seen["p"] and sid not in seen["p"]


def test_write_fallback_replaces_official_terms(monkeypatch):
    fake(monkeypatch, {"_WriteLLM": None})
    sid = _student()
    r = c.post("/write", json={"student_id": sid, "question_id": "w_l1_1", "answer": "बल एक push है",
                               "help_mode": "rewrite"}).json()
    assert r["mock"] and "force" in r["improved"].lower() and r["improved"].endswith(".")


def test_scan_reads_generates_and_locks_terms(monkeypatch):
    english = ["The momentum of a body is the product of its mass and velocity."]
    good = {"index": 0,
            "l1": "किसी वस्तु का संवेग उसके द्रव्यमान और वेग का गुणनफल है।",
            "l2": "किसी वस्तु का संवेग (momentum) उसके द्रव्यमान (mass) और वेग (velocity) का गुणनफल है।",
            "l3": "किसी body का momentum उसके mass और velocity का product है।",
            "l4": "The momentum (संवेग) of a body is the product of its mass and velocity.",
            "l5": "Momentum is mass times velocity."}
    calls = fake(monkeypatch, {"_ScanRead": {"sentences": english}, "_LevelsLLM": {"items": [good]}})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "hi"},
               files={"image": ("p.jpg", b"jpegbytes", "image/jpeg")}).json()
    s = r["sentences"][0]
    assert not r["mock"] and s["levels"]["6"] == english[0]
    assert set(s["terms"]) >= {"momentum", "mass", "velocity"}
    assert s["levels"]["5"] == good["l5"]
    # explain works on a scanned sentence
    fake(monkeypatch, {"_ExplainLLM": {"explanation": "ok"}})
    assert c.post("/explain", json={"student_id": sid, "sentence_id": s["id"], "lang": "hi"}).status_code == 200
    # same photo again: served from cache, no new Gemini calls
    n = len(calls)
    c.post("/scan", data={"student_id": sid, "lang": "hi"}, files={"image": ("p.jpg", b"jpegbytes", "image/jpeg")})
    assert len(calls) == n


def test_scan_level_failing_lock_falls_back_to_nearest_valid(monkeypatch):
    english = ["The momentum of a body changes."]
    bad = {"index": 0, "l1": "वस्तु की गति-मात्रा बदलती है।",  # wrong Hindi term for momentum
           "l2": "वस्तु का संवेग (momentum) बदलता है।", "l3": "body का momentum बदलता है।",
           "l4": "The momentum (संवेग) of a body changes.", "l5": "A body's momentum changes."}
    calls = fake(monkeypatch, {"_ScanRead": {"sentences": english}, "_LevelsLLM": {"items": [bad]}})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "hi"},
               files={"image": ("q.jpg", b"other", "image/jpeg")}).json()
    lv = r["sentences"][0]["levels"]
    assert lv["1"] == bad["l2"]  # L1 failed the lock twice -> nearest valid level
    assert calls.count("_LevelsLLM") == 2  # one regeneration attempt


def test_scan_unreadable_page_returns_sample_with_warning(monkeypatch):
    fake(monkeypatch, {"_ScanRead": {"sentences": []}})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "hi"},
               files={"image": ("x.jpg", b"blank", "image/jpeg")}).json()
    assert r["mock"] and "sharper photo" in r["warning"] and r["sentences"]


def test_scan_rejects_non_images():
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "hi"}, files={"image": ("a.pdf", b"x", "application/pdf")})
    assert r.status_code == 415


def test_rate_limit(monkeypatch):
    fake(monkeypatch, {"_ExplainLLM": {"explanation": "ok"}})
    sid = _student()
    sent = load_chapter(DEFAULT_CHAPTER, "hi").sentence_order[0]
    codes = [c.post("/explain", json={"student_id": sid, "sentence_id": sent, "lang": "hi"}).status_code
             for _ in range(13)]
    assert codes[:12] == [200] * 12 and codes[12] == 429


def test_tag_terms_prefers_longest_and_plurals():
    g = load_chapter(DEFAULT_CHAPTER, "hi").glossary
    tags = ai.tag_terms("Forces act. The net force is zero.", g)
    assert "net_force" in tags

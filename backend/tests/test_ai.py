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

    def generate(prompt, schema, *, system, timeout_s, image=None, **_kw):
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


def test_write_rejects_empty_answer_and_unknown_question_without_gemini(monkeypatch):
    calls = fake(monkeypatch, {"_WriteLLM": WRITE})
    sid = _student()
    assert c.post("/write", json={"student_id": sid, "question_id": "w_l1_1", "answer": "   "}).status_code == 422
    assert c.post("/write", json={"student_id": sid, "question_id": "made_up", "answer": "hello"}).status_code == 404
    assert calls == []


def test_scan_drops_runaway_level_text(monkeypatch):
    english = ["5.5 Momentum"]
    loop = {"index": 0, "l1": "संवेग", "l2": "संवेग (momentum)", "l3": "Momentum", "l4": "Momentum (संवेग)",
            "l5": "Momentum " + "and more words " * 10000}
    fake(monkeypatch, {"_ScanRead": {"sentences": english}, "_LevelsLLM": {"items": [loop]}})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "hi"},
               files={"image": ("loop.jpg", b"loop", "image/jpeg")}).json()
    lv = r["sentences"][0]["levels"]
    assert all(len(t) < 200 for t in lv.values())
    assert lv["5"] in (english[0], loop["l4"])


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


def test_scan_keeps_speed_and_velocity_apart(monkeypatch):
    """Real pages say "speed"; it must be चाल, not वेग (which is velocity)."""
    english = ["A river is flowing from west to east at a speed of 5 m per min."]
    seen = {}

    def levels(prompt):
        seen["p"] = prompt
        return {"items": [{"index": 0,
                           "l1": "एक नदी पश्चिमेकडून पूर्वेकडे ५ मी प्रति मिनिट या वेगाने वाहत आहे.",  # वेग = wrong
                           "l2": "एक नदी पश्चिमेकडून पूर्वेकडे ५ मी प्रति मिनिट या चालीने (speed) वाहत आहे.",
                           "l3": "एक river west पासून east कडे 5 m per min च्या speed ने वाहत आहे.",
                           "l4": "A river is flowing from west to east at a speed (चाल) of 5 m per min.",
                           "l5": "A river flows from west to east at a speed of 5 m per min."}]}

    fake(monkeypatch, {"_ScanRead": {"sentences": english}, "_LevelsLLM": levels})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "mr"},
               files={"image": ("r.jpg", b"river", "image/jpeg")}).json()
    s = r["sentences"][0]
    assert "speed -> चाल" in seen["p"] and "speed" in s["terms"] and s["glosses"]["speed"] == "चाल"
    assert "वेगाने" not in s["levels"]["1"]  # the वेग version failed the lock and was replaced


def test_scan_retries_when_first_read_skips_everything(monkeypatch):
    """A photographed exercise question once came back empty ("not body text"); a second,
    plain transcription must rescue it instead of showing 'could not read'."""
    english = ["A river is flowing from west to east at a speed of 5 m per min."]
    prompts_seen = []

    def read(prompt):
        prompts_seen.append(prompt)
        return {"sentences": [] if len(prompts_seen) == 1 else english}

    calls = fake(monkeypatch, {"_ScanRead": read, "_LevelsLLM": {"items": []}})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "mr"},
               files={"image": ("e.jpg", b"exercise", "image/jpeg")}).json()
    assert not r["mock"] and r["sentences"][0]["levels"]["6"] == english[0]
    assert calls.count("_ScanRead") == 2 and "write each sentence out" in prompts_seen[1]


def test_scan_read_service_down_says_so(monkeypatch):
    fake(monkeypatch, {"_ScanRead": None})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "hi"},
               files={"image": ("d.jpg", b"down", "image/jpeg")}).json()
    assert r["mock"] and "did not answer" in r["warning"]


def test_scan_rejects_detached_marathi_ending(monkeypatch):
    """"या चाल ने" is wrong Marathi; "या चालीने" is right. The lock must catch the first."""
    english = ["A river is flowing from west to east at a speed of 5 m per min."]
    first = {"index": 0,
             "l1": "एक नदी पश्चिमेकडून पूर्वेकडे ५ मीटर प्रति मिनिट या चाल ने वाहत आहे.",
             "l2": "एक नदी पश्चिमेकडून पूर्वेकडे ५ मीटर प्रति मिनिट या चालीने (speed) वाहत आहे.",
             "l3": "एक river west पासून east कडे 5 m per min च्या speed ने वाहत आहे.",
             "l4": "A river is flowing from west to east at a speed (चाल) of 5 m per min.",
             "l5": "A river flows from west to east at a speed of 5 m per min."}
    fixed = {**first, "l1": "एक नदी पश्चिमेकडून पूर्वेकडे ५ मीटर प्रति मिनिट या चालीने वाहत आहे."}
    answers = iter([{"items": [first]}, {"items": [fixed]}])
    calls = fake(monkeypatch, {"_ScanRead": {"sentences": english}, "_LevelsLLM": lambda p: next(answers)})
    sid = _student()
    r = c.post("/scan", data={"student_id": sid, "lang": "mr"},
               files={"image": ("m.jpg", b"endings", "image/jpeg")}).json()
    lv = r["sentences"][0]["levels"]
    # the split ending is repaired in place, so no second Gemini call is needed
    assert lv["1"] == fixed["l1"] and calls.count("_LevelsLLM") == 1
    assert lv["3"] == first["l3"]  # English "speed ने" at L3 is code-mixed style, not checked


def test_hindi_postpositions_stay_separate():
    from app.glossary_lock import check_sentence
    from app.schemas import GlossaryEntry
    g = {"speed": GlossaryEntry(id="speed", en="speed", hi="चाल", mr="चाल")}
    assert check_sentence({1: "नदी 5 मीटर प्रति मिनट की चाल से बहती है।"}, ["speed"], g, "hi").ok
    assert not check_sentence({1: "नदी या चाल ने वाहते."}, ["speed"], g, "mr").ok
    assert check_sentence({1: "नदी या चालीने वाहते."}, ["speed"], g, "mr").ok


def test_scan_repairs_ending_split_by_bracket(monkeypatch):
    """Live 1 Jan: L1 and L2 both came back as "स्थिर चाल (speed) ने रोल करतो" (L1 fell back to L2)."""
    english = ["A ball rolls on a smooth floor with a constant speed."]
    item = {"index": 0,
            "l1": "एक चेंडू गुळगुळीत जमिनीवर एका स्थिर चाल ने रोल करतो.",
            "l2": "एक चेंडू गुळगुळीत जमिनीवर एका स्थिर चाल (speed) ने रोल करतो.",
            "l3": "एक ball smooth floor वर constant speed ने roll करतो.",
            "l4": "A ball rolls on a smooth floor with a constant speed (चाल).",
            "l5": "A ball rolls on a smooth floor at a constant speed."}
    fake(monkeypatch, {"_ScanRead": {"sentences": english}, "_LevelsLLM": {"items": [item]}})
    sid = _student()
    lv = c.post("/scan", data={"student_id": sid, "lang": "mr"},
                files={"image": ("b.jpg", b"ball", "image/jpeg")}).json()["sentences"][0]["levels"]
    assert lv["1"] == "एक चेंडू गुळगुळीत जमिनीवर एका स्थिर चालीने रोल करतो."
    assert lv["2"] == "एक चेंडू गुळगुळीत जमिनीवर एका स्थिर चालीने (speed) रोल करतो."


def test_join_marathi_endings_other_terms():
    from app.glossary_lock import join_marathi_endings as j
    forms = ["चाल", "बल", "परिणामी बल", "वेग", "संवेग", "त्वरण"]
    assert j("परिणामी बल मुळे", forms) == "परिणामी बलामुळे"
    assert j("वेग (velocity) च्या दिशेने", forms) == "वेगाच्या (velocity) दिशेने"
    assert j("त्वरण त बदल", forms) == "त्वरणात बदल"
    assert j("संवेग ही सदिश राशी आहे", forms) == "संवेग ही सदिश राशी आहे"  # ही is not an ending here
    assert j("चालीने जातो", forms) == "चालीने जातो"  # already right: unchanged

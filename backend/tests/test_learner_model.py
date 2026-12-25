import json
from pathlib import Path

import pytest

from app.config import WEAK_SUBJECT
from app.learner_model import (
    TermScore, apply_answer, english_independence, sentence_level,
    step_towards, target_level,
)

CASES = json.loads((Path(__file__).resolve().parents[2] / "shared" / "learner_cases.json").read_text())


@pytest.mark.parametrize("c", CASES["target_level"])
def test_target_level_matches_frontend(c):
    assert target_level(c["english"], c["english_attempts"]) == c["level"]


@pytest.mark.parametrize("c", CASES["step_towards"])
def test_step_towards_matches_frontend(c):
    assert step_towards(c["previous"], c["target"]) == c["level"]


@pytest.mark.parametrize("c", CASES["apply_answer"])
def test_apply_answer_matches_frontend(c):
    s = TermScore(subject=c["start"], english=c["start"])
    s2 = apply_answer(s, c["kind"], c["correct"])
    assert getattr(s2, c["kind"]) == c["score"]


def _score(d):
    return TermScore(subject=d["subject_score"], english=d["english_score"],
                     subject_attempts=d["subject_attempts"], english_attempts=d["english_attempts"])


@pytest.mark.parametrize("c", CASES["sentence"], ids=lambda c: c["_why"])
def test_sentence_matches_frontend(c):
    sl = sentence_level(c["terms"], {k: _score(v) for k, v in c["scores"].items()})
    assert (sl.level, sl.explain_glow) == (c["level"], c["explain"])


def test_default_score_matches_frontend_empty_score():
    assert (TermScore().subject, TermScore().english) == (0.3, 0.3)


def test_attempts_are_counted_separately():
    s = apply_answer(TermScore(), "english", True)
    s = apply_answer(s, "english", False)
    s = apply_answer(s, "subject", True)
    assert (s.english_attempts, s.subject_attempts) == (2, 1)


def test_weakest_english_term_decides_and_weak_subject_glows():
    scores = {
        "force": TermScore(subject=0.8, english=0.9, english_attempts=3),
        "momentum": TermScore(subject=WEAK_SUBJECT - 0.01, english=0.35),
    }
    sl = sentence_level(["force", "momentum"], scores)
    assert sl.level == 4 and sl.weakest_term == "momentum" and sl.explain_glow
    assert sentence_level(["force"], scores).level == 6
    assert not sentence_level(["force"], scores).explain_glow


def test_demo_story_subject_right_english_wrong():
    """Ravi gets the Hindi question right and the English one wrong:
    only the tested term's sentences step down."""
    scores = {"momentum": TermScore(subject=0.6, english=0.45), "force": TermScore(subject=0.6, english=0.45)}
    before = sentence_level(["momentum"], scores).level
    assert before == 4
    scores["momentum"] = apply_answer(scores["momentum"], "subject", True)
    scores["momentum"] = apply_answer(scores["momentum"], "english", False)
    after = sentence_level(["momentum"], scores, previous=before)
    assert after.level == 3  # target is 2, but it moves one step
    assert sentence_level(["force"], scores).level == before


def test_lucky_guess_cannot_reach_original():
    s = apply_answer(TermScore(english=0.75), "english", True)  # 0.9 after one answer
    assert target_level(s.english, s.english_attempts) == 5


def test_english_independence():
    assert english_independence([]) == 0.0
    assert english_independence([6, 6, 5, 3]) == 75.0

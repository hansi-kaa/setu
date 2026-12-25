from pathlib import Path

from app.content import _index
from app.glossary_lock import check_sentence, nearest_valid_level
from app.schemas import Chapter

SAMPLE = Path(__file__).parent / "data" / "chapter_hi.sample.json"


def _sample():
    return _index(Chapter.model_validate_json(SAMPLE.read_text(encoding="utf-8")))


def test_sample_chapter_passes_lock_at_every_level():
    ich = _sample()
    for s in ich.sentences.values():
        levels = {int(k): v for k, v in s.levels.items()}
        res = check_sentence(levels, s.terms, ich.glossary, "hi")
        assert res.ok, (s.id, res.errors)


def test_lock_catches_wrong_hindi_term_and_paraphrased_english():
    ich = _sample()
    bad = {1: "किसी वस्तु का गति-मात्रा उसके द्रव्यमान और वेग के गुणनफल के बराबर होता है।",
           5: "The net force on a body equals how fast its momentum changes."}
    res = check_sentence(bad, ["momentum", "rate_of_change"], ich.glossary, "hi")
    assert not res.ok
    assert any(e.startswith("L1") for e in res.errors)
    assert any(e.startswith("L5") and "rate of change" in e for e in res.errors)


def test_nearest_valid_level_prefers_easier():
    assert nearest_valid_level(4, {3, 5}) == 3
    assert nearest_valid_level(4, {5, 6}) == 5
    assert nearest_valid_level(4, set()) is None

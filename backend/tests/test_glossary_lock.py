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


def test_english_term_accepts_simple_plurals():
    from app.glossary_lock import _has_english
    assert _has_english("Two equal forces act on it.", "force")
    assert _has_english("The masses are equal.", "mass")
    assert _has_english("Both accelerations are small.", "acceleration")
    assert _has_english("Their velocities differ.", "velocity")
    assert _has_english("A net force acts.", "net force")
    # still a whole word: no match inside other words
    assert not _has_english("He was forceful.", "force")
    assert not _has_english("The massive truck stopped.", "mass")


def test_all_lesson_sentences_pass_the_lock():
    """Every Hindi, Marathi and Assamese lesson sentence passes at all 6 levels (was 54/58: 'forces')."""
    import json
    from pathlib import Path
    from app.schemas import GlossaryEntry
    root = Path(__file__).resolve().parents[2] / "content"
    failing = []
    for lang in ["hi", "mr", "as"]:
        d = json.loads((root / f"chapter_{lang}.json").read_text(encoding="utf-8"))
        g = {e["id"]: GlossaryEntry(**e) for e in d["glossary"]}
        for lesson in d["lessons"]:
            for p in lesson["paragraphs"]:
                for s in p["sentences"]:
                    levels = {int(k): v for k, v in s["levels"].items()}
                    if not check_sentence(levels, s["terms"], g, lang).ok:
                        failing.append(f"{lang}:{s['id']}")
    assert failing == []

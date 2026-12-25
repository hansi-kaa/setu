"""Exact prompts for levels and questions. Edit here, then run `python make_prompts_md.py`."""
import json

LANG_NAME = {"hi": "Hindi", "mr": "Marathi", "as": "Assamese"}

SYSTEM = """You are SETU's translator for Class 11 Physics students who studied in {lang} medium and are moving to the English textbook.
Rules:
1. Keep the physics exactly the same. Never add, drop or explain anything.
2. Use every required glossary term exactly as spelled in the input. You may add grammatical endings after a term, never change its spelling.
3. Keep numbers, units, symbols and equations exactly as written.
4. Reply with JSON only: {{"items": [{{"id": "...", "text": "..."}}]}} with one item per input item, same ids."""

LEVEL_TASK = {
    1: "Level 1: translate fully into natural textbook {lang}. No English words. Use the {lang} form of every term.",
    2: "Level 2: the {lang} translation, with the English term in brackets right after each {lang} term. Keep any case ending attached to the {lang} word, before the bracket.",
    3: "Level 3: code-mixed. {lang} grammar and verbs, but every technical term in English (Latin script), exactly as given.",
    4: "Level 4: keep the English sentence unchanged, and add a short {lang} gloss in brackets after each technical term or hard word.",
    5: "Level 5: simple English for a student who is new to English-medium study. Short words, one idea per clause. Keep every technical term unchanged.",
}

EXAMPLE_EN = "The net force acting on a body is equal to the rate of change of its momentum."

_TERMS = {
    "hi": [("net force", "नेट बल"), ("momentum", "संवेग")],
    "mr": [("net force", "निव्वळ बल"), ("momentum", "संवेग")],
    "as": [("net force", "লব্ধ বল"), ("momentum", "ভৰবেগ")],
}

EXAMPLE_OUT = {
    "hi": {
        1: "किसी पिंड पर कार्य करने वाला नेट बल उसके संवेग में परिवर्तन की दर के बराबर होता है।",
        2: "किसी पिंड पर कार्य करने वाला नेट बल (net force) उसके संवेग (momentum) में परिवर्तन की दर (rate of change) के बराबर होता है।",
        3: "किसी body पर act करने वाला net force उसके momentum के rate of change के बराबर होता है।",
        4: "The net force (नेट बल) acting on a body is equal to the rate of change (परिवर्तन की दर) of its momentum (संवेग).",
    },
    "mr": {
        1: "एखाद्या वस्तूवर कार्य करणारे निव्वळ बल तिच्या संवेगातील बदलाच्या दराइतके असते.",
        2: "एखाद्या वस्तूवर कार्य करणारे निव्वळ बल (net force) तिच्या संवेगातील (momentum) बदलाच्या दराइतके (rate of change) असते.",
        3: "एखाद्या body वर कार्य करणारा net force तिच्या momentum च्या rate of change इतका असतो.",
        4: "The net force (निव्वळ बल) acting on a body is equal to the rate of change (बदलाचा दर) of its momentum (संवेग).",
    },
    "as": {
        1: "কোনো বস্তুৰ ওপৰত ক্ৰিয়া কৰা লব্ধ বল তাৰ ভৰবেগৰ পৰিৱৰ্তনৰ হাৰৰ সমান।",
        2: "কোনো বস্তুৰ ওপৰত ক্ৰিয়া কৰা লব্ধ বল (net force) তাৰ ভৰবেগৰ (momentum) পৰিৱৰ্তনৰ হাৰৰ (rate of change) সমান।",
        3: "এটা body ৰ ওপৰত act কৰা net force তাৰ momentum ৰ rate of change ৰ সমান।",
        4: "The net force (লব্ধ বল) acting on a body is equal to the rate of change (পৰিৱৰ্তনৰ হাৰ) of its momentum (ভৰবেগ).",
    },
}
for _l in EXAMPLE_OUT:
    EXAMPLE_OUT[_l][5] = "The net force on a body equals the rate of change of its momentum."


def _j(obj):
    return json.dumps(obj, ensure_ascii=False)


def level_system(lang):
    return SYSTEM.format(lang=LANG_NAME[lang])


def level_prompt(level, lang, items):
    """items: [{"id", "english", "terms": [{"en", "native"}], "feedback"?}]"""
    example_in = [{"id": "ex", "english": EXAMPLE_EN, "terms": [{"en": e, "native": n} for e, n in _TERMS[lang]]}]
    example_out = {"items": [{"id": "ex", "text": EXAMPLE_OUT[lang][level]}]}
    note = "If an item has \"feedback\", your last attempt failed for that reason; fix it.\n" if any("feedback" in i for i in items) else ""
    return (f"{LEVEL_TASK[level].format(lang=LANG_NAME[lang])}\n\n"
            f"Example input:\n{_j(example_in)}\nExample output:\n{_j(example_out)}\n\n"
            f"{note}Now do these:\n{_j(items)}")


QUESTION_SYSTEM = """You write short check questions for Class 11 Physics students who studied in {lang} medium.
Make TWO questions on the SAME physics idea from the paragraph:
- "subject": in {lang}, tests whether the student understands the physics.
- "english": in simple English, tests whether the student can read that idea in English.
Each has 3 options (4 only if natural), exactly one correct, "answer_index" counted from 0, "terms" (glossary ids actually tested, chosen only from those given) and a one-line "explanation" in the question's language.
Use only facts stated in the paragraph. Reply with JSON only."""

QUESTION_EXAMPLE = {
    "hi": ("किसी पिंड पर लगने वाला नेट बल किसके बराबर होता है?", ["उसके संवेग में परिवर्तन की दर", "उसका संवेग", "उसके द्रव्यमान में परिवर्तन"], "नेट बल = संवेग में परिवर्तन की दर।"),
    "mr": ("वस्तूवरील निव्वळ बल कशाइतके असते?", ["तिच्या संवेगातील बदलाच्या दराइतके", "तिच्या संवेगाइतके", "तिच्या वस्तुमानातील बदलाइतके"], "निव्वळ बल = संवेगातील बदलाचा दर."),
    "as": ("বস্তু এটাৰ ওপৰত লব্ধ বল কিহৰ সমান?", ["তাৰ ভৰবেগৰ পৰিৱৰ্তনৰ হাৰ", "তাৰ ভৰবেগ", "তাৰ ভৰৰ পৰিৱৰ্তন"], "লব্ধ বল = ভৰবেগৰ পৰিৱৰ্তনৰ হাৰ।"),
}


def question_system(lang):
    return QUESTION_SYSTEM.format(lang=LANG_NAME[lang])


def question_prompt(lang, sentences, terms, feedback=""):
    q, opts, expl = QUESTION_EXAMPLE[lang]
    example_in = {"paragraph": [EXAMPLE_EN], "terms": [{"id": "net_force", "en": "net force", "native": _TERMS[lang][0][1]},
                                                      {"id": "momentum", "en": "momentum", "native": _TERMS[lang][1][1]}]}
    example_out = {
        "subject": {"text": q, "options": opts, "answer_index": 0, "terms": ["net_force", "momentum"], "explanation": expl},
        "english": {"text": "The net force on a body is equal to the ___ of its momentum.",
                    "options": ["rate of change", "total amount", "direction"], "answer_index": 0,
                    "terms": ["net_force", "momentum"], "explanation": "Net force equals the rate of change of momentum."},
    }
    fix = f"Your last attempt was rejected: {feedback}. Fix it.\n" if feedback else ""
    return (f"Example input:\n{_j(example_in)}\nExample output:\n{_j(example_out)}\n\n"
            f"{fix}Now do this:\n{_j({'paragraph': sentences, 'terms': terms})}")

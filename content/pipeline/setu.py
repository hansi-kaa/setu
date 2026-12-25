"""Shared code for the SETU content notebooks. Every step saves JSON into WORK, so a
disconnected Colab session resumes where it stopped."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "backend"))
from app.glossary_lock import REQUIRED  # noqa: E402
from app.schemas import Chapter  # noqa: E402

import prompts  # noqa: E402

CHAPTER_ID = "phy11_laws_of_motion"
LANGS = ["hi", "mr", "as"]
ASSAMESE_LESSONS = ["l1"]
MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash"]  # same list as backend/app/config.py
SECONDS_BETWEEN_CALLS = 7  # about 8 requests/minute; check your own limits in AI Studio
THRESHOLD = 0.80
SCRIPT = {"hi": r"[\u0900-\u097F]", "mr": r"[\u0900-\u097F]", "as": r"[\u0980-\u09FF]"}


# ---------- storage ----------
def workdir() -> Path:
    if os.environ.get("SETU_WORK"):
        p = Path(os.environ["SETU_WORK"])
    elif "google.colab" in sys.modules:
        from google.colab import drive
        drive.mount("/content/drive")
        p = Path("/content/drive/MyDrive/setu_work")
    else:
        p = REPO / "setu_work"
    p.mkdir(parents=True, exist_ok=True)
    return p


def load(name, default=None):
    p = workdir() / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(name, data):
    p = workdir() / name
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)  # atomic: a disconnect cannot leave half a file


def langs_present():
    st = load("structure.json")
    return [l for l in LANGS if any(g.get(l) for g in st["glossary"])]


# ---------- step 1: load sheet ----------
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _gspread():
    import gspread
    from google.auth import default
    from google.colab import auth
    auth.authenticate_user()
    creds, _ = default()
    return gspread.authorize(creds)


def read_sheet(url, tab):
    rows = _gspread().open_by_url(url).worksheet(tab).get_all_values()
    return [dict(zip(rows[0], r)) for r in rows[1:] if any(c.strip() for c in r)]


# ---------- step 2: split and tag ----------
_ABBR = ["e.g.", "i.e.", "Fig.", "Eq.", "etc.", "vs.", "Dr.", "No."]


def split_sentences(text: str) -> list[str]:
    t = " ".join(text.split())
    for a in _ABBR:
        t = t.replace(a, a.replace(".", "\x00"))
    parts = re.split(r"(?<=[.?!।])\s+(?=[A-Z0-9\"'(\u0900-\u09FF])", t)
    return [p.replace("\x00", ".").strip() for p in parts if p.strip()]


def en_pattern(term: str) -> str:
    """The term or its simple plural (-s, -es, y -> ies), as a whole word."""
    t = re.escape(term)
    alt = [t + r"(?:es|s)?"]
    if re.search(r"[^aeiou]y$", term, re.I):
        alt.append(re.escape(term[:-1]) + "ies")
    return r"(?<![A-Za-z])(?:" + "|".join(alt) + r")(?![A-Za-z])"


def tag_terms(english: str, glossary: list[dict]) -> list[str]:
    """Longest term first, so 'net force' is not also tagged as 'force'."""
    text, found = english, []
    for g in sorted(glossary, key=lambda g: -len(g["en"])):
        text, n = re.subn(en_pattern(g["en"]), " \x00 ", text, flags=re.I)
        if n:
            found.append((english.lower().find(g["en"][:-1].lower()), g["id"]))
    return [i for _, i in sorted(found)]


def build_structure(text_rows: list[dict], glossary_rows: list[dict]) -> dict:
    """text_rows: one row per paragraph OR per sentence, in book order."""
    glossary = [{k: (g.get(k) or "").strip() for k in ["id", "en", *LANGS]} for g in glossary_rows]
    ids = [g["id"] for g in glossary]
    assert len(ids) == len(set(ids)) and all(ids), "glossary ids must be unique and non-empty"
    lessons, warnings = {}, []
    for r in text_rows:
        lid = r["lesson_id"].strip()
        lesson = lessons.setdefault(lid, {"id": lid, "title": {}, "paragraphs": {}})
        for lang in ["en", *LANGS]:
            if (r.get(f"lesson_title_{lang}") or "").strip():
                lesson["title"][lang] = r[f"lesson_title_{lang}"].strip()
        pid = f"{lid}p{int(r['paragraph'])}"
        para = lesson["paragraphs"].setdefault(pid, {"id": pid, "sentences": []})
        sents = split_sentences(r["en"])
        official = {}
        for lang in LANGS:
            cell = (r.get(f"{lang}_official") or "").strip()
            if not cell:
                continue
            parts = split_sentences(cell)
            if len(parts) == len(sents):
                official[lang] = parts
            elif len(sents) == 1:
                official[lang] = [cell]
            else:
                warnings.append(f"{pid} {lang}: {len(parts)} official sentences for {len(sents)} English; put one sentence per row")
        for i, en in enumerate(sents):
            sid = f"{pid}s{len(para['sentences']) + 1}"
            para["sentences"].append({"id": sid, "en": en, "terms": tag_terms(en, glossary),
                                      "official": {l: v[i] for l, v in official.items()}})
    out = [{**l, "paragraphs": list(l["paragraphs"].values())} for l in lessons.values()]
    return {"glossary": glossary, "lessons": out, "warnings": warnings}


def sentences_for(struct, lang):
    for lesson in struct["lessons"]:
        if lang == "as" and lesson["id"] not in ASSAMESE_LESSONS:
            continue
        for p in lesson["paragraphs"]:
            yield from p["sentences"]


# ---------- Gemini with cache ----------
class QuotaExhausted(RuntimeError):
    pass


_last_call = 0.0


def gemini_json(system: str, prompt: str, tag: str = "") -> dict:
    """One cached JSON call. The same prompt is never paid for twice."""
    global _last_call
    cache = load("cache_gemini.json", {})
    key = hashlib.sha256(json.dumps([MODELS[0], system, prompt, tag], ensure_ascii=False).encode()).hexdigest()
    if key in cache:
        return cache[key]
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    config = types.GenerateContentConfig(system_instruction=system, temperature=0.2, seed=42,
                                         response_mime_type="application/json")
    last = ""
    for attempt in range(5):
        for model in MODELS:
            time.sleep(max(0, SECONDS_BETWEEN_CALLS - (time.time() - _last_call)))
            _last_call = time.time()
            try:
                out = json.loads(client.models.generate_content(model=model, contents=prompt, config=config).text)
                cache[key] = out
                save("cache_gemini.json", cache)
                return out
            except Exception as e:  # rate limit, network, bad JSON
                last = f"{model}: {e}"
                print("  retrying:", last[:160])
        time.sleep(min(60, 10 * 2 ** attempt))
    raise QuotaExhausted(f"Gemini kept failing. Progress is saved; rerun later. Last error: {last[:300]}")


# ---------- step 3: levels ----------
def terms_of(struct, ids, lang):
    g = {x["id"]: x for x in struct["glossary"]}
    return [{"id": i, "en": g[i]["en"], "native": g[i][lang]} for i in ids]


def generate_levels(struct, lang, only=None, feedback=None, attempt=0, llm=gemini_json, batch=8):
    """Fill levels_<lang>.json. Existing entries are never overwritten unless listed in `only`."""
    store = load(f"levels_{lang}.json", {})
    sents = list(sentences_for(struct, lang))
    missing_terms = [i for s in sents for i in s["terms"] if not terms_of(struct, [i], lang)[0]["native"]]
    assert not missing_terms, f"glossary has no '{lang}' term for: {sorted(set(missing_terms))}"
    for s in sents:
        entry = store.setdefault(s["id"], {})
        entry["6"] = s["en"]
        if lang in s["official"] and "1" not in entry:
            entry["1"] = s["official"][lang]
    for level in range(1, 6):
        todo = [s for s in sents if (only is None and str(level) not in store[s["id"]])
                or (only is not None and (s["id"], level) in only)]
        for i in range(0, len(todo), batch):
            chunk = todo[i:i + batch]
            items = []
            for s in chunk:
                item = {"id": s["id"], "english": s["en"],
                        "terms": [{"en": t["en"], "native": t["native"]} for t in terms_of(struct, s["terms"], lang)]}
                if feedback and (s["id"], level) in feedback:
                    item["feedback"] = feedback[(s["id"], level)]
                items.append(item)
            out = llm(prompts.level_system(lang), prompts.level_prompt(level, lang, items), f"attempt{attempt}")
            got = {x["id"]: x["text"].strip() for x in out.get("items", []) if x.get("text", "").strip()}
            for s in chunk:
                if s["id"] in got:
                    store[s["id"]][str(level)] = got[s["id"]]
            save(f"levels_{lang}.json", store)
            print(f"{lang} L{level}: {min(i + batch, len(todo))}/{len(todo)}")
    return store


# ---------- step 4: checks ----------
def lock_errors(level: int, text: str, terms: list[dict], lang: str) -> list[str]:
    """Same rules as the backend's glossary lock, but a simple English plural also passes."""
    need_native, need_en = REQUIRED[level]
    errors = []
    for t in terms:
        if need_native and (not t["native"] or t["native"] not in text):
            errors.append(f"missing official {lang} term '{t['native']}'")
        if need_en and not re.search(en_pattern(t["en"]), text, re.I):
            errors.append(f"missing English term '{t['en']}'")
    if level <= 3 and not re.search(SCRIPT[lang], text):
        errors.append(f"not written in {prompts.LANG_NAME[lang]} script")
    return errors


def strip_brackets(text: str, native: bool) -> str:
    """Remove (English) brackets from L2, or (native) glosses from L4."""
    cls = r"[\u0900-\u09FF]" if native else r"[A-Za-z]"
    return " ".join(re.sub(r"\s*\((?=[^()]*" + cls + r")[^()]*\)", "", text).split())


def run_checks(struct, lang, translate, similarity, threshold=THRESHOLD):
    """translate(list, lang) -> English list; similarity(list_a, list_b) -> floats.
    A (sentence, level) that already passed with the same text is not rechecked."""
    store = load(f"levels_{lang}.json", {})
    checks = load(f"checks_{lang}.json", {})
    todo = []
    for s in sentences_for(struct, lang):
        for level in range(1, 6):
            text = store.get(s["id"], {}).get(str(level), "")
            old = checks.get(f"{s['id']}|{level}")
            if not old or old["text"] != text or not old["passed"]:
                todo.append((s, level, text))
    indic = [(i, strip_brackets(t, native=False) if lv == 2 else t) for i, (s, lv, t) in enumerate(todo) if lv <= 3 and t]
    back = dict(zip([i for i, _ in indic], translate([t for _, t in indic], lang) if indic else []))
    for i, (s, lv, t) in enumerate(todo):
        if lv == 4:
            back[i] = strip_brackets(t, native=True)
        elif lv == 5:
            back[i] = t
    idx = [i for i in range(len(todo)) if back.get(i)]
    sims = dict(zip(idx, similarity([back[i] for i in idx], [todo[i][0]["en"] for i in idx]) if idx else []))
    for i, (s, level, text) in enumerate(todo):
        errors = lock_errors(level, text, terms_of(struct, s["terms"], lang), lang) if text else ["empty"]
        sim = round(float(sims.get(i, 0)), 3)
        if text and sim < threshold:
            errors.append(f"meaning drifted (similarity {sim} < {threshold}); back-translation: {back.get(i, '')}")
        key = f"{s['id']}|{level}"
        first = checks.get(key, {}).get("first_passed", not errors)
        checks[key] = {"text": text, "back": back.get(i, ""), "similarity": sim, "errors": errors,
                       "passed": not errors, "first_passed": first}
    save(f"checks_{lang}.json", checks)
    return checks


def regenerate_failures(struct, lang, translate, similarity, max_retries=2, llm=gemini_json):
    checks = load(f"checks_{lang}.json", {})
    for attempt in range(1, max_retries + 1):
        bad = {}
        for key, c in checks.items():
            sid, lv = key.split("|")
            official = lv == "1" and any(s["id"] == sid and lang in s["official"] for s in sentences_for(struct, lang))
            if not c["passed"] and not official:  # official textbook text is for humans to review
                bad[(sid, int(lv))] = "; ".join(c["errors"])[:300]
        if not bad:
            break
        print(f"retry {attempt}: {len(bad)} failing")
        generate_levels(struct, lang, only=set(bad), feedback=bad, attempt=attempt, llm=llm)
        checks = run_checks(struct, lang, translate, similarity)
    return checks


# ---------- step 5: questions ----------
def question_problems(q, kind, lang, allowed):
    if not isinstance(q, dict):
        return f"{kind} missing"
    opts = q.get("options", [])
    if not q.get("text") or not 3 <= len(opts) <= 4 or len(set(opts)) != len(opts):
        return f"{kind}: needs text and 3-4 different options"
    if not isinstance(q.get("answer_index"), int) or not 0 <= q["answer_index"] < len(opts):
        return f"{kind}: bad answer_index"
    if allowed and (not q.get("terms") or set(q["terms"]) - set(allowed)):
        return f"{kind}: terms must be chosen from {allowed}"
    if kind == "subject" and not re.search(SCRIPT[lang], q["text"]):
        return f"subject question must be in {prompts.LANG_NAME[lang]}"
    return ""


def generate_questions(struct, lang, llm=gemini_json):
    store = load(f"questions_{lang}.json", {})
    for lesson in struct["lessons"]:
        if lang == "as" and lesson["id"] not in ASSAMESE_LESSONS:
            continue
        for p in lesson["paragraphs"]:
            if p["id"] in store:
                continue
            allowed = list(dict.fromkeys(t for s in p["sentences"] for t in s["terms"]))
            feedback = ""
            for attempt in range(3):
                out = llm(prompts.question_system(lang),
                          prompts.question_prompt(lang, [s["en"] for s in p["sentences"]], terms_of(struct, allowed, lang), feedback),
                          f"attempt{attempt}")
                feedback = "; ".join(filter(None, (question_problems(out.get(k), k, lang, allowed) for k in ["subject", "english"])))
                if not feedback:
                    break
            if feedback:
                print(p["id"], "FAILED:", feedback)
                continue
            qs = []
            for n, kind in enumerate(["subject", "english"], 1):
                q = out[kind]
                order = list(range(len(q["options"])))
                random.Random(f"{lang}{p['id']}{kind}").shuffle(order)  # same shuffle on every run
                qs.append({"id": f"{p['id']}q{n}", "type": kind, "lang": lang if kind == "subject" else "en",
                           "text": q["text"], "options": [q["options"][i] for i in order],
                           "answer_index": order.index(q["answer_index"]), "terms": q.get("terms", []),
                           "explanation": q.get("explanation", "")})
            store[p["id"]] = qs
            save(f"questions_{lang}.json", store)
            print(lang, p["id"], "ok")
    return store


# ---------- step 6: review ----------
COLUMNS = ["key", "lang", "level", "english", "text", "terms", "similarity", "problems", "status", "fixed_text", "reviewer", "notes"]


def review_rows(struct, lang, old=()):
    """One row per sentence-level, then one per question. Earlier human marks survive re-export."""
    marks = {r["key"]: r for r in old}
    levels, checks = load(f"levels_{lang}.json", {}), load(f"checks_{lang}.json", {})
    rows = []
    for s in sentences_for(struct, lang):
        for level in range(1, 6):
            c = checks.get(f"{s['id']}|{level}", {})
            rows.append({"key": f"{s['id']}|{level}", "lang": lang, "level": level, "english": s["en"],
                         "text": levels.get(s["id"], {}).get(str(level), ""), "terms": ", ".join(s["terms"]),
                         "similarity": c.get("similarity", ""), "problems": "; ".join(c.get("errors", []))})
    for pid, qs in load(f"questions_{lang}.json", {}).items():
        for q in qs:
            shown = q["text"] + " | " + " / ".join(("*" if i == q["answer_index"] else "") + o for i, o in enumerate(q["options"]))
            rows.append({"key": q["id"], "lang": lang, "level": q["type"], "english": "", "text": shown,
                         "terms": ", ".join(q["terms"]), "similarity": "", "problems": ""})
    for r in rows:
        m = marks.get(r["key"], {})
        same = m.get("text") == r["text"]
        for col in ["status", "fixed_text", "reviewer", "notes"]:
            r[col] = m.get(col, "") if same else ""
    return rows


def export_review(struct, sheet_url=None):
    for lang in langs_present():
        path = workdir() / f"review_{lang}.csv"
        if sheet_url:
            import gspread
            book = _gspread().open_by_url(sheet_url)
            try:
                ws = book.worksheet(f"review_{lang}")
                v = ws.get_all_values()
                old = [dict(zip(v[0], r)) for r in v[1:]] if v else []
            except gspread.WorksheetNotFound:
                ws, old = book.add_worksheet(f"review_{lang}", 2000, len(COLUMNS)), []
        else:
            old = read_csv(path) if path.exists() else []
        rows = review_rows(struct, lang, old)
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(rows)
        if sheet_url:
            ws.clear()
            ws.update([COLUMNS] + [[r[c] for c in COLUMNS] for r in rows], value_input_option="RAW")
        print(f"{lang}: {len(rows)} rows for review")


def import_review(struct, lang, rows):
    """status = OK or FIX. A FIX on a level needs fixed_text; a FIX on a question needs
    JSON in fixed_text with any of: text, options, answer_index, explanation."""
    levels, questions = load(f"levels_{lang}.json", {}), load(f"questions_{lang}.json", {})
    review = load(f"review_state_{lang}.json", {})
    by_id = {s["id"]: s for s in sentences_for(struct, lang)}
    problems = []
    for r in rows:
        status, key = r.get("status", "").strip().upper(), r["key"]
        if status not in ("OK", "FIX"):
            continue
        fixed = r.get("fixed_text", "").strip()
        if status == "FIX" and not fixed:
            problems.append(f"{key}: FIX without fixed_text")
            continue
        if "|" in key:
            sid, lv = key.split("|")
            if status == "FIX":
                errs = lock_errors(int(lv), fixed, terms_of(struct, by_id[sid]["terms"], lang), lang)
                if errs:
                    problems.append(f"{key}: your fix fails the lock: {errs}")
                    continue
                levels[sid][lv] = fixed
            review[key] = {"status": status, "text": levels[sid][lv]}
        else:
            q = next(q for qs in questions.values() for q in qs if q["id"] == key)
            if status == "FIX":
                try:
                    q.update({k: v for k, v in json.loads(fixed).items() if k in ("text", "options", "answer_index", "explanation")})
                except ValueError:
                    problems.append(f"{key}: fixed_text must be JSON")
                    continue
            review[key] = {"status": status, "text": q["text"]}
    save(f"levels_{lang}.json", levels)
    save(f"questions_{lang}.json", questions)
    save(f"review_state_{lang}.json", review)
    return problems


# ---------- steps 8: export ----------
def build_chapter(struct, lang):
    levels, questions = load(f"levels_{lang}.json", {}), load(f"questions_{lang}.json", {})
    audio = load(f"audio_{lang}.json", {})
    g = {x["id"]: x for x in struct["glossary"]}
    lessons = []
    for lesson in struct["lessons"]:
        if lang == "as" and lesson["id"] not in ASSAMESE_LESSONS:
            continue
        paras = []
        for p in lesson["paragraphs"]:
            sents = []
            for s in p["sentences"]:
                lv = levels.get(s["id"], {})
                sents.append({"id": s["id"], "terms": s["terms"], "levels": {str(i): lv.get(str(i), "") for i in range(1, 7)},
                              "glosses": {t: g[t][lang] for t in s["terms"]},
                              "audio": {k: a["url"] for k, a in audio.get(s["id"], {}).items() if a["text"] == lv.get(k) and a.get("url")}})
            paras.append({"id": p["id"], "sentences": sents, "questions": questions.get(p["id"], [])})
        lessons.append({"id": lesson["id"], "title": lesson["title"], "paragraphs": paras})
    return {"chapter_id": CHAPTER_ID, "language": lang, "glossary": struct["glossary"], "lessons": lessons}


def validate_chapter(data) -> list[str]:
    ch = Chapter.model_validate(data)  # the schema the backend uses
    lang, g = ch.language, {x.id: x for x in ch.glossary}
    errors, seen = [], set()
    for lesson in ch.lessons:
        for p in lesson.paragraphs:
            for s in p.sentences:
                assert s.id not in seen, f"duplicate id {s.id}"
                seen.add(s.id)
                terms = [{"en": g[t].en, "native": g[t].native(lang)} for t in s.terms]
                for level in range(1, 7):
                    text = s.levels.get(str(level), "")
                    errs = lock_errors(level, text, terms, lang) if text else ["empty"]
                    errors += [f"{s.id} L{level}: {e}" for e in errs]
            if sorted(q.type for q in p.questions) != ["english", "subject"]:
                errors.append(f"{p.id}: needs one subject and one english question")
            for q in p.questions:
                problem = question_problems(q.model_dump(), q.type, lang, [])
                if problem or set(q.terms) - set(g):
                    errors.append(f"{q.id}: {problem or 'unknown term'}")
    return errors


def quality_numbers(struct):
    out = {}
    for lang in langs_present():
        checks, review = load(f"checks_{lang}.json", {}), load(f"review_state_{lang}.json", {})
        if not checks:
            continue
        n = len(checks)
        levelled = [r for k, r in review.items() if "|" in k]
        out[lang] = {
            "sentence_levels": n,
            "passed_first_time_pct": round(100 * sum(c["first_passed"] for c in checks.values()) / n, 1),
            "passing_now_pct": round(100 * sum(c["passed"] for c in checks.values()) / n, 1),
            "human_reviewed": len(levelled),
            "fixed_after_review_pct": round(100 * sum(r["status"] == "FIX" for r in levelled) / len(levelled), 1) if levelled else None,
            "average_similarity": round(sum(c["similarity"] for c in checks.values()) / n, 3),
        }
    return out

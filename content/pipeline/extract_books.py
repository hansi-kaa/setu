"""Turn downloaded textbook PDFs into the `text` sheet.

English: the PDF's own text layer. Hindi/Marathi/Assamese: OCR, because NCERT's Hindi PDFs use
a legacy font that copies out as gibberish. Output needs a human check before step 2.
"""
import csv
import re
import subprocess
import tempfile
from pathlib import Path

import setu

OCR_LANG = {"hi": "hin", "mr": "mar", "as": "asm"}


def pdf_text(pdf, first=None, last=None) -> str:
    cmd = ["pdftotext"]
    cmd += ["-f", str(first)] if first else []
    cmd += ["-l", str(last)] if last else []
    return subprocess.run([*cmd, str(pdf), "-"], capture_output=True, text=True, check=True).stdout


def ocr_text(pdf, lang, first=None, last=None) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["pdftoppm", "-r", "300", "-png"]
        cmd += ["-f", str(first)] if first else []
        cmd += ["-l", str(last)] if last else []
        subprocess.run([*cmd, str(pdf), f"{tmp}/p"], check=True)
        return "\n\n".join(
            subprocess.run(["tesseract", str(img), "-", "-l", OCR_LANG[lang]], capture_output=True, text=True, check=True).stdout
            for img in sorted(Path(tmp).glob("p*.png")))


def paragraphs(raw: str, script: str) -> list[str]:
    """Blank-line blocks that are mostly prose in the wanted script."""
    out = []
    for block in re.split(r"\n\s*\n", raw.replace("\f", "\n\n")):
        text = " ".join(re.sub(r"-\n(?=[a-z])", "", block).split())
        letters = sum(c.isalpha() or "\u0900" <= c <= "\u09ff" for c in text)
        wanted = len(re.findall(script, text))
        if len(text) > 60 and letters and wanted / letters > 0.6 and re.search(r"[.?!।]", text):
            out.append(text)
    return out


def sentences(paras: list[str]) -> list[tuple[int, str]]:
    return [(i, s) for i, p in enumerate(paras, 1) for s in setu.split_sentences(p)]


def align(english: list[str], native: list[str], similarity, minimum=0.6) -> list[str]:
    """For each English sentence, the matching native sentence or "". Order is preserved and each
    native sentence is used once (dynamic programming over the similarity table)."""
    n, m = len(english), len(native)
    if not m:
        return [""] * n
    flat = similarity([e for e in english for _ in native], native * n)
    gain = [[flat[i * m + j] - minimum for j in range(m)] for i in range(n)]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best[i][j] = max(best[i - 1][j], best[i][j - 1], best[i - 1][j - 1] + gain[i - 1][j - 1])
    out, i, j = [""] * n, n, m
    while i and j:
        if gain[i - 1][j - 1] > 0 and best[i][j] == best[i - 1][j - 1] + gain[i - 1][j - 1]:
            out[i - 1] = native[j - 1]
            i, j = i - 1, j - 1
        elif best[i][j] == best[i - 1][j]:
            i -= 1
        else:
            j -= 1
    return out


def term_report(native_text: str, glossary: list[dict], lang: str) -> dict[str, int]:
    """How often each official term appears in the book's text. 0 = check it by hand."""
    flat = " ".join(native_text.split())
    return {g[lang]: flat.count(g[lang]) for g in glossary if g.get(lang)}


def write_sheet(path, english: list[tuple[int, str]], official: dict[str, list[str]], lesson="l1", title="Laws of Motion"):
    """One row per sentence. Edit lesson_id, titles and paragraph numbers in the sheet afterwards."""
    cols = ["lesson_id", "lesson_title_en", "lesson_title_hi", "lesson_title_mr", "lesson_title_as",
            "paragraph", "en", "hi_official", "mr_official", "as_official"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        for i, (para, en) in enumerate(english):
            w.writerow({"lesson_id": lesson, "lesson_title_en": title, "paragraph": para, "en": en,
                        **{f"{l}_official": v[i] for l, v in official.items()}})

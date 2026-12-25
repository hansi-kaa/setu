# Content (Member 3)

The Colab pipeline exports `chapter_hi.json`, `chapter_mr.json` and `chapter_as.json` here. The backend serves these first; until they exist it serves the app's fixture.

`chapter.schema.json` is generated from `backend/app/schemas.py` (`cd backend && python -m app.export_schemas`). Validate every export against it.

Glossary lock (`backend/app/glossary_lock.py`): levels 1–2 must contain the official mother-tongue term, levels 2–6 the English term.

## Status of the current files (25 Dec 2026): DRAFT
- `chapter_hi.json`, `chapter_mr.json` (5 lessons) and `chapter_as.json` (1 lesson) use the **12 mock sentences**, not the NCERT text.
- Marathi and Assamese were drafted by an AI model. **No native speaker has reviewed any file.**
- They pass the schema and glossary lock. They have **not** been back-translated or scored with LaBSE, and have no audio.
- Hindi differs from the mock: term tags fixed on `l1p1s2`, `l2p1s1`, `l4p1s1`, `l4p1s2` and three questions; `l1p2s2` L5 reworded.
  As a result no sentence is tagged `net_force` or `velocity` except where the word really appears (`net_force` now appears in none).
- Glossary terms checked against textbooks (25 Dec):
  - Hindi (NCERT Class 11, `khph104`): all 8 found. `l2p1s1` now says नेट बाह्य बल as the book does.
  - Marathi (Balbharati Class 9, गतीचे नियम): `net_force` changed to परिणामी बल. घर्षण does not appear in that chapter, so `friction` is unconfirmed.
  - Assamese (Class 9 science, chapter 9): `net_force` changed to মুঠ বল.
  - These are Class 9 books for Marathi and Assamese. Do not describe them as NCERT Class 11 terms.
- Do not commit textbook PDFs or extracted textbook text to this public repo.
- Known gap in the lock: Hindi `वेग` also matches inside `संवेग`.

Pipeline: [pipeline/README.md](pipeline/README.md). Study analysis: `analysis/study_analysis.ipynb`.

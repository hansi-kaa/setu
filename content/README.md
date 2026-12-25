# Content (Member 3)

The Colab pipeline exports `chapter_hi.json`, `chapter_mr.json` and `chapter_as.json` here. The backend serves these first; until they exist it serves the app's fixture.

`chapter.schema.json` is generated from `backend/app/schemas.py` (`cd backend && python -m app.export_schemas`). Validate every export against it.

Glossary lock (`backend/app/glossary_lock.py`): levels 1–2 must contain the official mother-tongue term, levels 2–6 the English term.

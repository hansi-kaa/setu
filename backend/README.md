# SETU backend (FastAPI)

Owner: Member 2. Serves exactly the shapes in the app's `src/api/types.ts`, so switching the app to `VITE_API_MODE=real` needs no frontend changes.

## Run locally

```bash
cd backend
python -m venv .venv
. .venv/bin/activate                 # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # add your GEMINI_API_KEY (Supabase optional)
pytest -q                            # 50 tests, no keys needed
uvicorn app.main:app --reload --env-file .env
```

Open http://localhost:8000/docs for every endpoint, and http://localhost:8000/health/ai to check the Gemini key.

Without keys everything still works: Gemini features return safe fallback answers marked `"mock": true`, and data is kept in memory.

## Deploy (Render, free)

1. **Supabase**: create a free project, then open SQL Editor, paste `backend/supabase/schema.sql` and click Run.
2. **Render**: go to New, then Blueprint, and pick the team repo. It reads `render.yaml` from the repo root. Fill in `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `ALLOWED_ORIGINS` (the Vercel URL) and `TEACHER_KEY`.
3. Check `https://<your-service>.onrender.com/health` and `/health/ai`.
4. **Vercel**: set `VITE_API_MODE=real` and `VITE_API_URL=https://<your-service>.onrender.com`, then redeploy.
5. **Keep it awake for judging**: add the repo secret `BACKEND_URL` with the Render URL. The `Keep backend awake` workflow pings it every 10 minutes. Before any live demo, open `/health` yourself 2 minutes early.

## How it is built

| File | What |
|---|---|
| `app/main.py` | All endpoints, rate limit, streak, background database writes |
| `app/config.py` | Every tuning number. Learner numbers mirror `src/lib/learner.ts`; change both together |
| `app/learner_model.py` | Two scores per term, level picker, English independence % |
| `app/ai.py` | Explain, writing dial and scan: Gemini, cache and fallback |
| `app/prompts.py` | Every prompt, in one readable file |
| `app/llm.py` | Gemini wrapper: JSON schema output, timeout, one retry, model fallback; never raises |
| `app/glossary_lock.py` | Official-term check for generated levels, plus nearest-valid-level fallback |
| `app/persistence.py` | Supabase write-through: load on start, write after each request in the background |
| `app/content.py` | Loads `content/chapter_<lang>.json`, falling back to the app's fixture |
| `supabase/schema.sql` | Tables, row-level security, private `scans` bucket |

Design choices you can defend to judges:
- **Memory first, database behind.** Requests never wait on, or fail because of, the database. One server holds the hot state, and Supabase is the durable copy.
- **Every AI call has a floor.** Gemini answers are validated against a JSON schema. If one is late, malformed or fails, the student still gets a rule-based answer.
- **Cache by input hash.** The same sentence, answer or photo never calls Gemini twice. The demo's repeat runs are instant and free.
- **Help fades without extra cost.** The writing dial asks Gemini once. Rewrite, hints and score-only are three views of the same result.
- **Glossary lock on live scans.** Each generated level must contain the official terms. A failing sentence is regenerated once; if it still fails, that level shows the nearest level that passed.

## Endpoints

Everything in `src/api/real.ts`, plus:
- `GET /health` (uptime) and `GET /health/ai` (one tiny Gemini call; run before demos)
- `GET /export/answers`: CSV of answers and term scores for the study, with student codes only. It needs `TEACHER_KEY` when that is set.
- `GET /students/by-code/{code}`: log back in on a new phone

`POST /answers` is idempotent by `client_id`. Answering a paragraph's questions counts its sentences as read at their current level, which feeds English independence % (share read at level 5–6). The streak counts consecutive days (IST) with at least one answer.

## Privacy

Only textbook text and the student's answer text go to Gemini. Names, codes and ids never do (there is a test for this). The database has row-level security on with no public policies, so only the server's secret key can read it.

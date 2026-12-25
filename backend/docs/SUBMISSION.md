# SETU backend and AI: Round 2 submission notes

Slide-ready material for the five topics the Round 2 rules require from the technical side, plus where the live backend stands. Numbers in [brackets] are not measured yet. Editable copy: https://claude.ai/artifact/Cep6SAFemvkuuz8y5tsLRC

## 1. Architecture

```
Phone (React PWA, offline-first)
  │  chapter JSON, audio, answer queue in IndexedDB
  ▼
FastAPI on Render (live) ──► Gemini 3.5 Flash-Lite, backup 3.6 Flash (explain, writing dial, page scan)
  │   memory-first learner model, cache, rate limit, fallbacks
  ▼
Supabase Postgres + private storage, EU West (students, two scores per term, answers, scans, AI cache)

Built once, offline, on Colab: NCERT text → Gemini levels → glossary lock → IndicTrans2 back-translation + LaBSE similarity → native-speaker review → Indic Parler-TTS audio → chapter_<lang>.json
```

- The phone reads pre-built, reviewed content. Only scoring sync, Explain, the writing dial and scan need the server.
- The server keeps the hot state in memory and writes it to Supabase in the background. A slow or down database never blocks a student.
- Every Gemini feature has a deterministic fallback, so the demo never shows an error.

## 2. GenAI models and how they are used

| Model | Where | What it does | Guardrail |
|---|---|---|---|
| Gemini Flash (google-genai SDK, JSON schema output) | Colab pipeline | Writes levels 1–5 of every sentence, and the questions | Glossary lock, back-translation check, native-speaker review |
| Gemini 3.5 Flash-Lite, backup 3.6 Flash | Live: `/explain` | Explains a sentence in the mother tongue, at the student's level, with an Indian everyday example | Official terms passed in; cached per sentence and level |
| Gemini 3.5 Flash-Lite, backup 3.6 Flash | Live: `/write` | Improves an exam answer by one step, with a reason per change in the mother tongue, hints, and a 0–10 score | Help fades: rewrite → hints → score only, from one call |
| Gemini 3.5 Flash-Lite, backup 3.6 Flash (vision) | Live: `/scan` | Reads a textbook photo, splits sentences, writes levels 1–5 | Glossary lock; one regeneration; nearest valid level; warning label |
| IndicTrans2 (distilled) | Colab | Back-translates each level to English | Flags meaning drift |
| LaBSE | Colab | Similarity between back-translation and original | Below threshold → regenerate |
| Indic Parler-TTS | Colab | Audio for every sentence, including Assamese | Pre-generated, works offline |

Flash-Lite goes first because it answered the health check in 3.1 s, against 10.7 to 18.2 s with 3.6 Flash first. The server tries the models in order (`GEMINI_MODELS` on Render), so a quota or outage on one falls through to the other.

The learner model is deliberately not AI: two scores per term with fixed, explainable rules (+0.15 / −0.20, three answers before "strong", one level step at a time). A judge or teacher can check every level change by hand.

## 3. Data sources

- **Course material:** NCERT Class 11 Physics, Laws of Motion: the English edition, plus the official Hindi and Marathi editions for the level-1 text and glossary terms.
- **Glossary:** official textbook terms in English, Hindi, Marathi and Assamese, kept in a shared sheet and locked in every generated level.
- **Student data:** a first name, language and class; answers with correctness and time; scores per term; writing attempts; scanned page photos. No phone numbers, emails or passwords (students log in with a code).
- **Study data:** exported as CSV with student codes only (`GET /export/answers`). Raw data goes in the repo with names removed.

## 4. Security, privacy and responsible AI

- **Minimum data to the LLM.** Gemini receives only textbook text and the student's answer text, never names, codes or ids. A test enforces this.
- **Locked database.** Row-level security is on for every table, with no public policies. Only the server's secret key can read or write. Scan photos go to a private bucket.
- **Secrets.** Keys live only in Render and `.env` (git-ignored), never in code.
- **Abuse and cost limits.** Each student gets 12 AI calls a minute, answers are capped at 2,000 characters and photos at 8 MB, and the CORS list is limited to the app's own sites.
- **Teacher data.** The study export can be locked with a teacher key.
- **Accuracy.**
  - Reviewed content: glossary lock, back-translation similarity, and native-speaker review for all chapter content.
  - Live scans: these run only the glossary lock and carry a "may contain errors" label.
  - Fallbacks: every fallback answer is flagged in the API.
- **Fairness and dignity.**
  - Two scores keep a language gap from being read as a physics gap.
  - The student's mother tongue is a starting point, not a weakness: help fades only after consistent correct answers, not lucky guesses.
- **Honest reporting.** The study compares SETU with Google Translate and reports every result, including non-significant ones.

## 5. Scalability

- **Content is built once per chapter and language.** Serving it is a static file, cached on the phone, so it costs nothing per student.
- **New languages.** IndicTrans2 covers all 22 scheduled languages. A new language needs only a glossary column and native-speaker review.
- **Live AI cost per student is small.** Explanations are cached per sentence and level, so the 100th student reading a sentence costs nothing. The writing dial makes one call per answer, and help modes reuse it. Scans are cached by photo.
- **Offline first.** Answers queue on the phone and sync in bulk, and `client_id` makes resends safe. Weak networks don't lose work.
- **Server.** The prototype runs as one free Render instance with in-memory hot state.
- **Path to scale.**
  - Move hot state and the cache to Postgres or Redis, then run several stateless instances behind a load balancer.
  - Put chapter files and audio on a CDN.
  - Use a batch API for the content pipeline.
- **Measured so far.** Gemini health check 3.1 s (Flash-Lite first). Still to measure: [requests/s on the free tier], [median explain latency], [scan time for the 2 demo pages], [% of levels passing the glossary lock first time].

## 6. Live status

As of 25 Dec 2026, the backend is live at https://setu-api-bali.onrender.com, and the writing dial works end to end with real Gemini. Explain, Scan and the app's connection through Vercel are not tested yet.

| Part | Status | Evidence |
| --- | --- | --- |
| Render deploy | Live | `/health` answers on the free plan |
| Gemini | Working | `/health/ai`: 3.1 s with Flash-Lite first |
| Writing dial (`/write`) | Working, real Gemini | "Force is mass multiply acceleration" became "Force is mass multiplied by acceleration", with a Hinglish reason, one hint and score 3 |
| Supabase | Saving | New student and writing-attempt rows seen in the tables |
| Pull request 10 | Checks pass, awaiting approval | Backend tests, build and end-to-end checks green |
| Explain (`/explain`) | Not tested live | [result after a phone test] |
| Scan (`/scan`) | Not tested live | [time and result for the 2 demo pages] |
| App through Vercel | Not connected yet | Needs `VITE_API_MODE=real` and `VITE_API_URL` on Vercel |

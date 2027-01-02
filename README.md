# SETU — मातृभाषा से English textbook तक

Mobile-first PWA . Hindi/Marathi-medium Class 11 students read every textbook sentence at their own level (L1 mother tongue → L6 original English).

**Stack:** React + TypeScript + Vite, Tailwind v4, Framer Motion, canvas-confetti, lottie-react, React Router, Zustand, TanStack Query, vite-plugin-pwa, Dexie.

## Run

```bash
npm install
cp .env.example .env      # VITE_API_MODE=mock works with no backend
npm run dev               # http://localhost:5173  (component demo: /dev)
```

| Command | What |
|---|---|
| `npm run dev` | dev server, also on your Wi‑Fi IP |
| `npm run build` | type-check + production build (CI runs this) |
| `npm run preview` | serve the production build (service worker active) |

### Mock ↔ real API
`.env` → `VITE_API_MODE=real` and `VITE_API_URL=https://your-backend`. Restart `npm run dev`. On Vercel set the same two variables under *Settings → Environment Variables* and redeploy.

## Test on your phone
1. Phone + laptop on the same Wi‑Fi.
2. `npm run dev` → note the **Network:** URL it prints (e.g. `http://192.168.1.7:5173`) and open it in Chrome on the phone.
3. Windows firewall prompt → allow Node on private networks.
4. Offline / install / airplane-mode tests need HTTPS → use the **Vercel URL**, not the Wi‑Fi URL.

### Airplane-mode test (on the Vercel URL)
1. Open the app online, finish onboarding, open **each lesson once** (this downloads the lesson + its audio).
2. Turn on airplane mode. Close the tab/app completely and reopen it.
3. Home loads with the orange "You are offline" banner. Any opened lesson loads; tap-easier and hold-to-listen work.
4. Answer questions → banner shows "N answers will sync".
5. Turn airplane mode off → within a few seconds the count goes to 0 and levels refresh.
Write, Scan and Explain need internet (buttons say so when offline).

## Folder ownership
| Folder | Owner |
|---|---|
| `src/components`, `src/api`, `src/store`, `src/db`, `src/lib`, `src/hooks`, `src/screens/{home,learn,write,scan,teacher}` | Member 1 |
| `src/screens/{onboarding,progress,profile}`, `tests/` | Member 4 |
| `src/App.tsx` (router), `src/screens/teacher` | Member 1 |

Shared component docs: **COMPONENTS.md**.

## Git rules
- `main` always works (CI must be green). One feature per branch: `feat/question-cards`, `m4/placement`.
- PR → review → squash merge. No API keys in code (`.env` only).
- Feature freeze **26 Dec 2026**.

## Features (Member 1)
| Screen | Route | Notes |
|---|---|---|
| Home learning path | `/` | streak/XP → Progress, language chip → Profile, Write + Scan shortcuts |
| Lesson loop | `/lesson/:id` | read → subject Q → English Q per paragraph; tap = easier, hold = listen, bulb = Explain |
| Writing dial | `/write` | pick exam question, write in any language mix, dial = Hints / Rewrite / Score |
| Scan | `/scan` → `/scan/result` | camera/gallery, drag-to-crop, shrinks photo to ≤1600 px before upload |
| Teacher dashboard | `/teacher` | PIN checked by the server (`TEACHER_KEY` on Render; mock mode only uses `VITE_TEACHER_PIN`, default 2027); auto-refresh 15 s; sorted by who needs help |
| Component demo | `/dev` | every shared component + reset demo data |

Exam questions for the Writing dial live in `src/api/fixtures/exam_questions.ts` (the API has no list endpoint yet).

## Mock data
`src/api/fixtures/chapter_hi.json` — Laws of Motion, 5 lessons, 12 sentences × 6 levels, 2 questions per paragraph. The mock follows the real learner-model rules (`src/lib/learner.ts`). Reset demo data at `/dev`.

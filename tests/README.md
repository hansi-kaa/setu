# tests/ — Member 4

End-to-end demo test for SETU (Playwright, 360x780 phone viewport, mock API).

## What it does
`e2e/demo.spec.ts` plays the whole demo: Welcome → Language → Placement (6 questions) →
Home → Lesson 1 (read each paragraph, answer both questions) → Lesson complete → Progress.
It answers every question correctly by looking the question text up in `src/api/fixtures/chapter_hi.json`,
so Lesson complete must show **100%** and **+60 XP** (4 correct × 10 + 20 lesson bonus).

## Run it
```bash
npm i -D @playwright/test        # once (Member 1 adds it to package.json)
npx playwright install chromium  # once per computer
npm run build                    # the test runs the built app (npm run preview)
npx playwright test -c tests/playwright.config.ts
```
Windows CMD, CI-style (no animations, faster): `set CI=1&& npx playwright test -c tests/playwright.config.ts`

Screenshots of each step are saved in `tests/test-results/*/` (use them for the demo video / slides).

## If it fails
- **Port 4173 busy** → close the old `vite preview` window, or `npx kill-port 4173`.
- **Button not found** → a screen's text changed. The test uses the Hindi labels (`आगे बढ़ें`, `जाँचें`, `पूरा करें`)
  and `Start`, `Lesson 1:`; update the constants at the top of `demo.spec.ts`.
- **Fixture changed** (new questions) → the test reads the fixture, so it adapts, but the XP expectation
  (`questions in lesson 1 × 10 + 20`) is computed from it too.
- Open the HTML report: `npx playwright show-report tests/playwright-report`.

`test-results/` and `playwright-report/` must be in `.gitignore` (ask Member 1 once).

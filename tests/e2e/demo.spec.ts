/**
 * SETU demo flow on a 360x780 phone (mock API):
 * welcome -> language -> placement (6 questions) -> lesson (both questions of every paragraph)
 * -> lesson complete -> progress.
 *
 * Every question is answered CORRECTLY by looking its text up in the mock fixture,
 * so the numbers on Lesson complete are predictable: 100% accuracy and 10 XP per answer + 20 lesson bonus.
 */
import { expect, test } from '@playwright/test'
import type { Page, TestInfo } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

interface Q { id: string; text: string; options: string[]; answer_index: number }
interface Fixture { lessons: { id: string; paragraphs: { questions: Q[] }[] }[] }

const fixture = JSON.parse(
  readFileSync(fileURLToPath(new URL('../../src/api/fixtures/chapter_hi.json', import.meta.url)), 'utf8'),
) as Fixture
const questions = fixture.lessons.flatMap((l) => l.paragraphs.flatMap((p) => p.questions))
const lesson1 = fixture.lessons[0]
const lesson1Questions = lesson1.paragraphs.flatMap((p) => p.questions).length

// Hindi UI labels (the default language) — see src/lib/i18n.ts
const CONTINUE = 'आगे बढ़ें'
const CHECK = 'जाँचें'
const FINISH = 'पूरा करें'
const XP_PER_CORRECT = 10
const XP_PER_LESSON = 20

let shotNo = 0
async function shot(page: Page, info: TestInfo, name: string) {
  shotNo += 1
  const path = info.outputPath(`${String(shotNo).padStart(2, '0')}-${name}.png`)
  // Let entrance animations and count-ups finish so the picture is the settled screen (local runs only).
  if (!process.env.CI) await page.waitForTimeout(2000)
  await page.screenshot({ path })
  await info.attach(name, { path, contentType: 'image/png' })
}

/** Pick the right option for the question on screen, press Check, then the sheet's button. */
async function answerCorrectly(page: Page) {
  const radio = page.getByRole('radiogroup')
  await expect(radio).toBeVisible()
  const text = (await page.locator('p[lang]').first().innerText()).trim()
  const q = questions.find((x) => x.text.trim() === text)
  expect(q, `question "${text}" must exist in the fixture`).toBeTruthy()
  await radio.getByRole('button').nth(q!.answer_index).click()
  await page.getByRole('button', { name: CHECK }).click()
  await page.getByRole('button', { name: new RegExp(`${CONTINUE}|${FINISH}`) }).last().click()
}

test('demo flow: welcome → language → placement → lesson → complete → progress', async ({ page }, info) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))

  // 1. Welcome — students without an account land here automatically
  await page.goto('/')
  await expect(page).toHaveURL(/\/welcome$/)
  await expect(page.getByText('From your language to English textbooks')).toBeVisible()
  const start = page.getByRole('button', { name: 'Start' })
  await expect(start).toBeDisabled()
  await page.getByPlaceholder('Your name').fill('Asha')
  await expect(start).toBeEnabled()
  await shot(page, info, 'welcome')
  await start.click()

  // 2. Language
  await expect(page).toHaveURL(/\/language$/)
  await page.getByRole('button', { name: /Hindi/ }).click()
  await expect(page.getByRole('button', { name: /Hindi/ })).toHaveAttribute('aria-pressed', 'true')
  await shot(page, info, 'language')
  await page.getByRole('button', { name: CONTINUE }).click()

  // 3. Placement — 6 questions
  await expect(page).toHaveURL(/\/placement$/)
  for (let i = 0; i < 6; i++) {
    if (i === 0) await shot(page, info, 'placement-question')
    await answerCorrectly(page)
  }
  await expect(page).toHaveURL((u) => u.pathname === '/', { timeout: 15_000 })

  // 4. Home -> lesson 1
  await page.getByRole('button', { name: /Lesson 1:/ }).click()
  await expect(page).toHaveURL(/\/lesson\/l1$/)

  // 5. Lesson: read each paragraph, then answer both of its questions
  for (const paragraph of lesson1.paragraphs) {
    await expect(page.getByRole('radiogroup')).toHaveCount(0)
    await page.getByRole('button', { name: CONTINUE }).click()
    for (let i = 0; i < paragraph.questions.length; i++) await answerCorrectly(page)
  }

  // 6. Lesson complete
  await expect(page).toHaveURL(/\/lesson\/l1\/complete$/)
  await expect(page.getByRole('heading', { name: 'Lesson complete!' })).toBeVisible()
  await expect(page.getByTestId('accuracy')).toHaveText('100%')
  await expect(page.getByTestId('xp-earned')).toHaveText(`+${lesson1Questions * XP_PER_CORRECT + XP_PER_LESSON}`)
  await expect(page.getByTestId('terms-moved')).toContainText('moved to English')
  await shot(page, info, 'lesson-complete')
  await page.getByRole('button', { name: CONTINUE }).click()
  await expect(page).toHaveURL((u) => u.pathname === '/')

  // 7. Progress (no link on Home yet, so open it directly — the store is saved in localStorage)
  await page.goto('/progress')
  await expect(page.getByRole('heading', { name: 'English independence' })).toBeVisible()
  await expect(page.getByTestId('independence-pct')).not.toHaveText('0%')
  await expect(page.getByTestId('independence-pct')).toHaveText(/^\d+%$/)
  await expect(page.locator('[data-testid="term-chart"] .recharts-bar-rectangle').first()).toBeVisible()
  const calendar = page.getByTestId('streak-calendar')
  await expect(calendar.locator('[data-active]')).toHaveCount(28)
  await expect(calendar.locator('[data-active="true"]').first()).toBeVisible()
  await shot(page, info, 'progress')
  await calendar.scrollIntoViewIfNeeded()
  await shot(page, info, 'progress-calendar')

  expect(errors, 'no uncaught page errors').toEqual([])
})

/**
 * Answer queue: every answer is saved locally first, then sent in bulk when online.
 * client_id makes re-sending safe (server must ignore duplicates).
 */
import { api } from '../api/client'
import { ApiError } from '../api/real'
import type { AnswerItem, AnswersRes } from '../api/types'
import { db } from './dexie'

export function newClientId(): string {
  return crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`
}

export async function queueAnswers(studentId: string, answers: AnswerItem[]) {
  const now = Date.now()
  await db.answerQueue.bulkPut(answers.map((a) => ({ ...a, student_id: studentId, queuedAt: now })))
}

let flushing: Promise<AnswersRes | null> | null = null
const listeners = new Set<(res: AnswersRes) => void>()

/** Run cb after every successful sync (used to refresh levels + progress). Returns unsubscribe. */
export function onSynced(cb: (res: AnswersRes) => void): () => void {
  listeners.add(cb)
  return () => listeners.delete(cb)
}

function isPermanent(err: unknown): boolean {
  return err instanceof ApiError && err.status >= 400 && err.status < 500 && err.status !== 408 && err.status !== 429
}

async function doFlush(): Promise<AnswersRes | null> {
  if (!navigator.onLine) return null
  const queued = await db.answerQueue.orderBy('queuedAt').toArray()
  if (queued.length === 0) return null
  const studentId = queued[0].student_id
  const batch = queued.filter((q) => q.student_id === studentId)
  let res: AnswersRes
  try {
    res = await api.postAnswers({
      student_id: studentId,
      answers: batch.map(({ client_id, question_id, correct, time_ms }) => ({ client_id, question_id, correct, time_ms })),
    })
  } catch (err) {
    // The server said no for good (e.g. 404: this student no longer exists; 400/422: bad data).
    // Resending can never work and would block every later answer on this phone, so drop them.
    // Network errors, 5xx, 408 and 429 are not permanent: keep the answers and retry later.
    if (isPermanent(err)) {
      console.warn(`[sync] dropped ${batch.length} answer(s) the server rejected:`, err)
      await db.answerQueue.bulkDelete(batch.map((b) => b.client_id))
      if (queued.length > batch.length) setTimeout(() => void flushQueue(), 0) // other students' answers
      return null
    }
    throw err
  }
  await db.answerQueue.bulkDelete(batch.map((b) => b.client_id))
  listeners.forEach((cb) => cb(res))
  return res
}

/** Send all queued answers. Returns the server response, or null if offline / nothing to send. */
export function flushQueue(): Promise<AnswersRes | null> {
  if (flushing) return flushing
  // Clear the lock only after the promise exists (doFlush can finish synchronously when offline).
  const p = doFlush()
    .catch((err) => {
      console.warn('[sync] will retry:', err)
      return null
    })
    .finally(() => {
      if (flushing === p) flushing = null
    })
  flushing = p
  return p
}

export function pendingCount(): Promise<number> {
  return db.answerQueue.count()
}

/** Call once at app start. */
export function startAutoSync() {
  window.addEventListener('online', () => void flushQueue())
  setInterval(() => void flushQueue(), 30_000)
  void flushQueue()
}

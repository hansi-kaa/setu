/**
 * Every URL in the app. Always navigate with these, never hard-code strings.
 * @example navigate(ROUTES.lesson('l1'))
 * The router itself lives in src/App.tsx (owned by Member 1 — Member 4 never edits it).
 */
export const ROUTES = {
  home: '/',
  lesson: (lessonId: string) => `/lesson/${lessonId}`,
  dev: '/dev',
  // Member 4 — onboarding flow: welcome → language → placement → home
  welcome: '/welcome',
  language: '/language',
  placement: '/placement',
  lessonComplete: (lessonId: string) => `/lesson/${lessonId}/complete`,
  progress: '/progress',
  profile: '/profile',
  // Member 1
  write: '/write',
  scan: '/scan',
  scanResult: '/scan/result',
  teacher: '/teacher',
} as const

/** Data the reader passes to the Lesson complete screen via navigate(…, { state }). */
export interface LessonCompleteState {
  lessonId: string
  xpEarned: number
  correct: number
  total: number
  /** Term ids already above the English threshold when the lesson started (so they aren't "moved" again). */
  englishBefore?: string[]
}

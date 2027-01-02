/**
 * Lesson complete — Route: ROUTES.lessonComplete(id).
 * The Reader navigates here with state: LessonCompleteState { lessonId, xpEarned, correct, total }.
 * Confetti, cheering mascot, XP count-up, accuracy %, "N terms moved to English", CONTINUE -> Home.
 *
 * "Moved to English" = terms of THIS lesson whose English score is now above 0.6
 * (the point where sentences are shown at level 5, almost fully English).
 */
import { motion, useReducedMotion } from 'framer-motion'
import { useEffect, useMemo } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { useChapter, useProgress } from '../../api/queries'
import { Button, Card, Mascot, Screen, SunBurst } from '../../components'
import { useCountUp } from '../../hooks/useCountUp'
import { celebrateBig, stopConfetti } from '../../lib/confetti'
import { t } from '../../lib/i18n'
import { ROUTES } from '../../routes'
import type { LessonCompleteState } from '../../routes'
import { useAppStore } from '../../store/useAppStore'

const ENGLISH_THRESHOLD = 0.6

export function LessonCompleteScreen() {
  const navigate = useNavigate()
  const state = (useLocation().state ?? {}) as Partial<LessonCompleteState>
  const lang = useAppStore((s) => s.language)
  const reduceMotion = useReducedMotion()

  const { data: chapter } = useChapter()
  const { data: progress } = useProgress()

  const total = state.total ?? 0
  const correct = state.correct ?? 0
  const accuracy = total > 0 ? Math.round((correct / total) * 100) : 0

  // Terms taught in this lesson that the student now handles in English.
  const movedTerms = useMemo(() => {
    const lesson = chapter?.lessons.find((l) => l.id === state.lessonId)
    if (!lesson || !progress) return []
    const ids = new Set(lesson.paragraphs.flatMap((p) => p.sentences.flatMap((s) => s.terms)))
    const before = new Set(state.englishBefore ?? [])
    return progress.terms
      .filter((tp) => ids.has(tp.term_id) && tp.english_score > ENGLISH_THRESHOLD && !before.has(tp.term_id))
      .map((tp) => chapter?.glossary.find((g) => g.id === tp.term_id)?.en ?? tp.term_id)
  }, [chapter, progress, state.lessonId, state.englishBefore])

  const xpShown = useCountUp(state.xpEarned ?? 0, { delay: 400 })
  const accShown = useCountUp(accuracy, { delay: 600, duration: 1000 })
  const movedShown = useCountUp(movedTerms.length, { delay: 800, duration: 700 })

  useEffect(() => {
    celebrateBig()
    return () => stopConfetti()
  }, [])

  const pop = (delay: number) =>
    reduceMotion
      ? {}
      : {
          initial: { opacity: 0, scale: 0.8, y: 20 },
          animate: { opacity: 1, scale: 1, y: 0 },
          transition: { delay, type: 'spring' as const, stiffness: 220, damping: 16 },
        }

  return (
    <Screen
      action={
        <Button fullWidth size="lg" onClick={() => navigate(ROUTES.home, { replace: true })}>
          {t('continue', lang)}
        </Button>
      }
    >
      <div className="flex flex-col items-center gap-3 pt-4 text-center">
        <motion.div
          className="relative grid place-items-center"
          initial={reduceMotion ? false : { scale: 0.4, rotate: -10, opacity: 0 }}
          animate={{ scale: 1, rotate: 0, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 160, damping: 10 }}
        >
          <SunBurst size={300} />
          <Mascot pose={accuracy >= 50 ? 'cheer' : 'happy'} size={170} />
        </motion.div>

        <h1 className="text-4xl font-extrabold text-xp">Lesson complete!</h1>
        <p className="text-base text-muted">{t('correctTitle', lang)}</p>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-3">
        <motion.div {...pop(0.3)} className="h-full">
          <Card className="h-full border-xp-dark bg-xp text-center shadow-[0_5px_0_var(--color-xp-dark)]">
            <p className="text-base font-bold text-on-light">XP</p>
            <p data-testid="xp-earned" className="text-4xl font-extrabold text-on-light">
              +{xpShown}
            </p>
          </Card>
        </motion.div>
        <motion.div {...pop(0.45)} className="h-full">
          <Card className="h-full border-info-dark bg-info text-center text-white shadow-[0_5px_0_var(--color-info-dark)]">
            <p className="text-base font-bold">Accuracy</p>
            <p data-testid="accuracy" className="text-4xl font-extrabold">
              {accShown}%
            </p>
            <p className="text-base text-white/85">
              {correct}/{total}
            </p>
          </Card>
        </motion.div>
      </div>

      <motion.div {...pop(0.6)} className="mt-3">
        <Card className="border-primary-dark bg-primary text-center text-on-primary shadow-[0_5px_0_var(--color-primary-dark)]">
          <p data-testid="terms-moved" className="text-2xl font-extrabold">
            {movedShown} {movedShown === 1 ? 'term' : 'terms'} moved to English
          </p>
          {movedTerms.length > 0 && (
            <div className="mt-2 flex flex-wrap justify-center gap-2">
              {movedTerms.slice(0, 6).map((name) => (
                <span key={name} className="rounded-full bg-black/15 px-3 py-1 text-base font-bold text-on-primary">
                  {name}
                </span>
              ))}
            </div>
          )}
        </Card>
      </motion.div>
    </Screen>
  )
}

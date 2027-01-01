/**
 * Lesson loop: read paragraph → subject question → English question → next paragraph … → Lesson complete.
 * - Reading: each sentence at the student's level. Tap = one level easier (this session only),
 *   long-press = listen, bulb = Explain sheet (glows when the subject score is weak).
 * - Questions: pick → Check → green/red BottomSheet, sound, vibration, +XP.
 * - After each paragraph the answers are queued offline and synced; new levels apply to the next paragraph.
 * Laptop demo shortcuts: 1–3 pick an option, Enter = main button.
 */
import { motion } from 'framer-motion'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import type { Level, Paragraph, Question } from '../../api/types'
import { useChapter, useExplain, useLevels, useProgress, useSubmitAnswers } from '../../api/queries'
import { BottomSheet, Button, Lottie, Mascot, Screen, XPToast } from '../../components'
import { XP_PER_CORRECT, XP_PER_LESSON } from '../../config'
import { cacheLessonAudio } from '../../db/audioCache'
import { stopSpeaking } from '../../lib/audio'
import { feedback } from '../../lib/feedback'
import { localized, t } from '../../lib/i18n'
import { clampLevel } from '../../lib/levels'
import { ROUTES } from '../../routes'
import type { LessonCompleteState } from '../../routes'
import { useAppStore } from '../../store/useAppStore'
import { QuestionCard } from './QuestionCard'
import type { QuestionResult } from './QuestionCard'
import { SentenceRow } from './SentenceRow'

const DEFAULT_LEVEL: Level = 3

type Step = { kind: 'read'; paragraph: Paragraph } | { kind: 'question'; paragraph: Paragraph; question: Question }

interface PendingAnswer {
  question_id: string
  correct: boolean
  time_ms: number
}

export function ReaderScreen() {
  const { lessonId = '' } = useParams()
  const navigate = useNavigate()
  const lang = useAppStore((s) => s.language)
  const studentId = useAppStore((s) => s.student?.id)
  const addXP = useAppStore((s) => s.addXP)
  const completeLesson = useAppStore((s) => s.completeLesson)

  const { data: chapter, isLoading } = useChapter()
  const { data: levelsRes } = useLevels()
  const { data: progressAtStart } = useProgress()
  // terms already in English when this lesson started, so Lesson complete only counts new ones
  const englishBefore = useRef<string[] | undefined>(undefined)
  useEffect(() => {
    if (progressAtStart && englishBefore.current === undefined)
      englishBefore.current = progressAtStart.terms.filter((tp) => tp.english_score > 0.6).map((tp) => tp.term_id)
  }, [progressAtStart])
  const explain = useExplain()
  const submit = useSubmitAnswers()

  const [stepIndex, setStepIndex] = useState(0)
  const [overrides, setOverrides] = useState<Record<string, Level>>({})
  const [explainFor, setExplainFor] = useState<string | null>(null)
  const [selected, setSelected] = useState<number | null>(null)
  const [result, setResult] = useState<QuestionResult>(null)
  const [xpToast, setXpToast] = useState(0)
  const [stats, setStats] = useState({ correct: 0, total: 0, xp: 0 })

  const shownAt = useRef(Date.now())
  const paraAnswers = useRef<PendingAnswer[]>([])
  /** Subject-question result for the current paragraph, to tell an English problem from a physics problem. */
  const subjectCorrect = useRef<Record<string, boolean>>({})
  const [gapNote, setGapNote] = useState<'english' | 'physics' | null>(null)

  const lesson = useMemo(() => chapter?.lessons.find((l) => l.id === lessonId), [chapter, lessonId])
  const steps = useMemo<Step[]>(
    () =>
      (lesson?.paragraphs ?? []).flatMap((p) => [
        { kind: 'read' as const, paragraph: p },
        ...p.questions.map((q) => ({ kind: 'question' as const, paragraph: p, question: q })),
      ]),
    [lesson],
  )
  const step = steps[stepIndex]
  const isLastStep = stepIndex === steps.length - 1

  useEffect(() => {
    shownAt.current = Date.now()
  }, [stepIndex])

  // Download this lesson's audio so "hold to listen" works offline.
  useEffect(() => {
    if (lesson) void cacheLessonAudio(lesson)
  }, [lesson])

  const levelOf = (sentenceId: string): Level =>
    overrides[sentenceId] ?? levelsRes?.levels[sentenceId] ?? DEFAULT_LEVEL

  const close = () => {
    stopSpeaking()
    navigate(ROUTES.home)
  }

  const flushParagraph = () => {
    if (paraAnswers.current.length === 0) return
    submit.mutate(paraAnswers.current)
    paraAnswers.current = []
  }

  const finishLesson = () => {
    flushParagraph()
    completeLesson(lessonId)
    addXP(XP_PER_LESSON)
    const state: LessonCompleteState = {
      lessonId,
      xpEarned: stats.xp + XP_PER_LESSON,
      correct: stats.correct,
      total: stats.total,
      englishBefore: englishBefore.current,
    }
    navigate(ROUTES.lessonComplete(lessonId), { replace: true, state })
  }

  const advance = () => {
    stopSpeaking()
    const next = steps[stepIndex + 1]
    // Paragraph finished → send its answers so the next paragraph uses updated levels.
    if (step?.kind === 'question' && (!next || next.kind === 'read')) flushParagraph()
    if (!next) return finishLesson()
    setSelected(null)
    setResult(null)
    setGapNote(null)
    setStepIndex((i) => i + 1)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const check = () => {
    if (step?.kind !== 'question' || selected === null || result) return
    const correct = selected === step.question.answer_index
    paraAnswers.current.push({ question_id: step.question.id, correct, time_ms: Date.now() - shownAt.current })
    const pid = step.paragraph.id
    if (step.question.type === 'subject') {
      subjectCorrect.current[pid] = correct
      setGapNote(null)
    } else {
      const subj = subjectCorrect.current[pid]
      setGapNote(subj === true && !correct ? 'english' : subj === false && correct ? 'physics' : null)
    }
    setResult(correct ? 'correct' : 'wrong')
    setStats((s) => ({
      correct: s.correct + (correct ? 1 : 0),
      total: s.total + 1,
      xp: s.xp + (correct ? XP_PER_CORRECT : 0),
    }))
    if (correct) {
      feedback.correct()
      addXP(XP_PER_CORRECT)
      setXpToast(XP_PER_CORRECT)
    } else {
      feedback.wrong()
    }
  }

  const select = (i: number) => {
    if (result) return
    setSelected(i)
  }

  // Keyboard shortcuts for laptop demos.
  const keyHandler = useRef<(e: KeyboardEvent) => void>(() => {})
  keyHandler.current = (e: KeyboardEvent) => {
    if (explainFor) return
    // A focused button already handles Enter itself — don't fire twice.
    if ((e.target as HTMLElement | null)?.closest?.('button, input, textarea, [role="button"]')) return
    if (step?.kind === 'question' && !result && ['1', '2', '3', '4'].includes(e.key)) {
      const i = Number(e.key) - 1
      if (i < step.question.options.length) select(i)
    }
    if (e.key === 'Enter') {
      if (step?.kind === 'read') advance()
      else if (result) advance()
      else check()
    }
  }
  useEffect(() => {
    const h = (e: KeyboardEvent) => keyHandler.current(e)
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])

  const onXpDone = useCallback(() => setXpToast(0), [])

  const openExplain = (sentenceId: string) => {
    setExplainFor(sentenceId)
    if (studentId) explain.mutate({ student_id: studentId, sentence_id: sentenceId, lang })
  }

  if (isLoading) {
    return (
      <Screen onClose={close} progress={0}>
        <div className="grid min-h-[60dvh] place-items-center">
          <Mascot pose="loading" />
        </div>
      </Screen>
    )
  }

  if (!lesson || !step) {
    return (
      <Screen onClose={close} title="Lesson" action={<Button fullWidth onClick={close}>Home</Button>}>
        <div className="flex min-h-[50dvh] flex-col items-center justify-center gap-3">
          <Mascot pose="sad" />
          <p className="text-muted">Lesson not found.</p>
        </div>
      </Screen>
    )
  }

  const progress = (stepIndex + (result ? 1 : 0)) / steps.length

  const action =
    step.kind === 'read' ? (
      <Button fullWidth size="lg" onClick={advance}>
        {isLastStep ? t('finish', lang) : t('continue', lang)}
      </Button>
    ) : (
      <Button fullWidth size="lg" disabled={selected === null || !!result} onClick={check}>
        {t('check', lang)}
      </Button>
    )

  return (
    <Screen onClose={close} progress={progress} action={action}>
      {step.kind === 'read' ? (
        <>
          <div className="mb-3 flex items-center gap-3">
            <Mascot pose="idle" size={56} />
            <div className="min-w-0">
              <p className="text-sm font-bold uppercase tracking-wide text-primary">
                {lesson.paragraphs.findIndex((p) => p.id === step.paragraph.id) + 1} / {lesson.paragraphs.length}
              </p>
              <h1 className="truncate text-2xl font-extrabold leading-tight">{localized(lesson.title, lang)}</h1>
            </div>
          </div>
          <motion.div
            key={step.paragraph.id}
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ type: 'spring', stiffness: 260, damping: 26 }}
            className="flex flex-col gap-1 rounded-3xl border-2 border-line bg-surface p-2 shadow-pop"
          >
            {step.paragraph.sentences.map((s) => (
              <SentenceRow
                key={s.id}
                sentence={s}
                level={levelOf(s.id)}
                lang={lang}
                explainGlow={!!levelsRes?.explain.includes(s.id)}
                onEasier={() => setOverrides((o) => ({ ...o, [s.id]: clampLevel(levelOf(s.id) - 1) }))}
                onExplain={() => openExplain(s.id)}
              />
            ))}
          </motion.div>
          <p className="mt-3 rounded-xl bg-surface/60 px-3 py-2 text-center text-sm font-bold text-muted">{t('readerHint', lang)}</p>
        </>
      ) : (
        <QuestionCard question={step.question} uiLang={lang} selected={selected} result={result} onSelect={select} />
      )}

      {/* Answer feedback */}
      {step.kind === 'question' && (
        <BottomSheet
          open={result !== null}
          tone={result === 'correct' ? 'correct' : 'wrong'}
          icon={result === 'correct' ? <Lottie src="/lottie/success.json" width={44} height={44} loop={false} /> : undefined}
          title={result === 'correct' ? t('correctTitle', lang) : t('wrongTitle', lang)}
          actionLabel={isLastStep ? t('finish', lang) : t('continue', lang)}
          onAction={advance}
        >
          {gapNote === 'english' && (
            <div data-testid="english-gap" className="mb-3 rounded-xl border-2 border-streak bg-surface/40 p-3">
              <p className="font-display text-lg font-bold text-ink">{t('englishGapTitle', lang)}</p>
              <p className="text-base text-ink">{t('englishGapBody', lang)}</p>
            </div>
          )}
          {gapNote === 'physics' && (
            <div data-testid="physics-gap" className="mb-3 rounded-xl border-2 border-info bg-surface/40 p-3">
              <p className="text-base text-ink">{t('physicsGapBody', lang)}</p>
            </div>
          )}
          {result === 'wrong' && (
            <p className="mb-1 font-bold">
              {t('correctAnswer', lang)}: {step.question.options[step.question.answer_index]}
            </p>
          )}
          <p>{step.question.explanation}</p>
        </BottomSheet>
      )}

      {/* Explain */}
      <BottomSheet
        open={explainFor !== null}
        tone="neutral"
        title={t('explain', lang)}
        onClose={() => setExplainFor(null)}
        actionLabel={t('gotIt', lang)}
        onAction={() => setExplainFor(null)}
      >
        {explain.isPending ? (
          <div className="flex justify-center py-4">
            <Mascot pose="thinking" size={96} />
          </div>
        ) : explain.isError ? (
          <p>Explanation needs internet. Try again when online.</p>
        ) : (
          <p className="whitespace-pre-line text-lg">{explain.data?.explanation}</p>
        )}
      </BottomSheet>

      <XPToast show={xpToast > 0} amount={xpToast} onDone={onXpDone} />
    </Screen>
  )
}

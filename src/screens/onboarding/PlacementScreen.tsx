/**
 * Placement quiz — Route: ROUTES.placement ("/placement").
 * 6 quick questions (3 subject in the mother tongue, 3 English terms), ProgressBar in the header,
 * Card options, BottomSheet feedback. At the end:
 *   1. create the student (if none yet)   2. POST /placement   3. go Home.
 * Questions come from the chapter (useChapter), so no extra data file is needed.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import type { PlacementAnswer, Question } from '../../api/types'
import { useChapter, useCreateStudent, usePlacement } from '../../api/queries'
import { BottomSheet, Button, Mascot, Screen } from '../../components'
import { celebrateBig } from '../../lib/confetti'
import { feedback } from '../../lib/feedback'
import { t } from '../../lib/i18n'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'
import { QuestionCard } from '../learn/QuestionCard'
import type { QuestionResult } from '../learn/QuestionCard'

const PER_TYPE = 3

/** Pick 3 subject + 3 English questions on different terms, alternating subject / English. */
function pickQuestions(all: Question[]): Question[] {
  const pick = (type: Question['type']) => {
    const used = new Set<string>()
    const out: Question[] = []
    for (const q of all) {
      if (q.type !== type || out.length === PER_TYPE) continue
      const term = q.terms[0]
      if (!term || used.has(term)) continue
      used.add(term)
      out.push(q)
    }
    return out
  }
  const subject = pick('subject')
  const english = pick('english')
  const mixed: Question[] = []
  for (let i = 0; i < PER_TYPE; i++) {
    if (subject[i]) mixed.push(subject[i])
    if (english[i]) mixed.push(english[i])
  }
  return mixed
}

export function PlacementScreen() {
  const navigate = useNavigate()
  const language = useAppStore((s) => s.language)
  const draftName = useAppStore((s) => s.draftName)

  const { data: chapter, isLoading, isError, refetch } = useChapter()
  const create = useCreateStudent()
  const placement = usePlacement()

  const questions = useMemo(
    () => pickQuestions(chapter?.lessons.flatMap((l) => l.paragraphs.flatMap((p) => p.questions)) ?? []),
    [chapter],
  )

  const [index, setIndex] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const [result, setResult] = useState<QuestionResult>(null)
  const [answers, setAnswers] = useState<PlacementAnswer[]>([])
  const [saving, setSaving] = useState(false)
  const [failed, setFailed] = useState(false)
  const submitted = useRef(false)

  const question = questions[index]
  const isLast = index === questions.length - 1

  const leave = () => navigate(ROUTES.welcome)

  /** Create the student if needed, send the answers, go Home. Safe to retry after a failure. */
  const finish = async (all: PlacementAnswer[]) => {
    if (submitted.current) return
    submitted.current = true
    setSaving(true)
    setFailed(false)
    try {
      let studentId = useAppStore.getState().student?.id
      if (!studentId) {
        const res = await create.mutateAsync({ name: draftName.trim() || 'Student', language, class: 11 })
        studentId = res.student_id
      }
      await placement.mutateAsync({ student_id: studentId, answers: all })
      celebrateBig(900)
      navigate(ROUTES.home, { replace: true })
    } catch {
      submitted.current = false
      setSaving(false)
      setFailed(true)
    }
  }

  const check = () => {
    if (!question || selected === null || result) return
    const correct = selected === question.answer_index
    setResult(correct ? 'correct' : 'wrong')
    if (correct) feedback.correct()
    else feedback.wrong()
    setAnswers((a) => [
      ...a,
      { question_id: question.id, term_id: question.terms[0], type: question.type, correct },
    ])
  }

  const next = () => {
    if (isLast) return void finish(answers)
    setSelected(null)
    setResult(null)
    setIndex((i) => i + 1)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  // Laptop shortcuts: 1-3 pick an option, Enter = main button.
  const keyHandler = useRef<(e: KeyboardEvent) => void>(() => {})
  keyHandler.current = (e) => {
    if (saving || !question) return
    if ((e.target as HTMLElement | null)?.closest?.('button, input, textarea')) return
    if (!result && ['1', '2', '3', '4'].includes(e.key)) {
      const i = Number(e.key) - 1
      if (i < question.options.length) setSelected(i)
    }
    if (e.key === 'Enter') {
      if (result) next()
      else check()
    }
  }
  useEffect(() => {
    const h = (e: KeyboardEvent) => keyHandler.current(e)
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])

  if (isLoading) {
    return (
      <Screen onClose={leave} progress={0}>
        <div className="grid min-h-[60dvh] place-items-center">
          <Mascot pose="loading" />
        </div>
      </Screen>
    )
  }

  if (isError || questions.length === 0) {
    return (
      <Screen
        onClose={leave}
        progress={0}
        action={
          <Button fullWidth size="lg" onClick={() => void refetch()}>
            {t('retry', language)}
          </Button>
        }
      >
        <div className="flex min-h-[50dvh] flex-col items-center justify-center gap-3 text-center">
          <Mascot pose="sad" />
          <p className="text-lg text-muted">{t('offline', language)}</p>
        </div>
      </Screen>
    )
  }

  // All answered: show the "setting up" / retry state while the student is created.
  if (saving || failed) {
    return (
      <Screen
        progress={1}
        action={
          failed ? (
            <Button fullWidth size="lg" onClick={() => void finish(answers)}>
              {t('retry', language)}
            </Button>
          ) : undefined
        }
      >
        <div className="flex min-h-[60dvh] flex-col items-center justify-center gap-4 text-center">
          <Mascot pose={failed ? 'sad' : 'loading'} />
          <p className="text-lg text-muted">{failed ? t('offline', language) : 'Setting up your path…'}</p>
        </div>
      </Screen>
    )
  }

  return (
    <Screen
      onClose={leave}
      progress={(index + (result ? 1 : 0)) / questions.length}
      action={
        <Button fullWidth size="lg" disabled={selected === null || !!result} onClick={check}>
          {t('check', language)}
        </Button>
      }
    >
      <QuestionCard
        question={question}
        uiLang={language}
        selected={selected}
        result={result}
        onSelect={(i) => !result && setSelected(i)}
      />

      <BottomSheet
        open={result !== null}
        tone={result === 'correct' ? 'correct' : 'wrong'}
        title={result === 'correct' ? t('correctTitle', language) : t('wrongTitle', language)}
        actionLabel={isLast ? t('finish', language) : t('continue', language)}
        onAction={next}
      >
        {result === 'wrong' && (
          <p className="mb-1 font-bold">
            {t('correctAnswer', language)}: {question.options[question.answer_index]}
          </p>
        )}
        <p>{question.explanation}</p>
      </BottomSheet>
    </Screen>
  )
}

/** Home — chapter banner, Write/Scan tiles and a winding 3D lesson path on the warm canvas. */
import { motion, useAnimationControls } from 'framer-motion'
import { useEffect } from 'react'
import { useNavigate } from 'react-router'
import type { Lesson } from '../../api/types'
import { useChapter } from '../../api/queries'
import {
  Button,
  CameraIcon,
  CheckIcon,
  FlameIcon,
  LockIcon,
  Mascot,
  PenIcon,
  Screen,
  StarIcon,
} from '../../components'
import { useOnline } from '../../hooks/useOnline'
import { usePendingSync } from '../../hooks/usePendingSync'
import { cn } from '../../lib/cn'
import { stopConfetti } from '../../lib/confetti'
import { feedback } from '../../lib/feedback'
import { LANGUAGES, localized, t } from '../../lib/i18n'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'

type Status = 'done' | 'current' | 'locked'

/** Horizontal offsets (px) that make the path wind left and right. */
const OFFSETS = [0, 64, 92, 64, 0, -64, -92, -64]
const ROW = 168 // room for a 2-line title under each circle (long Marathi titles overlapped the next one)
const NODE = 80

export function HomeScreen() {
  const navigate = useNavigate()
  const lang = useAppStore((s) => s.language)
  const xp = useAppStore((s) => s.xp)
  const streak = useAppStore((s) => s.streak)
  const completed = useAppStore((s) => s.completedLessons)
  const online = useOnline()
  const pending = usePendingSync()
  const { data: chapter, isLoading, isError, refetch } = useChapter()

  // Clear any celebration confetti left over from the previous screen.
  useEffect(() => stopConfetti(), [])

  const lessons = chapter?.lessons ?? []
  const currentIndex = lessons.findIndex((l) => !completed.includes(l.id))
  const statusOf = (i: number, l: Lesson): Status =>
    completed.includes(l.id) ? 'done' : i === currentIndex ? 'current' : 'locked'
  const current = currentIndex >= 0 ? lessons[currentIndex] : null
  const doneCount = lessons.filter((l) => completed.includes(l.id)).length

  const pill = 'flex min-h-11 items-center gap-1.5 rounded-full border-2 border-line bg-surface px-3 font-display text-lg font-extrabold shadow-[0_3px_0_var(--color-line)] active:translate-y-0.5 active:shadow-none'
  const header = (
    <div className="flex w-full items-center justify-between py-1">
      <button type="button" onClick={() => navigate(ROUTES.profile)} aria-label="Profile and settings" className={cn(pill, 'text-ink')}>
        {LANGUAGES[lang].native}
      </button>
      <div className="flex items-center gap-2">
        <button type="button" onClick={() => navigate(ROUTES.progress)} aria-label={`Day streak: ${streak}`} className={cn(pill, 'text-streak')}>
          <FlameIcon className="size-6 text-streak" />
          {streak}
        </button>
        <button type="button" onClick={() => navigate(ROUTES.progress)} aria-label={`XP: ${xp}`} className={cn(pill, 'text-xp')}>
          <StarIcon className="size-6 text-xp" />
          {xp}
        </button>
      </div>
    </div>
  )

  if (isLoading) {
    return (
      <Screen header={header} nav>
        <div className="grid min-h-[60dvh] place-items-center">
          <Mascot pose="loading" />
        </div>
      </Screen>
    )
  }

  if (isError || !chapter) {
    return (
      <Screen header={header} nav action={<Button fullWidth onClick={() => refetch()}>{t('retry', lang)}</Button>}>
        <div className="flex min-h-[60dvh] flex-col items-center justify-center gap-4 text-center">
          <Mascot pose="sad" />
          <p className="text-lg text-muted">{online ? 'Could not load the chapter.' : t('offline', lang)}</p>
        </div>
      </Screen>
    )
  }

  // Path geometry (node centres) for the dotted trail.
  const W = 328
  const centres = lessons.map((_, i) => ({ x: W / 2 + OFFSETS[i % OFFSETS.length], y: i * ROW + NODE / 2 + 8 }))
  const trail = centres
    .map((c, i) => {
      if (i === 0) return `M ${c.x} ${c.y}`
      const p = centres[i - 1]
      const my = (p.y + c.y) / 2
      return `C ${p.x} ${my}, ${c.x} ${my}, ${c.x} ${c.y}`
    })
    .join(' ')

  return (
    <Screen
      header={header}
      nav
      action={
        current ? (
          <Button fullWidth size="lg" onClick={() => navigate(ROUTES.lesson(current.id))}>
            {t('start', lang)}: {localized(current.title, lang)}
          </Button>
        ) : (
          <Button fullWidth size="lg" variant="secondary" onClick={() => navigate(ROUTES.progress)}>
            Chapter complete 🎉
          </Button>
        )
      }
    >
      {!online && (
        <p className="mb-3 rounded-xl bg-streak-soft px-3 py-2 text-center text-sm font-bold text-streak">
          {t('offline', lang)} — downloaded lessons still work
          {pending > 0 && ` · ${pending} answers will sync`}
        </p>
      )}

      {/* Chapter banner */}
      <section className="relative mb-5 overflow-hidden rounded-3xl bg-gradient-to-br from-[#7b2ff7] to-[#f107a3] p-5 pr-28 text-white shadow-[0_6px_0_#4b1696]">
        <span className="absolute -right-6 -top-8 size-32 rounded-full bg-white/10" />
        <span className="absolute -bottom-10 right-16 size-24 rounded-full bg-white/10" />
        <p className="relative text-sm font-bold uppercase tracking-wide text-white/85">Physics · Class 11 · Ch 5</p>
        <h2 className="relative mb-3 text-3xl font-extrabold leading-tight">
          {lang === 'mr' ? 'गतीचे नियम' : lang === 'as' ? 'গতিৰ সূত্ৰ' : 'गति के नियम'}
        </h2>
        <div className="relative flex items-center gap-2">
          <div className="h-3 flex-1 overflow-hidden rounded-full bg-white/25">
            <motion.div className="h-full rounded-full bg-xp" initial={false} animate={{ width: `${(doneCount / Math.max(1, lessons.length)) * 100}%` }} />
          </div>
          <span className="text-sm font-extrabold">
            {doneCount}/{lessons.length}
          </span>
        </div>
        <div className="absolute -bottom-3 right-2">
          <Mascot pose={doneCount === lessons.length ? 'cheer' : 'happy'} size={104} />
        </div>
      </section>

      {/* Tools */}
      <div className="mb-10 grid grid-cols-2 gap-3">
        <button
          type="button"
          onPointerDown={() => feedback.tap()}
          onClick={() => navigate(ROUTES.write)}
          className="flex min-h-20 items-center gap-3 rounded-2xl bg-[#0096c7] px-3 text-left text-white shadow-[0_5px_0_#006a8e] transition-transform active:translate-y-1 active:shadow-none"
        >
          <span className="grid size-11 shrink-0 place-items-center rounded-full bg-white/20">
            <PenIcon className="size-6" />
          </span>
          <span className="font-display text-lg font-extrabold leading-tight">{t('writeTitle', lang)}</span>
        </button>
        <button
          type="button"
          onPointerDown={() => feedback.tap()}
          onClick={() => navigate(ROUTES.scan)}
          className="flex min-h-20 items-center gap-3 rounded-2xl bg-[#e8571f] px-3 text-left text-white shadow-[0_5px_0_#a83a10] transition-transform active:translate-y-1 active:shadow-none"
        >
          <span className="grid size-11 shrink-0 place-items-center rounded-full bg-white/20">
            <CameraIcon className="size-6" />
          </span>
          <span className="font-display text-lg font-extrabold leading-tight">{t('scanTitle', lang)}</span>
        </button>
      </div>

      {/* Path */}
      <div className="relative mx-auto mb-6" style={{ width: W, height: lessons.length * ROW }}>
        <svg className="pointer-events-none absolute inset-0" width={W} height={lessons.length * ROW} aria-hidden>
          <path d={trail} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={14} strokeLinecap="round" />
          <path d={trail} fill="none" stroke="var(--color-line)" strokeWidth={4} strokeLinecap="round" strokeDasharray="2 14" />
        </svg>
        <ol>
          {lessons.map((lesson, i) => (
            <PathNode
              key={lesson.id}
              x={centres[i].x}
              y={centres[i].y}
              title={localized(lesson.title, lang)}
              index={i}
              status={statusOf(i, lesson)}
              onOpen={() => navigate(ROUTES.lesson(lesson.id))}
            />
          ))}
        </ol>
      </div>
    </Screen>
  )
}

function PathNode({
  x,
  y,
  title,
  index,
  status,
  onOpen,
}: {
  x: number
  y: number
  title: string
  index: number
  status: Status
  onOpen: () => void
}) {
  const shake = useAnimationControls()

  const tap = () => {
    if (status === 'locked') {
      feedback.blocked()
      void shake.start({ x: [0, -8, 8, -6, 6, 0], transition: { duration: 0.35 } })
      return
    }
    onOpen()
  }

  const styles: Record<Status, string> = {
    done: 'bg-xp text-on-light shadow-[0_7px_0_var(--color-xp-dark)]',
    current: 'bg-primary text-on-primary shadow-[0_7px_0_var(--color-primary-dark)]',
    locked: 'bg-locked text-muted shadow-[0_7px_0_var(--color-locked-dark)]',
  }

  return (
    <li className="absolute flex flex-col items-center" style={{ left: x - 75, top: y - NODE / 2, width: 150 }}>
      {status === 'current' && (
        <>
          <motion.span
            className="absolute -top-12 z-10 rounded-xl border-2 border-primary bg-surface px-3 py-1 font-display text-base font-extrabold text-primary shadow-[0_3px_0_var(--color-primary)]"
            animate={{ y: [0, -5, 0] }}
            transition={{ duration: 1.2, repeat: Infinity, ease: 'easeInOut' }}
          >
            START
          </motion.span>
          <motion.span
            className="absolute top-0 rounded-full bg-primary/30"
            style={{ width: NODE, height: NODE }}
            animate={{ scale: [1, 1.4], opacity: [0.7, 0] }}
            transition={{ duration: 1.6, repeat: Infinity }}
          />
          <span className="absolute top-0 rounded-full border-4 border-primary/40" style={{ width: NODE + 16, height: NODE + 16, marginTop: -8 }} />
        </>
      )}
      <motion.button
        type="button"
        animate={shake}
        onPointerDown={() => feedback.tap()}
        onClick={tap}
        aria-label={`Lesson ${index + 1}: ${title} (${status})`}
        className={cn('relative grid place-items-center rounded-full transition-transform duration-75 active:translate-y-1.5 active:shadow-none', styles[status])}
        style={{ width: NODE, height: NODE }}
      >
        <span className="absolute inset-x-3 top-2 h-4 rounded-full bg-white/30" />
        {status === 'done' && <CheckIcon className="relative size-10" />}
        {status === 'current' && <StarIcon className="relative size-10" />}
        {status === 'locked' && <LockIcon className="relative size-9 opacity-90" />}
      </motion.button>
      <span
        className={cn(
          'mt-3 line-clamp-2 max-w-[150px] rounded-2xl px-3 py-0.5 text-center text-sm font-bold leading-tight',
          status === 'locked' ? 'bg-surface/70 text-muted' : 'bg-surface text-ink shadow-[0_2px_0_var(--color-line)]',
        )}
      >
        {title}
      </span>
    </li>
  )
}

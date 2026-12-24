/**
 * Progress — Route: ROUTES.progress ("/progress").
 * - English independence % as a big animated ring (useCountUp drives the ring too)
 * - XP + streak StatPills (from the store, the same numbers the Home screen shows)
 * - Subject vs English bars per glossary term (Recharts)
 * - Streak calendar for the last 4 weeks (derived from streak + lastActiveDay in the store)
 * Data: useProgress() for independence % and term scores, useChapter() for term names.
 */
import { motion, useReducedMotion } from 'framer-motion'
import { useMemo } from 'react'
import { useNavigate } from 'react-router'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { useChapter, useProgress } from '../../api/queries'
import { Button, Card, FlameIcon, Mascot, Screen, StarIcon, StatPill } from '../../components'
import { useCountUp } from '../../hooks/useCountUp'
import { cn } from '../../lib/cn'
import { t } from '../../lib/i18n'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'

/* ---------- Ring ---------- */

const RADIUS = 78
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

function IndependenceRing({ value }: { value: number }) {
  const shown = useCountUp(value, { duration: 1300 })
  const offset = CIRCUMFERENCE * (1 - Math.min(100, Math.max(0, shown)) / 100)
  return (
    <div data-testid="independence-ring" className="relative grid size-52 place-items-center">
      <svg viewBox="0 0 200 200" className="absolute inset-0 -rotate-90" aria-hidden>
        <circle cx="100" cy="100" r={RADIUS} fill="none" strokeWidth="18" className="stroke-line" />
        <circle
          cx="100"
          cy="100"
          r={RADIUS}
          fill="none"
          strokeWidth="18"
          strokeLinecap="round"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
          className="stroke-primary"
        />
      </svg>
      <div className="text-center">
        <p data-testid="independence-pct" className="font-display text-6xl font-extrabold leading-none text-primary">
          {shown}%
        </p>
        <p className="mt-1 text-base font-bold text-muted">in English</p>
      </div>
    </div>
  )
}

/* ---------- Streak calendar ---------- */

const WEEKDAYS = ['M', 'T', 'W', 'T', 'F', 'S', 'S']
const dayKey = (d: Date) => `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`

interface Cell {
  key: string
  day: number
  active: boolean
  today: boolean
  future: boolean
}

/** 28 days, Monday first, ending with the current week. Active = the `streak` days up to lastActiveDay. */
function buildCalendar(streak: number, lastActiveDay: string | null): Cell[] {
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const active = new Set<string>()
  if (lastActiveDay && streak > 0) {
    const [y, m, d] = lastActiveDay.split('-').map(Number)
    for (let i = 0; i < streak; i++) active.add(dayKey(new Date(y, m - 1, d - i)))
  }
  const mondayOffset = (today.getDay() + 6) % 7
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - mondayOffset - 21)
  return Array.from({ length: 28 }, (_, i) => {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i)
    return {
      key: dayKey(d),
      day: d.getDate(),
      active: active.has(dayKey(d)),
      today: dayKey(d) === dayKey(today),
      future: d > today,
    }
  })
}

function StreakCalendar({ streak, lastActiveDay }: { streak: number; lastActiveDay: string | null }) {
  const cells = useMemo(() => buildCalendar(streak, lastActiveDay), [streak, lastActiveDay])
  return (
    <div data-testid="streak-calendar">
      <div className="mb-1 grid grid-cols-7 gap-1 text-center text-base font-bold text-muted">
        {WEEKDAYS.map((w, i) => (
          <span key={i}>{w}</span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {cells.map((c) => (
          <div
            key={c.key}
            data-active={c.active}
            aria-label={`${c.day}${c.active ? ' – practised' : ''}`}
            className={cn(
              'grid aspect-square place-items-center rounded-xl text-base font-bold',
              c.active ? 'bg-streak text-white' : 'bg-line/60 text-muted',
              c.future && 'opacity-40',
              c.today && 'ring-4 ring-info',
            )}
          >
            {c.active ? <FlameIcon className="size-6" /> : c.day}
          </div>
        ))}
      </div>
    </div>
  )
}

/* ---------- Screen ---------- */

export function ProgressScreen() {
  const navigate = useNavigate()
  const lang = useAppStore((s) => s.language)
  const xp = useAppStore((s) => s.xp)
  const streak = useAppStore((s) => s.streak)
  const lastActiveDay = useAppStore((s) => s.lastActiveDay)
  const reduceMotion = useReducedMotion()

  const { data, isLoading, isError, refetch } = useProgress()
  const { data: chapter } = useChapter()

  const rows = useMemo(
    () =>
      (data?.terms ?? []).map((tp) => {
        const g = chapter?.glossary.find((x) => x.id === tp.term_id)
        return {
          name: (g && (g[lang] || g.en)) || tp.term_id,
          Subject: Math.round(tp.subject_score * 100),
          English: Math.round(tp.english_score * 100),
        }
      }),
    [data, chapter, lang],
  )

  const back = <Button fullWidth size="lg" onClick={() => navigate(ROUTES.home)}>{t('continue', lang)}</Button>

  if (isLoading) {
    return (
      <Screen title="Progress" onBack={() => navigate(-1)}>
        <div className="grid min-h-[60dvh] place-items-center">
          <Mascot pose="loading" />
        </div>
      </Screen>
    )
  }

  if (isError || !data) {
    return (
      <Screen
        title="Progress"
        onBack={() => navigate(-1)}
        action={<Button fullWidth size="lg" onClick={() => void refetch()}>{t('retry', lang)}</Button>}
      >
        <div className="flex min-h-[50dvh] flex-col items-center justify-center gap-3 text-center">
          <Mascot pose="sad" />
          <p className="text-lg text-muted">{t('offline', lang)}</p>
        </div>
      </Screen>
    )
  }

  const fade = (delay: number) =>
    reduceMotion
      ? {}
      : { initial: { opacity: 0, y: 20 }, animate: { opacity: 1, y: 0 }, transition: { delay, duration: 0.45 } }

  return (
    <Screen
      title="Progress"
      onBack={() => navigate(-1)}
      headerRight={
        <div className="flex items-center gap-3">
          <StatPill tone="streak" icon={<FlameIcon className="size-7" />} value={streak} label="Day streak" />
          <StatPill tone="xp" icon={<StarIcon className="size-7 text-xp" />} value={xp} label="XP" />
        </div>
      }
      action={back}
    >
      <div className="flex flex-col items-center gap-1 text-center">
        <h1 className="text-2xl font-extrabold">English independence</h1>
        <p className="mb-3 text-base text-muted">How much you can read without help</p>
        <IndependenceRing value={data.independence_pct} />
      </div>

      <motion.section {...fade(0.2)} className="mt-8">
        <h2 className="mb-1 text-xl font-extrabold">Subject vs English</h2>
        <div className="mb-2 flex gap-4 text-base font-bold">
          <span className="flex items-center gap-2 text-info-dark">
            <span className="size-4 rounded bg-info" /> Subject
          </span>
          <span className="flex items-center gap-2 text-primary-dark">
            <span className="size-4 rounded bg-primary" /> English
          </span>
        </div>
        <Card>
          <div
            data-testid="term-chart"
            role="img"
            aria-label={rows.map((r) => `${r.name}: subject ${r.Subject}%, English ${r.English}%`).join('. ')}
            style={{ height: rows.length * 52 + 24 }}
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 8, bottom: 0, left: 0 }} barGap={3}>
                <CartesianGrid horizontal={false} stroke="var(--color-line)" />
                <XAxis type="number" domain={[0, 100]} hide />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={92}
                  tickLine={false}
                  axisLine={false}
                  tick={{ fontSize: 16, fill: 'var(--color-ink)' }}
                />
                <Bar dataKey="Subject" fill="var(--color-info)" radius={6} barSize={14} />
                <Bar dataKey="English" fill="var(--color-primary)" radius={6} barSize={14} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </motion.section>

      <motion.section {...fade(0.35)} className="mt-8 pb-4">
        <h2 className="mb-2 text-xl font-extrabold">Last 4 weeks</h2>
        <Card>
          <StreakCalendar streak={streak} lastActiveDay={lastActiveDay} />
        </Card>
      </motion.section>
    </Screen>
  )
}

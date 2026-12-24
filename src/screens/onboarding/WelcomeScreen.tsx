/**
 * Welcome — Route: ROUTES.welcome ("/welcome").
 * Mascot + app name + tagline, name input (>=16px), "Start" -> ROUTES.language.
 * The name is saved with setDraftName(name); the student is created at the end of Placement.
 */
import { motion, useReducedMotion } from 'framer-motion'
import type { KeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import { Button, Mascot, Screen } from '../../components'
import { feedback } from '../../lib/feedback'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'

// The language is not chosen yet on this screen, so these two lines are fixed.
const TAGLINE = 'From your language to English textbooks'
const TAGLINE_NATIVE = 'मातृभाषा से English textbook तक'

export function WelcomeScreen() {
  const navigate = useNavigate()
  const draftName = useAppStore((s) => s.draftName)
  const setDraftName = useAppStore((s) => s.setDraftName)
  const reduceMotion = useReducedMotion()

  const canStart = draftName.trim().length > 0

  const start = () => {
    if (!canStart) return
    feedback.tap()
    setDraftName(draftName.trim())
    navigate(ROUTES.language)
  }

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') start()
  }

  // Everything fades up one after another; skipped when the phone asks for reduced motion.
  const rise = (delay: number) =>
    reduceMotion
      ? {}
      : {
          initial: { opacity: 0, y: 24 },
          animate: { opacity: 1, y: 0 },
          transition: { delay, duration: 0.5, ease: 'easeOut' as const },
        }

  return (
    <Screen
      action={
        <Button fullWidth size="lg" disabled={!canStart} onClick={start}>
          Start
        </Button>
      }
    >
      <div className="flex flex-col items-center gap-3 pt-6 text-center">
        <motion.div
          initial={reduceMotion ? false : { scale: 0.3, opacity: 0, rotate: -8 }}
          animate={{ scale: 1, opacity: 1, rotate: 0 }}
          transition={{ type: 'spring', stiffness: 180, damping: 12 }}
        >
          <Mascot pose="happy" size={170} />
        </motion.div>

        <motion.h1 {...rise(0.25)} className="text-5xl font-extrabold tracking-wide text-primary">
          SETU
        </motion.h1>

        <motion.div {...rise(0.4)} className="flex flex-col gap-1">
          <p className="text-xl font-bold text-ink">{TAGLINE}</p>
          <p className="text-base text-muted">{TAGLINE_NATIVE}</p>
        </motion.div>

        <motion.div {...rise(0.55)} className="mt-6 flex w-full flex-col gap-2 text-left">
          <label htmlFor="student-name" className="text-base font-bold text-ink">
            What is your name?
          </label>
          <input
            id="student-name"
            value={draftName}
            onChange={(e) => setDraftName(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Your name"
            maxLength={30}
            autoComplete="given-name"
            enterKeyHint="go"
            className="min-h-12 w-full rounded-chunky border-2 border-line px-4 text-lg outline-none focus:border-info"
          />
        </motion.div>
      </div>
    </Screen>
  )
}

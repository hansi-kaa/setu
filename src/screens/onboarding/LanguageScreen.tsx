/**
 * Choose language — Route: ROUTES.language ("/language").
 * One big Card per language (native script large, English name small), selected state,
 * "Continue" -> ROUTES.placement. Saves with setLanguage(lang).
 */
import { motion, useReducedMotion } from 'framer-motion'
import { useNavigate } from 'react-router'
import type { Lang } from '../../api/types'
import { Button, Card, CheckIcon, Screen } from '../../components'
import { cn } from '../../lib/cn'
import { LANGUAGES, t } from '../../lib/i18n'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'

// Not in i18n.ts yet (Member 1 owns that file), so kept here.
const TITLE: Record<Lang, string> = {
  hi: 'अपनी भाषा चुनें',
  mr: 'तुमची भाषा निवडा',
  as: 'আপোনাৰ ভাষা বাছক',
}
const SUBTITLE = 'Which language do you study in?'

export function LanguageScreen() {
  const navigate = useNavigate()
  const language = useAppStore((s) => s.language)
  const setLanguage = useAppStore((s) => s.setLanguage)
  const draftName = useAppStore((s) => s.draftName)
  const reduceMotion = useReducedMotion()

  const langs = Object.keys(LANGUAGES) as Lang[]
  const name = draftName.trim()

  return (
    <Screen
      title="Choose language"
      onBack={() => navigate(ROUTES.welcome)}
      action={
        <Button fullWidth size="lg" onClick={() => navigate(ROUTES.placement)}>
          {t('continue', language)}
        </Button>
      }
    >
      <h1 lang={language} className="mb-1 text-3xl font-extrabold text-ink">
        {name ? `${name}, ` : ''}
        {TITLE[language]}
      </h1>
      <p className="mb-6 text-base text-muted">{SUBTITLE}</p>

      <div role="radiogroup" aria-label={SUBTITLE} className="flex flex-col gap-4">
        {langs.map((l, i) => {
          const selected = language === l
          return (
            <motion.div
              key={l}
              initial={reduceMotion ? false : { opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.08 * i, duration: 0.4, ease: 'easeOut' }}
            >
              <Card
                state={selected ? 'selected' : 'default'}
                onClick={() => setLanguage(l)}
                ariaLabel={`${LANGUAGES[l].english} ${LANGUAGES[l].native}`}
                className="min-h-24 py-5"
              >
                <span className="flex items-center justify-between gap-3">
                  <span className="flex flex-col">
                    <span lang={l} className="text-3xl font-extrabold leading-tight">
                      {LANGUAGES[l].native}
                    </span>
                    <span className="text-base text-muted">{LANGUAGES[l].english}</span>
                  </span>
                  <span
                    className={cn(
                      'grid size-9 shrink-0 place-items-center rounded-full border-2',
                      selected ? 'border-info bg-info text-white' : 'border-line text-transparent',
                    )}
                  >
                    <CheckIcon className="size-5" />
                  </span>
                </span>
              </Card>
            </motion.div>
          )
        })}
      </div>
    </Screen>
  )
}

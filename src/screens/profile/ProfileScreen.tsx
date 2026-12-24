/**
 * Profile + settings (optional screen) — Route: ROUTES.profile ("/profile").
 * Name + student code (for the teacher), language switch, sound on/off,
 * "Reset demo data" behind a confirm BottomSheet.
 */
import { useState } from 'react'
import { useNavigate } from 'react-router'
import type { Lang } from '../../api/types'
import { resetMock } from '../../api/mock'
import { BottomSheet, Button, Card, CheckIcon, Screen } from '../../components'
import { cn } from '../../lib/cn'
import { LANGUAGES } from '../../lib/i18n'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'

export function ProfileScreen() {
  const navigate = useNavigate()
  const student = useAppStore((s) => s.student)
  const language = useAppStore((s) => s.language)
  const setLanguage = useAppStore((s) => s.setLanguage)
  const soundOn = useAppStore((s) => s.soundOn)
  const toggleSound = useAppStore((s) => s.toggleSound)
  const reset = useAppStore((s) => s.reset)
  const [confirming, setConfirming] = useState(false)

  const doReset = () => {
    resetMock()
    reset()
    // Full reload clears cached queries too; the app then sends a new student to Welcome.
    location.href = ROUTES.welcome
  }

  return (
    <Screen title="Profile" onBack={() => navigate(-1)}>
      <div className="flex flex-col gap-6">
        <Card>
          <p className="text-2xl font-extrabold">{student?.name ?? '—'}</p>
          <p className="text-base text-muted">
            Class 11 · Code: <span className="font-extrabold text-ink">{student?.code ?? '—'}</span>
          </p>
        </Card>

        <section>
          <h2 className="mb-2 text-xl font-extrabold">Language</h2>
          <div role="radiogroup" aria-label="Language" className="flex flex-col gap-3">
            {(Object.keys(LANGUAGES) as Lang[]).map((l) => (
              <Card key={l} state={language === l ? 'selected' : 'default'} onClick={() => setLanguage(l)}>
                <span className="flex items-center justify-between">
                  <span>
                    <span lang={l} className="text-xl font-extrabold">{LANGUAGES[l].native}</span>
                    <span className="ml-2 text-base text-muted">{LANGUAGES[l].english}</span>
                  </span>
                  {language === l && <CheckIcon className="size-6" />}
                </span>
              </Card>
            ))}
          </div>
        </section>

        <section>
          <h2 className="mb-2 text-xl font-extrabold">Sound</h2>
          <Card onClick={toggleSound} ariaLabel={`Sound ${soundOn ? 'on' : 'off'}`}>
            <span className="flex items-center justify-between">
              <span className="text-lg font-bold">{soundOn ? 'Sound on' : 'Sound off'}</span>
              <span
                aria-hidden
                className={cn('flex h-8 w-14 items-center rounded-full p-1 transition-colors', soundOn ? 'bg-primary' : 'bg-locked')}
              >
                <span className={cn('size-6 rounded-full bg-white transition-transform', soundOn && 'translate-x-6')} />
              </span>
            </span>
          </Card>
        </section>

        <Button variant="danger" fullWidth onClick={() => setConfirming(true)}>
          Reset demo data
        </Button>
      </div>

      <BottomSheet
        open={confirming}
        tone="neutral"
        title="Reset everything?"
        onClose={() => setConfirming(false)}
        actionLabel="Yes, reset"
        onAction={doReset}
      >
        <p className="mb-3">Your student, XP, streak and scores will be deleted from this phone.</p>
        <Button variant="ghost" fullWidth onClick={() => setConfirming(false)}>
          Cancel
        </Button>
      </BottomSheet>
    </Screen>
  )
}

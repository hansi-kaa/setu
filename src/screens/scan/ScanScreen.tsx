/**
 * Scan — photograph any English textbook page, crop it, and read it at your own level.
 * Camera via <input type="file" capture>, crop + shrink on the phone, POST /scan, open in the reader.
 */
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { useScan } from '../../api/queries'
import { ApiError } from '../../api/real'
import { Button, LoadingDots, Mascot, Screen } from '../../components'
import { useOnline } from '../../hooks/useOnline'
import { feedback } from '../../lib/feedback'
import { t } from '../../lib/i18n'
import { cropImage } from '../../lib/image'
import type { CropRect } from '../../lib/image'
import type { Lang } from '../../api/types'
import { ROUTES } from '../../routes'
import { useAppStore } from '../../store/useAppStore'
import { useScanStore } from '../../store/useScanStore'
import { CropBox } from './CropBox'

const FULL: CropRect = { x: 0.05, y: 0.05, w: 0.9, h: 0.9 }

export function ScanScreen() {
  const navigate = useNavigate()
  const lang = useAppStore((s) => s.language)
  const studentId = useAppStore((s) => s.student?.id)
  const setResult = useScanStore((s) => s.setResult)
  const online = useOnline()
  const scan = useScan()

  const cameraInput = useRef<HTMLInputElement>(null)
  const galleryInput = useRef<HTMLInputElement>(null)
  const imgRef = useRef<HTMLImageElement>(null)
  const [photo, setPhoto] = useState<string | null>(null)
  const [rect, setRect] = useState<CropRect>(FULL)
  const [file, setFile] = useState<File | null>(null)
  const [problem, setProblem] = useState<string | null>(null)

  useEffect(() => () => void (photo && URL.revokeObjectURL(photo)), [photo])

  const onFile = (input: HTMLInputElement) => {
    const f = input.files?.[0]
    input.value = '' // so picking the same photo again (Retake) still fires onChange
    if (!f) return
    setPhoto(URL.createObjectURL(f))
    setFile(f)
    setRect(FULL)
    setProblem(null)
    scan.reset()
  }

  const fail = (msg: string) => {
    feedback.wrong()
    setProblem(msg)
  }

  const send = async () => {
    const img = imgRef.current
    if (!img || !studentId || !file) return
    setProblem(null)
    let blob: Blob = file
    try {
      if (!img.complete || img.naturalWidth === 0) await img.decode()
      blob = await cropImage(img, rect)
    } catch {
      // Cropping can fail on some phones (huge photos, odd formats): send the whole photo instead.
      if (file.size > 8 * 1024 * 1024) return fail(t('scanBadPhoto', lang))
    }
    scan.mutate(
      { image: blob, studentId, lang },
      {
        onSuccess: (res) => {
          // The server sends a sample page when it could not read the photo: say so instead of showing the sample.
          if (res.mock && res.warning?.includes('did not answer')) return fail(t('scanServiceDown', lang))
          if (res.mock && res.warning && !res.warning.includes('Live scan is off')) return fail(t('scanFailed', lang))
          if (res.sentences.length === 0) return fail(t('scanFailed', lang))
          feedback.correct()
          setResult(res.sentences, URL.createObjectURL(blob))
          navigate(ROUTES.scanResult)
        },
        onError: (e) => {
          const status = e instanceof ApiError ? e.status : 0
          if (status === 429) return fail(t('scanBusy', lang))
          if (status === 413 || status === 415) return fail(t('scanBadPhoto', lang))
          if (e instanceof DOMException && (e.name === 'TimeoutError' || e.name === 'AbortError')) return fail(t('scanSlow', lang))
          if (status === 0) return fail(t('scanSlow', lang))
          fail(t('scanFailed', lang))
        },
      },
    )
  }

  const inputs = (
    <>
      <input ref={cameraInput} type="file" accept="image/*" capture="environment" hidden onChange={(e) => onFile(e.target)} />
      <input ref={galleryInput} type="file" accept="image/*" hidden onChange={(e) => onFile(e.target)} />
    </>
  )

  if (scan.isPending) {
    return (
      <Screen title={t('scanTitle', lang)}>
        <div className="flex min-h-[60dvh] flex-col items-center justify-center gap-4">
          <Mascot pose="loading" size={140} />
          <LoadingDots label={t('reading', lang)} />
          <ScanWait lang={lang} />
        </div>
      </Screen>
    )
  }

  if (!photo) {
    return (
      <Screen
        title={t('scanTitle', lang)}
        nav
        action={
          <Button fullWidth size="lg" disabled={!online} onClick={() => cameraInput.current?.click()}>
            {online ? t('openCamera', lang) : t('needsInternet', lang)}
          </Button>
        }
      >
        {inputs}
        <div className="flex flex-col items-center gap-5 pt-6 text-center">
          <Mascot pose="happy" size={130} />
          <p className="text-lg font-bold">Take a photo of any English page from your textbook.</p>
          <p className="text-base text-muted">SETU turns it into all 6 levels, sentence by sentence. Use − and + to pick yours.</p>
          <Button variant="ghost" onClick={() => galleryInput.current?.click()}>
            Choose from gallery
          </Button>
        </div>
      </Screen>
    )
  }

  return (
    <Screen
      title={t('scanTitle', lang)}
      onBack={() => setPhoto(null)}
      action={
        <div className="flex gap-3">
          <Button variant="secondary" className="flex-1" onClick={() => cameraInput.current?.click()}>
            Retake
          </Button>
          <Button className="flex-[2]" disabled={!online} onClick={send}>
            {t('useThisPart', lang)}
          </Button>
        </div>
      }
    >
      {inputs}
      <p className="mb-3 text-base text-muted">Drag the corners around the paragraph you want to read.</p>
      <CropBox src={photo} rect={rect} onChange={setRect} imgRef={imgRef} />
      {problem && (
        <div className="mt-3 flex flex-col items-center gap-2 text-center">
          <p role="alert" className="font-bold text-danger">{problem}</p>
          <Button variant="secondary" disabled={!online} onClick={send}>
            {t('retry', lang)}
          </Button>
        </div>
      )}
    </Screen>
  )
}

/** Slow scans look like a crash: say how long it can take and count the seconds. */
function ScanWait({ lang }: { lang: Lang }) {
  const [secs, setSecs] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setSecs((n) => n + 1), 1000)
    return () => clearInterval(id)
  }, [])
  return (
    <div data-testid="scan-wait" className="max-w-xs text-center">
      <p className="text-base text-muted">{t('scanWait', lang)}</p>
      {secs >= 5 && <p className="pt-1 text-sm tabular-nums text-muted">{secs}s</p>}
    </div>
  )
}

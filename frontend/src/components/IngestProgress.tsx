import { useEffect, useState } from 'react'

// The ingest request is one blocking call with no progress events, so the stage text is a
// best guess from elapsed time (measured: ~30 s for a 30-file repo, +~90 s on a cold server).
const STAGES: { untilSeconds: number; text: string }[] = [
  { untilSeconds: 4, text: 'Downloading the repo from GitHub…' },
  { untilSeconds: 10, text: 'Reading files and splitting code into functions and classes…' },
  { untilSeconds: 45, text: 'Building the search index (embedding every chunk)…' },
  {
    untilSeconds: Infinity,
    text: 'Still working: large repos take longer. The first ingest after a server start also downloads the embedding model.',
  },
]

export function IngestProgress() {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const started = Date.now()
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [])

  const stage = STAGES.find((s) => seconds < s.untilSeconds) ?? STAGES[STAGES.length - 1]
  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`

  return (
    <div className="rounded-lg border border-accent/20 bg-accent/10 p-4" role="status" aria-live="polite">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium text-accent-ink">Indexing the repo</span>
        <span className="font-mono text-accent-soft tabular-nums">{clock}</span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-accent/15">
        <div className="h-full w-1/3 animate-[progress_1.4s_ease-in-out_infinite] rounded-full bg-accent" />
      </div>
      <p className="mt-3 text-sm text-accent-ink">{stage.text}</p>
    </div>
  )
}

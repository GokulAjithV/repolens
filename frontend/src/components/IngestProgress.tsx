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
    <div className="rounded-lg border border-indigo-100 bg-indigo-50/60 p-4" role="status" aria-live="polite">
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium text-indigo-900">Indexing the repo</span>
        <span className="font-mono text-indigo-700 tabular-nums">{clock}</span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-indigo-100">
        <div className="h-full w-1/3 animate-[progress_1.4s_ease-in-out_infinite] rounded-full bg-indigo-500" />
      </div>
      <p className="mt-3 text-sm text-indigo-800">{stage.text}</p>
    </div>
  )
}

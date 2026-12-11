import { useEffect, useState } from 'react'
import type { Tour } from '../api'

const SLOW_TOUR_MS = 10_000

interface Props {
  tour: Tour | null
  loading: boolean
  onAsk: (question: string) => void
}

export function TourCard({ tour, loading, onAsk }: Props) {
  if (loading) return <TourSkeleton />
  if (!tour) return null

  return (
    <article className="space-y-5">
      <div>
        <h2 className="text-xs font-semibold uppercase tracking-wide text-zinc-500">Tour</h2>
        {tour.summary ? (
          <p className="mt-2 text-sm leading-relaxed text-zinc-800">{tour.summary}</p>
        ) : (
          <p className="mt-2 text-sm text-zinc-500">
            The AI summary isn't available right now. The facts below come straight from the code.
          </p>
        )}
      </div>

      <div className="flex flex-wrap gap-2 text-xs">
        {tour.entry_point && (
          <Fact label="Start reading at" value={tour.entry_point} mono />
        )}
        <Fact label="HTTP endpoints" value={String(tour.endpoint_count)} />
      </div>

      {tour.main_modules.length > 0 && (
        <Section title="Main modules">
          <ul className="space-y-1.5">
            {tour.main_modules.map((module) => (
              <li key={module.path} className="text-sm">
                <span className="font-mono text-[13px] text-indigo-700">{module.path}</span>
                {module.description && <span className="text-zinc-600"> — {module.description}</span>}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {tour.key_dependencies.length > 0 && (
        <Section title="Key dependencies">
          <div className="flex flex-wrap gap-1.5">
            {tour.key_dependencies.map((name) => (
              <span key={name} className="rounded-md bg-zinc-100 px-2 py-0.5 font-mono text-xs text-zinc-700">
                {name}
              </span>
            ))}
          </div>
        </Section>
      )}

      <Section title="Try asking">
        <div className="flex flex-col items-start gap-2">
          {tour.suggested_questions.map((question) => (
            <button
              key={question}
              type="button"
              onClick={() => onAsk(question)}
              className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-left text-sm text-indigo-800 hover:border-indigo-300 hover:bg-indigo-100"
            >
              {question}
            </button>
          ))}
        </div>
      </Section>
    </article>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-zinc-500">{title}</h3>
      {children}
    </section>
  )
}

function Fact({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <span className="rounded-md border border-zinc-200 px-2 py-1 text-zinc-600">
      {label}: <span className={`font-medium text-zinc-900 ${mono ? 'font-mono' : ''}`}>{value}</span>
    </span>
  )
}

function TourSkeleton() {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), SLOW_TOUR_MS)
    return () => window.clearTimeout(timer)
  }, [])

  return (
    <div className="space-y-3" role="status" aria-live="polite">
      <p className="text-sm text-zinc-500">
        {slow
          ? 'Still writing the tour: the AI model is busy, so this can take up to a minute. You can start asking questions now.'
          : 'Writing a quick tour of the repo…'}
      </p>
      <div className="h-3 w-full animate-pulse rounded bg-zinc-200" />
      <div className="h-3 w-11/12 animate-pulse rounded bg-zinc-200" />
      <div className="h-3 w-4/6 animate-pulse rounded bg-zinc-200" />
      <div className="flex gap-2 pt-2">
        <div className="h-7 w-40 animate-pulse rounded-lg bg-zinc-100" />
        <div className="h-7 w-32 animate-pulse rounded-lg bg-zinc-100" />
      </div>
    </div>
  )
}

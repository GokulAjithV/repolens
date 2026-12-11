import { useState, type FormEvent } from 'react'
import { repoSlug, type IngestStats } from '../api'
import { IngestProgress } from './IngestProgress'

const EXAMPLE_URL = 'https://github.com/GokulAjithV/crease-brain'

interface Props {
  repo: IngestStats | null
  ingesting: boolean
  onIngest: (repoUrl: string) => void
}

export function RepoPanel({ repo, ingesting, onIngest }: Props) {
  const [url, setUrl] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    if (url.trim() && !ingesting) onIngest(url.trim())
  }

  return (
    <div className="space-y-4">
      <form onSubmit={submit} className="space-y-2">
        <label htmlFor="repo-url" className="text-sm font-medium text-body">
          Public GitHub repo
        </label>
        <div className="flex gap-2">
          <input
            id="repo-url"
            type="url"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="https://github.com/owner/repo"
            disabled={ingesting}
            className="min-w-0 flex-1 rounded-lg border border-line-strong bg-canvas px-3 py-2 text-ink text-sm shadow-sm outline-none placeholder:text-faint focus:border-accent focus:ring-2 focus:ring-accent/25 disabled:bg-white/5"
          />
          <button
            type="submit"
            disabled={!url.trim() || ingesting}
            className="rounded-lg bg-gradient-to-b from-accent to-accent-strong px-4 py-2 text-sm font-medium text-white shadow-lg shadow-accent/25 transition hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:from-white/10 disabled:to-white/10 disabled:text-faint disabled:shadow-none disabled:brightness-100"
          >
            {ingesting ? 'Indexing…' : 'Ingest'}
          </button>
        </div>
        {!ingesting && !repo && (
          <button
            type="button"
            onClick={() => setUrl(EXAMPLE_URL)}
            className="text-xs text-muted hover:text-accent-ink"
          >
            Try an example: <span className="font-mono">GokulAjithV/crease-brain</span>
          </button>
        )}
      </form>

      {ingesting && <IngestProgress />}

      {repo && !ingesting && <RepoStats repo={repo} />}
    </div>
  )
}

function RepoStats({ repo }: { repo: IngestStats }) {
  const slug = repoSlug(repo.repo_id)
  const stats = [
    { label: 'files', value: repo.files },
    { label: 'chunks', value: repo.chunks },
    { label: 'endpoints', value: repo.endpoints },
    { label: 'dependencies', value: repo.dependencies },
  ]
  return (
    <div className="rounded-xl border border-line bg-white/[0.02] p-4">
      <div className="flex items-baseline justify-between gap-2">
        <a
          href={`https://github.com/${slug}`}
          target="_blank"
          rel="noreferrer"
          className="truncate font-mono text-sm font-medium text-ink hover:text-accent-ink"
        >
          {slug} ↗
        </a>
        <span className="shrink-0 text-xs text-muted">indexed in {Math.round(repo.seconds)} s</span>
      </div>
      <dl className="mt-3 grid grid-cols-4 gap-2 text-center">
        {stats.map((stat) => (
          <div key={stat.label} className="rounded-lg border border-line/70 bg-canvas/60 py-2">
            <dt className="text-[11px] text-muted">{stat.label}</dt>
            <dd className="text-base font-semibold tabular-nums">{stat.value}</dd>
          </div>
        ))}
      </dl>
      {repo.skipped > 0 && (
        <p className="mt-2 text-xs text-muted">
          {repo.skipped} files skipped (binary, too large, or secrets).
        </p>
      )}
    </div>
  )
}

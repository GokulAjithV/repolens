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
        <label htmlFor="repo-url" className="text-sm font-medium text-zinc-700">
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
            className="min-w-0 flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm shadow-sm outline-none placeholder:text-zinc-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 disabled:bg-zinc-100"
          />
          <button
            type="submit"
            disabled={!url.trim() || ingesting}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:cursor-not-allowed disabled:bg-zinc-300"
          >
            {ingesting ? 'Indexing…' : 'Ingest'}
          </button>
        </div>
        {!ingesting && !repo && (
          <button
            type="button"
            onClick={() => setUrl(EXAMPLE_URL)}
            className="text-xs text-zinc-500 hover:text-indigo-600"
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
    <div className="rounded-lg border border-zinc-200 p-4">
      <div className="flex items-baseline justify-between gap-2">
        <a
          href={`https://github.com/${slug}`}
          target="_blank"
          rel="noreferrer"
          className="truncate font-mono text-sm font-medium text-zinc-900 hover:text-indigo-600"
        >
          {slug} ↗
        </a>
        <span className="shrink-0 text-xs text-zinc-500">indexed in {Math.round(repo.seconds)} s</span>
      </div>
      <dl className="mt-3 grid grid-cols-4 gap-2 text-center">
        {stats.map((stat) => (
          <div key={stat.label} className="rounded-md bg-zinc-50 py-2">
            <dt className="text-[11px] text-zinc-500">{stat.label}</dt>
            <dd className="text-base font-semibold tabular-nums">{stat.value}</dd>
          </div>
        ))}
      </dl>
      {repo.skipped > 0 && (
        <p className="mt-2 text-xs text-zinc-500">
          {repo.skipped} files skipped (binary, too large, or secrets).
        </p>
      )}
    </div>
  )
}

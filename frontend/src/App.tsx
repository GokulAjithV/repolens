import { useEffect, useRef, useState } from 'react'
import { checkHealth, getTour, ingestRepo, messageOf, type IngestStats, type Tour } from './api'
import { RepoPanel } from './components/RepoPanel'
import { TourCard } from './components/TourCard'
import { useToast } from './toast'

function App() {
  const showToast = useToast()
  const [repo, setRepo] = useState<IngestStats | null>(null)
  const [ingesting, setIngesting] = useState(false)
  const [tour, setTour] = useState<Tour | null>(null)
  const [tourLoading, setTourLoading] = useState(false)
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null)
  const currentRepoId = useRef<string | null>(null) // ignores a late tour for an older repo

  // Tell the user right away if the backend is down, instead of failing on the first click.
  useEffect(() => {
    checkHealth().catch((error: unknown) => showToast(messageOf(error)))
  }, [showToast])

  async function handleIngest(repoUrl: string) {
    setIngesting(true)
    setRepo(null)
    setTour(null)
    currentRepoId.current = null
    try {
      const stats = await ingestRepo(repoUrl)
      currentRepoId.current = stats.repo_id
      setRepo(stats)
      showToast(`Indexed ${stats.files} files in ${Math.round(stats.seconds)} s. Ask away!`, 'info')
      void loadTour(stats.repo_id)
    } catch (error) {
      showToast(messageOf(error))
    } finally {
      setIngesting(false)
    }
  }

  async function loadTour(repoId: string) {
    setTourLoading(true)
    try {
      const result = await getTour(repoId)
      if (currentRepoId.current === repoId) setTour(result)
    } catch (error) {
      showToast(`Couldn't load the tour: ${messageOf(error)}`)
    } finally {
      setTourLoading(false)
    }
  }

  return (
    <div className="flex h-full flex-col">
      <header className="border-b border-zinc-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-baseline gap-3 px-6 py-4">
          <h1 className="text-lg font-semibold tracking-tight">RepoLens</h1>
          <p className="text-sm text-zinc-500">
            Ask a GitHub repo anything. Every answer cites the exact files and lines.
          </p>
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-6 p-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:overflow-hidden">
        <section className="space-y-6 overflow-y-auto rounded-xl border border-zinc-200 bg-white p-5">
          <RepoPanel repo={repo} ingesting={ingesting} onIngest={handleIngest} />
          <TourCard tour={tour} loading={tourLoading} onAsk={setPendingQuestion} />
        </section>
        <section className="rounded-xl border border-zinc-200 bg-white p-5">
          <p className="text-sm text-zinc-500">Chat (step 3)</p>
          {pendingQuestion && <p className="mt-2 text-sm">Will ask: {pendingQuestion}</p>}
        </section>
      </main>
    </div>
  )
}

export default App

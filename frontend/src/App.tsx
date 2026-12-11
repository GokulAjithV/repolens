import { useEffect } from 'react'
import { checkHealth } from './api'
import { useToast } from './toast'

function App() {
  const showToast = useToast()

  // Tell the user right away if the backend is down, instead of failing on the first click.
  useEffect(() => {
    checkHealth().catch((error: Error) => showToast(error.message))
  }, [showToast])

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
        <section className="rounded-xl border border-zinc-200 bg-white p-5">
          <p className="text-sm text-zinc-500">Repo panel (step 2)</p>
        </section>
        <section className="rounded-xl border border-zinc-200 bg-white p-5">
          <p className="text-sm text-zinc-500">Chat (step 3)</p>
        </section>
      </main>
    </div>
  )
}

export default App

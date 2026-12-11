import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { lineRange, type Answer, type Route } from '../api'
import { AnswerText } from './AnswerText'

export type ChatMessage =
  | { id: number; role: 'user'; text: string; failed?: boolean }
  | { id: number; role: 'assistant'; answer: Answer }

const MAX_QUESTION_CHARS = 2000 // same limit as the backend (MAX_QUESTION_CHARS)
const SLOW_ANSWER_MS = 10_000
const SOURCES_SHOWN = 8 // longer lists (e.g. 43 endpoints) start collapsed

const ROUTE_LABELS: Record<Route, { text: string; title: string }> = {
  search: { text: 'Code search', title: 'Answered from the most relevant code chunks' },
  endpoints: { text: 'Repo map · endpoints', title: 'Answered from the endpoint list built at ingest' },
  dependencies: { text: 'Repo map · dependencies', title: 'Answered from the dependency files' },
  structure: { text: 'Repo map · structure', title: 'Answered from the file tree and README' },
}

interface Props {
  repoName: string | null // null until a repo is ingested
  messages: ChatMessage[]
  asking: boolean
  onAsk: (question: string) => void
}

export function ChatPanel({ repoName, messages, asking, onAsk }: Props) {
  const [draft, setDraft] = useState('')
  const endRef = useRef<HTMLDivElement>(null)
  const canAsk = repoName !== null && !asking

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, asking])

  function send(event?: FormEvent) {
    event?.preventDefault()
    const question = draft.trim()
    if (!question || !canAsk) return
    onAsk(question)
    setDraft('')
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) send(event)
  }

  return (
    <div className="flex h-full min-h-[28rem] flex-col">
      <div className="flex-1 space-y-5 overflow-y-auto pr-1">
        {messages.length === 0 && <EmptyState repoName={repoName} />}
        {messages.map((message) =>
          message.role === 'user' ? (
            <UserBubble key={message.id} text={message.text} failed={message.failed} onRetry={canAsk ? onAsk : undefined} />
          ) : (
            <AssistantBubble key={message.id} answer={message.answer} />
          ),
        )}
        {asking && <Thinking />}
        {messages.length > 0 && <div ref={endRef} />}
      </div>

      <form onSubmit={send} className="mt-4 border-t border-line pt-4">
        {/* One box for the question and the Send button: shared border and focus ring. */}
        <div className="flex items-end gap-2 rounded-xl border border-line-strong bg-canvas p-2 shadow-sm transition focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/25 has-[textarea:disabled]:bg-white/[0.03]">
          <textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
            rows={2}
            maxLength={MAX_QUESTION_CHARS}
            disabled={repoName === null}
            placeholder={repoName ? `Ask about ${repoName}…` : 'Ingest a repo first'}
            aria-label="Question"
            className="min-w-0 flex-1 resize-none bg-transparent px-2 py-1 text-sm leading-6 text-ink outline-none placeholder:text-faint disabled:cursor-not-allowed"
          />
          <button
            type="submit"
            disabled={!draft.trim() || !canAsk}
            className="h-9 shrink-0 rounded-lg bg-gradient-to-b from-accent to-accent-strong px-4 text-sm font-medium text-white shadow-lg shadow-accent/25 transition hover:brightness-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:from-white/10 disabled:to-white/10 disabled:text-faint disabled:shadow-none disabled:brightness-100"
          >
            Send
          </button>
        </div>
        {repoName && (
          <p className="mt-1.5 px-1 text-right text-[11px] text-faint">Enter to send · Shift+Enter for a new line</p>
        )}
      </form>
    </div>
  )
}

function EmptyState({ repoName }: { repoName: string | null }) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 py-16 text-center">
      <p className="text-sm font-medium text-body">
        {repoName ? `Ask anything about ${repoName}` : 'No repo yet'}
      </p>
      <p className="mt-1 max-w-sm text-sm text-muted">
        {repoName
          ? 'Every answer links to the exact files and lines it used. Try a suggested question from the tour.'
          : 'Paste a public GitHub URL to index it, then ask questions here.'}
      </p>
    </div>
  )
}

function UserBubble({ text, failed, onRetry }: { text: string; failed?: boolean; onRetry?: (q: string) => void }) {
  return (
    <div className="flex flex-col items-end">
      <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-gradient-to-br from-accent to-accent-strong px-4 py-2 text-sm text-white shadow-lg shadow-accent/20">
        {text}
      </div>
      {failed && (
        <p className="mt-1 text-xs text-red-400">
          Not answered.{' '}
          {onRetry && (
            <button type="button" onClick={() => onRetry(text)} className="font-medium underline">
              Retry
            </button>
          )}
        </p>
      )}
    </div>
  )
}

function AssistantBubble({ answer }: { answer: Answer }) {
  const label = ROUTE_LABELS[answer.route]
  const [showAll, setShowAll] = useState(false)
  const hidden = answer.citations.length - SOURCES_SHOWN
  const shown = showAll || hidden <= 0 ? answer.citations : answer.citations.slice(0, SOURCES_SHOWN)
  return (
    <div className="max-w-[95%] space-y-3">
      <div className="flex items-center gap-2">
        <span className="text-xs font-semibold text-body">RepoLens</span>
        <span
          title={label.title}
          className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${
            answer.route === 'search' ? 'border-accent/40 bg-accent/10 text-accent-ink' : 'border-line-strong text-muted'
          }`}
        >
          {label.text}
        </span>
      </div>
      <AnswerText text={answer.text} citations={answer.citations} />
      {answer.citations.length > 0 && (
        <div className="rounded-lg border border-line bg-white/[0.03] p-3">
          <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted">
            Sources ({answer.citations.length})
          </p>
          <ol className="space-y-1">
            {shown.map((citation) => (
              <li key={citation.n} className="flex gap-2 text-xs">
                <span className="w-5 shrink-0 text-right font-semibold text-accent-soft">[{citation.n}]</span>
                <a
                  href={citation.url}
                  target="_blank"
                  rel="noreferrer"
                  className="min-w-0 truncate font-mono text-body hover:text-accent-ink hover:underline"
                >
                  {citation.file_path}
                  {lineRange(citation)}
                  {citation.symbol && <span className="text-faint"> · {citation.symbol}</span>} ↗
                </a>
              </li>
            ))}
          </ol>
          {hidden > 0 && (
            <button
              type="button"
              onClick={() => setShowAll((value) => !value)}
              className="mt-2 text-xs font-medium text-accent-soft hover:text-accent-ink"
            >
              {showAll ? 'Show fewer' : `Show all ${answer.citations.length} sources`}
            </button>
          )}
        </div>
      )}
    </div>
  )
}

function Thinking() {
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), SLOW_ANSWER_MS)
    return () => window.clearTimeout(timer)
  }, [])

  return (
    <div className="flex items-center gap-2 text-sm text-muted" role="status" aria-live="polite">
      <span className="flex gap-1">
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-faint [animation-delay:-0.3s]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-faint [animation-delay:-0.15s]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-faint" />
      </span>
      {slow ? 'Still working: the AI model is busy, switching to the backup model can take up to a minute…' : 'Reading the code and writing an answer…'}
    </div>
  )
}

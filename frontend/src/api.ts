// The only place the frontend talks to the backend.
// Every failure becomes an ApiError with a message that can be shown to the user as is.

export interface IngestStats {
  repo_id: string
  files: number
  chunks: number
  skipped: number
  endpoints: number
  dependencies: number
  seconds: number
}

export interface Citation {
  n: number
  file_path: string
  start_line: number | null // null when the source is a whole file
  end_line: number | null
  symbol: string | null
  url: string
}

export type Route = 'search' | 'endpoints' | 'dependencies' | 'structure'

export interface Answer {
  text: string
  citations: Citation[]
  route: Route
}

export interface TourModule {
  path: string
  description: string
}

export interface Tour {
  summary: string // "" when the LLM was not available (fallback tour)
  main_modules: TourModule[]
  entry_point: string | null
  endpoint_count: number
  key_dependencies: string[]
  suggested_questions: string[]
}

export class ApiError extends Error {
  readonly code: string
  readonly status: number

  constructor(message: string, code: string, status: number) {
    super(message)
    this.code = code
    this.status = status
  }
}

// Empty = same origin (Vite proxy in dev, nginx in Docker).
const BASE_URL: string = import.meta.env.VITE_API_URL ?? ''

const TIMEOUT_MS = {
  health: 5_000,
  ingest: 5 * 60_000, // first ingest after a server start also downloads the embedding model
  // 120 s: when the main Gemini model is busy (503), the backend's fallback to the backup model
  // can take over a minute.
  tour: 120_000,
  chat: 120_000,
}

const UNREACHABLE = "Can't reach the RepoLens server. Is the backend running?"

export function checkHealth(): Promise<{ status: string }> {
  return request('/health', { method: 'GET' }, TIMEOUT_MS.health)
}

export function ingestRepo(repoUrl: string): Promise<IngestStats> {
  return request('/api/ingest', jsonPost({ repo_url: repoUrl }), TIMEOUT_MS.ingest)
}

export function getTour(repoId: string): Promise<Tour> {
  const path = `/api/repos/${encodeURIComponent(repoId)}/tour`
  return request(path, { method: 'GET' }, TIMEOUT_MS.tour)
}

export function askQuestion(repoId: string, question: string): Promise<Answer> {
  return request('/api/chat', jsonPost({ repo_id: repoId, question }), TIMEOUT_MS.chat)
}

function jsonPost(body: object): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
}

async function request<T>(path: string, init: RequestInit, timeoutMs: number): Promise<T> {
  let response: Response
  try {
    response = await fetch(BASE_URL + path, { ...init, signal: AbortSignal.timeout(timeoutMs) })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'TimeoutError') {
      throw new ApiError('The server took too long to answer. Please try again.', 'timeout', 0)
    }
    throw new ApiError(UNREACHABLE, 'network', 0)
  }

  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    throw errorFrom(response.status, body)
  }
  if (body === null) {
    throw new ApiError('The server sent a reply that could not be read.', 'bad_response', response.status)
  }
  return body as T
}

function errorFrom(status: number, body: unknown): ApiError {
  // Our backend always answers errors as {"error": "<code>", "message": "<text>"}.
  if (isErrorBody(body)) {
    return new ApiError(body.message, body.error, status)
  }
  // No JSON body: the dev proxy or nginx answered because the backend is down.
  if (status === 502 || status === 503 || status === 504 || status === 500) {
    return new ApiError(UNREACHABLE, 'unreachable', status)
  }
  return new ApiError(`The server returned an error (${status}).`, 'http_error', status)
}

function isErrorBody(body: unknown): body is { error: string; message: string } {
  return (
    typeof body === 'object' &&
    body !== null &&
    typeof (body as { message?: unknown }).message === 'string' &&
    typeof (body as { error?: unknown }).error === 'string'
  )
}

// ---------- small helpers for the UI ----------

export function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.'
}

// "owner__repo" -> "owner/repo"
export function repoSlug(repoId: string): string {
  return repoId.replace('__', '/')
}

// ":10-20", ":10" or "" (whole file)
export function lineRange(citation: Citation): string {
  if (citation.start_line === null) return ''
  if (citation.end_line === null || citation.end_line === citation.start_line) return `:${citation.start_line}`
  return `:${citation.start_line}-${citation.end_line}`
}

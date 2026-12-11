import { useCallback, useRef, useState, type ReactNode } from 'react'
import { ToastContext, type Toast, type ToastKind } from '../toast'

const VISIBLE_MS: Record<ToastKind, number> = { error: 8_000, info: 5_000 }

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(1)

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const show = useCallback(
    (message: string, kind: ToastKind = 'error') => {
      const id = nextId.current++
      setToasts((current) => {
        if (current.some((toast) => toast.message === message)) {
          return current // already on screen (e.g. React StrictMode runs effects twice in dev)
        }
        return [...current.slice(-2), { id, kind, message }] // at most 3 on screen
      })
      window.setTimeout(() => dismiss(id), VISIBLE_MS[kind])
    },
    [dismiss],
  )

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex flex-col items-end gap-2">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role={toast.kind === 'error' ? 'alert' : 'status'}
            className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg px-4 py-3 text-sm shadow-2xl shadow-black/60 ring-1 ${
              toast.kind === 'error'
                ? 'border-l-4 border-red-500 bg-panel text-ink ring-line'
                : 'border-l-4 border-accent bg-panel text-ink ring-line'
            }`}
          >
            <span className="flex-1">{toast.message}</span>
            <button
              type="button"
              onClick={() => dismiss(toast.id)}
              className="-mr-1 rounded px-1 opacity-60 hover:opacity-100"
              aria-label="Dismiss"
            >
              ✕
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

import { createContext, useContext } from 'react'

export type ToastKind = 'error' | 'info'

export interface Toast {
  id: number
  kind: ToastKind
  message: string
}

export type ShowToast = (message: string, kind?: ToastKind) => void

export const ToastContext = createContext<ShowToast>(() => {})

// Any component can show a snackbar: const showToast = useToast(); showToast('Oops')
export function useToast(): ShowToast {
  return useContext(ToastContext)
}

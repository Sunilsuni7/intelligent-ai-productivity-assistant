import { AlertTriangle, ShieldAlert } from 'lucide-react'
import Modal from './Modal'

export default function ConfirmationDialog({
  isOpen,
  onClose,
  onConfirm,
  title = 'Confirm Action',
  message = 'Are you sure you want to proceed?',
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  variant = 'danger',
  isLoading = false,
}) {
  const isDanger = variant === 'danger'

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={title} maxWidth="max-w-md">
      <div className="flex items-start gap-3.5">
        <div
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${
            isDanger
              ? 'border-rose-500/30 bg-rose-500/10 text-rose-400'
              : 'border-amber-500/30 bg-amber-500/10 text-amber-400'
          }`}
        >
          {isDanger ? <AlertTriangle className="h-5 w-5" /> : <ShieldAlert className="h-5 w-5" />}
        </div>
        <p className="text-sm leading-relaxed text-[#969EAD]">{message}</p>
      </div>

      <div className="mt-6 flex items-center justify-end gap-2.5">
        <button
          type="button"
          onClick={onClose}
          disabled={isLoading}
          className="rounded-lg border border-[#252C3A] bg-[#10131B] px-4 py-2 text-xs font-medium text-[#F5F5F7] transition hover:bg-[#252C3A]/60 disabled:opacity-50"
        >
          {cancelLabel}
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={isLoading}
          className={`rounded-lg px-4 py-2 text-xs font-medium text-white transition disabled:opacity-50 ${
            isDanger
              ? 'bg-rose-600 hover:bg-rose-500'
              : 'bg-[#8B7CFF] hover:bg-[#7A69F5]'
          }`}
        >
          {isLoading ? 'Processing...' : confirmLabel}
        </button>
      </div>
    </Modal>
  )
}

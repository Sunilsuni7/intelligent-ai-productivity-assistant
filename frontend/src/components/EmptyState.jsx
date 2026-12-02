import { Inbox } from 'lucide-react'
import { cn } from '../utils/cn'

export default function EmptyState({
  icon: Icon = Inbox,
  title = 'Nothing here yet',
  description = 'Items you create will appear here.',
  action,
  className,
}) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-xl border border-dashed border-[#252C3A] bg-[#151A24]/60 px-6 py-12 text-center',
        className
      )}
    >
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-[#252C3A] bg-[#10131B] text-[#969EAD]">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="text-sm font-semibold text-[#F5F5F7]">{title}</h3>
      <p className="mt-1 max-w-sm text-xs leading-relaxed text-[#969EAD]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

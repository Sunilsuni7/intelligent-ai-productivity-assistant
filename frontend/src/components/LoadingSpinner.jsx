import { Loader2 } from 'lucide-react'
import { cn } from '../utils/cn'

export default function LoadingSpinner({ label = 'Loading...', size = 'md', className }) {
  const sizeMap = {
    sm: 'h-4 w-4',
    md: 'h-6 w-6',
    lg: 'h-8 w-8',
  }

  return (
    <div className={cn('flex items-center justify-center gap-2.5 text-[#969EAD]', className)}>
      <Loader2 className={cn('animate-spin text-[#8B7CFF]', sizeMap[size] || sizeMap.md)} />
      {label && <span className="text-sm font-medium">{label}</span>}
    </div>
  )
}

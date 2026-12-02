import { cn } from '../utils/cn'

export default function DashboardCard({
  title,
  value,
  subtitle,
  icon: Icon,
  trend,
  accent = 'primary',
  className,
}) {
  const accentStyles = {
    primary: 'text-[#8B7CFF] bg-[#8B7CFF]/10 border-[#8B7CFF]/20',
    secondary: 'text-[#6EA8FE] bg-[#6EA8FE]/10 border-[#6EA8FE]/20',
    success: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    warning: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  }

  return (
    <div
      className={cn(
        'rounded-xl border border-[#252C3A] bg-[#151A24] p-5 transition-colors duration-200 hover:border-[#343E52]',
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-[#969EAD]">{title}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-[#F5F5F7]">{value}</p>
        </div>
        {Icon && (
          <div
            className={cn(
              'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border',
              accentStyles[accent] || accentStyles.primary
            )}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
      {(subtitle || trend) && (
        <div className="mt-3 flex items-center justify-between text-xs text-[#969EAD]">
          <span>{subtitle}</span>
          {trend && <span className="font-mono text-[#6EA8FE]">{trend}</span>}
        </div>
      )}
    </div>
  )
}

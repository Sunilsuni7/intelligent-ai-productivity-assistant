import { cn } from '../utils/cn'

export default function ChartCard({ title, subtitle, badge, action, children, className }) {
  return (
    <div className={cn('rounded-xl border border-[#252C3A] bg-[#151A24] p-5', className)}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-[#F5F5F7]">{title}</h3>
            {badge && (
              <span className="rounded-md border border-[#252C3A] bg-[#10131B] px-2 py-0.5 text-[10px] font-medium text-[#969EAD]">
                {badge}
              </span>
            )}
          </div>
          {subtitle && <p className="mt-0.5 text-xs text-[#969EAD]">{subtitle}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
      <div className="w-full">{children}</div>
    </div>
  )
}

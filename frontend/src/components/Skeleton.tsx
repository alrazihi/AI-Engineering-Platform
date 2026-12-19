import { cn } from '../utils/cn'

interface SkeletonProps {
  className?: string
  variant?: 'text' | 'avatar' | 'circle'
}

export function Skeleton({ className, variant = 'text' }: SkeletonProps) {
  const baseClass = cn('skeleton', 'animate-pulse', className)
  if (variant === 'avatar') {
    return <div className={cn(baseClass, 'skeleton-avatar')} />
  }
  if (variant === 'circle') {
    return <div className={cn(baseClass, 'rounded-full')} />
  }
  return <div className={cn(baseClass, 'skeleton-text')} />
}

interface SkeletonListProps {
  count?: number
  lines?: number
  className?: string
}

export function SkeletonList({ count = 5, lines = 2, className }: SkeletonListProps) {
  return (
    <div className={cn('space-y-3', className)}>
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="flex items-center gap-3">
          <Skeleton variant="avatar" />
          <div className="flex-1 space-y-1.5">
            <Skeleton className="h-4 w-1/3" />
            {lines > 1 && <Skeleton className="h-3 w-2/3" />}
          </div>
        </div>
      ))}
    </div>
  )
}

interface SkeletonPanelProps {
  className?: string
}

export function SkeletonPanel({ className }: SkeletonPanelProps) {
  return (
    <div className={cn('panel', className)}>
      <div className="panel-header">
        <Skeleton className="h-5 w-40" />
      </div>
      <div className="panel-body space-y-3">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    </div>
  )
}

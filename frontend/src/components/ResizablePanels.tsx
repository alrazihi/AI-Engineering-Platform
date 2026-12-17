import { useState, useCallback, useRef, useEffect } from 'react'
import { GripVertical, GripHorizontal, Maximize2, Minimize2 } from 'lucide-react'
import { cn } from '../utils/cn'

export type Direction = 'horizontal' | 'vertical'

export interface SplitPaneProps {
  direction: Direction
  children: React.ReactNode[]
  sizes?: number[]
  minSize?: number
  maxSize?: number
  onSizesChange?: (sizes: number[]) => void
  className?: string
}

export interface PanelProps {
  children: React.ReactNode
  size?: number
  minSize?: number
  maxSize?: number
  collapsible?: boolean
  defaultCollapsed?: boolean
}

export interface PanelGroupProps {
  direction: Direction
  children: React.ReactElement<PanelProps>[]
  onLayoutChange?: (layout: number[]) => void
  storageKey?: string
}

export function SplitPane({ 
  direction, 
  children, 
  sizes: initialSizes, 
  minSize = 100,
  maxSize,
  onSizesChange,
  className 
}: SplitPaneProps) {
  const [sizes, setSizes] = useState<number[]>(() => {
    if (initialSizes && initialSizes.length === children.length) {
      return initialSizes
    }
    const equalSize = 100 / children.length
    return Array(children.length).fill(equalSize)
  })
  
  const [isDragging, setIsDragging] = useState<number | null>(null)
  const startPositions = useRef<number[]>([])
  const panesRef = useRef<(HTMLDivElement | null)[]>([])

  const handleMouseDown = useCallback((index: number, e: React.MouseEvent) => {
    if (index >= children.length - 1) return
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(index)
    startPositions.current = [...sizes]
    document.addEventListener('mousemove', handleMouseMove)
    document.addEventListener('mouseup', handleMouseUp)
    document.body.style.cursor = direction === 'horizontal' ? 'col-resize' : 'row-resize'
    document.body.style.userSelect = 'none'
  }, [direction, children.length, sizes])

  const handleMouseMove = useCallback((e: MouseEvent) => {
    if (isDragging === null) return
    
    const pane1 = panesRef.current[isDragging]
    const pane2 = panesRef.current[isDragging + 1]
    if (!pane1 || !pane2) return

    const containerRect = pane1.parentElement?.getBoundingClientRect()
    if (!containerRect) return

    const totalSize = direction === 'horizontal' ? containerRect.width : containerRect.height
    if (totalSize === 0) return

    const mousePos = direction === 'horizontal' ? e.clientX - containerRect.left : e.clientY - containerRect.top
    const percent = (mousePos / totalSize) * 100

    const newSizes = [...startPositions.current]
    const leftPercent = startPositions.current[isDragging]
    const rightPercent = startPositions.current[isDragging + 1]
    const totalPercent = leftPercent + rightPercent

    const minPercent = (minSize / totalSize) * 100
    const maxPercent = maxSize ? (maxSize / totalSize) * 100 : totalPercent - minPercent

    let newLeft = Math.max(minPercent, Math.min(totalPercent - minPercent, percent))
    if (maxPercent && maxPercent < totalPercent) {
      newLeft = Math.min(maxPercent, newLeft)
    }
    const newRight = totalPercent - newLeft

    newSizes[isDragging] = newLeft
    newSizes[isDragging + 1] = newRight

    setSizes(newSizes)
  }, [direction, isDragging, minSize, maxSize])

  const handleMouseUp = useCallback(() => {
    setIsDragging(null)
    document.removeEventListener('mousemove', handleMouseMove)
    document.removeEventListener('mouseup', handleMouseUp)
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    if (onSizesChange) {
      onSizesChange(sizes)
    }
  }, [handleMouseMove, onSizesChange, sizes])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      document.removeEventListener('mousemove', handleMouseMove)
      document.removeEventListener('mouseup', handleMouseUp)
    }
  }, [handleMouseMove])

  return (
    <div
      className={cn(
        'relative overflow-hidden',
        direction === 'horizontal' ? 'flex h-full' : 'flex flex-col h-full',
        className
      )}
    >
      {children.map((child, index) => (
        <div
          key={index}
          ref={(el) => { panesRef.current[index] = el }}
          className={cn(
            'relative overflow-hidden transition-all duration-100',
            direction === 'horizontal' 
              ? 'flex flex-col' 
              : 'flex flex-row'
          )}
          style={{ flex: `${sizes[index]} 0 0%` }}
        >
          {child}
          {index < children.length - 1 && (
            <div
              className={cn(
                'absolute flex items-center justify-center select-none transition-colors',
                'hover:bg-primary-500/20',
                'bg-transparent',
                direction === 'horizontal'
                  ? 'w-1 h-full right-0 top-0 cursor-col-resize'
                  : 'h-1 w-full bottom-0 left-0 cursor-row-resize',
                isDragging === index && 'bg-primary-500/30'
              )}
              onMouseDown={(e) => handleMouseDown(index, e)}
              aria-label={`Resize panel ${index + 1}`}
              role="separator"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  handleMouseDown(index, e as unknown as React.MouseEvent)
                }
              }}
            >
              {direction === 'horizontal' ? (
                <GripVertical className="h-6 w-1 text-dark-textMuted" />
              ) : (
                <GripHorizontal className="h-1 w-6 text-dark-textMuted" />
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

// Resizable panel group for more complex layouts
export function PanelGroup({ 
  direction, 
  children, 
  onLayoutChange,
  storageKey 
}: PanelGroupProps) {
  const [sizes, setSizes] = useState<number[]>(() => {
    if (storageKey) {
      const saved = localStorage.getItem(storageKey)
      if (saved) {
        try {
          return JSON.parse(saved)
        } catch {}
      }
    }
    return children.map((child) => child.props.size || 100 / children.length)
  })
  
  const [collapsed, setCollapsed] = useState<boolean[]>(() => 
    children.map((child) => child.props.defaultCollapsed || false)
  )

  const handleSizesChange = useCallback((newSizes: number[]) => {
    setSizes(newSizes)
    if (storageKey) {
      localStorage.setItem(storageKey, JSON.stringify(newSizes))
    }
    if (onLayoutChange) {
      onLayoutChange(newSizes)
    }
  }, [storageKey, onLayoutChange])

  const toggleCollapse = useCallback((index: number) => {
    setCollapsed(prev => {
      const next = [...prev]
      next[index] = !next[index]
      return next
    })
  }, [])

  const validChildren = children.filter((_, i) => !collapsed[i])
  const validSizes = sizes.filter((_, i) => !collapsed[i])
  const totalSize = validSizes.reduce((a, b) => a + b, 0)
  const normalizedSizes = validSizes.map(s => (s / totalSize) * 100)

  return (
    <div className={cn('flex h-full', direction === 'horizontal' ? 'flex-row' : 'flex-col')}>
      {children.map((child, index) => {
        const isCollapsed = collapsed[index]
        const childSizes = normalizedSizes
        const sizeIndex = children.slice(0, index + 1).filter((_, i) => !collapsed[i]).length - 1
        
        if (isCollapsed && child.props.collapsible) {
          return (
            <button
              key={index}
              onClick={() => toggleCollapse(index)}
              className={cn(
                'flex items-center justify-center bg-dark-bgSecondary border border-dark-border transition-colors',
                'hover:bg-dark-bgTertiary',
                direction === 'horizontal' ? 'w-8 h-full' : 'h-8 w-full'
              )}
              aria-label="Expand panel"
            >
              {direction === 'horizontal' ? (
                <Maximize2 className="h-5 w-5 text-dark-textMuted rotate-90" />
              ) : (
                <Maximize2 className="h-5 w-5 text-dark-textMuted" />
              )}
            </button>
          )
        }

        return (
          <div
            key={index}
            className="relative flex flex-col overflow-hidden"
            style={{ flex: `${childSizes[sizeIndex] || 100 / validChildren.length} 0 0%` }}
          >
            <div className="flex-1 overflow-hidden">
              {child.props.children}
            </div>
            {child.props.collapsible && (
              <button
                onClick={() => toggleCollapse(index)}
                className={cn(
                  'absolute flex items-center justify-center p-1 bg-dark-bgSecondary/80 border border-dark-border rounded transition-colors',
                  'hover:bg-dark-bgTertiary text-dark-textMuted',
                  direction === 'horizontal' ? 'right-1 top-1' : 'bottom-1 right-1'
                )}
                aria-label="Collapse panel"
              >
                <Minimize2 className="h-4 w-4" />
              </button>
            )}
            {index < children.length - 1 && !collapsed[index + 1] && (
              <div
                className={cn(
                  'absolute flex items-center justify-center select-none transition-colors',
                  'hover:bg-primary-500/20 bg-transparent',
                  direction === 'horizontal'
                    ? 'w-1 h-full right-0 top-0 cursor-col-resize'
                    : 'h-1 w-full bottom-0 left-0 cursor-row-resize'
                )}
                onMouseDown={(e) => {
                  // Find the actual index in valid children
                  const validIndices = children.map((_, i) => !collapsed[i] ? i : -1).filter(i => i !== -1)
                  const dragIndex = validIndices.indexOf(index)
                  if (dragIndex >= 0) {
                    const startSizes = [...normalizedSizes]
                    const handleMove = (moveEvent: MouseEvent) => {
                      const container = e.currentTarget.parentElement?.parentElement
                      if (!container) return
                      const rect = container.getBoundingClientRect()
                      const totalSize = direction === 'horizontal' ? rect.width : rect.height
                      const mousePos = direction === 'horizontal' ? moveEvent.clientX - rect.left : moveEvent.clientY - rect.top
                      const percent = (mousePos / totalSize) * 100
                      
                      const newSizes = [...startSizes]
                      const leftPercent = startSizes[dragIndex]
                      const rightPercent = startSizes[dragIndex + 1]
                      const totalPercent = leftPercent + rightPercent
                      const minPercent = 10 // minimum 10%
                      
                      let newLeft = Math.max(minPercent, Math.min(totalPercent - minPercent, percent))
                      newSizes[dragIndex] = newLeft
                      newSizes[dragIndex + 1] = totalPercent - newLeft
                      
                      // Convert back to original indices
                      const fullSizes = [...sizes]
                      let validIdx = 0
                      for (let i = 0; i < fullSizes.length; i++) {
                        if (!collapsed[i]) {
                          if (validIdx < newSizes.length) {
                            fullSizes[i] = newSizes[validIdx]
                          }
                          validIdx++
                        }
                      }
                      setSizes(fullSizes)
                    }
                    const handleUp = () => {
                      document.removeEventListener('mousemove', handleMove)
                      document.removeEventListener('mouseup', handleUp)
                      handleSizesChange(sizes)
                    }
                    document.addEventListener('mousemove', handleMove)
                    document.addEventListener('mouseup', handleUp)
                  }
                }}
              >
                {direction === 'horizontal' ? (
                  <GripVertical className="h-6 w-1 text-dark-textMuted" />
                ) : (
                  <GripHorizontal className="h-1 w-6 text-dark-textMuted" />
                )}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
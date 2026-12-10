import { Info } from 'lucide-react'

export function Disclosure({
  children,
  tone = 'info',
}: {
  children: React.ReactNode
  tone?: 'info' | 'warning'
}) {
  return (
    <div className={`disclosure disclosure-${tone}`} role="note">
      <Info size={17} aria-hidden="true" />
      <div>{children}</div>
    </div>
  )
}

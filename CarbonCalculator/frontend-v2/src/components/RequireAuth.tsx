import { AlertTriangle, Leaf } from 'lucide-react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { LoadingState } from './States'

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { state, error, refresh } = useAuth()
  const location = useLocation()
  if (state === 'loading') return <LoadingState label="Checking your session" />
  if (state === 'error') {
    return (
      <main className="auth-check">
        <Leaf size={28} aria-hidden="true" />
        <h1>We couldn’t verify your session</h1>
        <p>{error ?? 'Check your connection and try again.'}</p>
        <button className="button button-primary" onClick={() => void refresh()}><AlertTriangle size={16} />Retry</button>
      </main>
    )
  }
  if (state !== 'authenticated') return <Navigate to="/login" replace state={{ from: location }} />
  return children
}

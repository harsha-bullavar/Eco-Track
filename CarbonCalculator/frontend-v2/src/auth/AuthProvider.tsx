import {
  useCallback,
  useEffect,
  useMemo,
  useSyncExternalStore,
  useState,
  type ReactNode,
} from 'react'
import { api, ApiError } from '../api/client'
import type { User } from '../api/types'
import { AuthContext } from './AuthContext'
import type { AuthContextValue, AuthState } from './AuthContext'

interface AuthSnapshot {
  user: User | null
  state: AuthState
  error: string | null
}

function createAuthStore() {
  let snapshot: AuthSnapshot = { user: null, state: 'loading', error: null }
  const listeners = new Set<() => void>()
  return {
    getSnapshot: () => snapshot,
    subscribe: (listener: () => void) => {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    update: (next: Partial<AuthSnapshot>) => {
      snapshot = { ...snapshot, ...next }
      listeners.forEach((listener) => listener())
    },
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [store] = useState(createAuthStore)
  const { user, state, error } = useSyncExternalStore(
    store.subscribe,
    store.getSnapshot,
    store.getSnapshot,
  )

  const refresh = useCallback(async () => {
    try {
      const status = await api.authStatus()
      store.update({
        user: status.authenticated ? status.user : null,
        state: status.authenticated && status.user ? 'authenticated' : 'anonymous',
        error: null,
      })
    } catch (reason) {
      store.update({
        error: reason instanceof Error ? reason.message : 'Unable to verify your session.',
        state: 'error',
      })
    }
  }, [store])

  useEffect(() => {
    void refresh()
    const onUnauthorized = () => {
      store.update({
        user: null,
        state: 'anonymous',
        error: 'Your session has expired. Please sign in again.',
      })
    }
    window.addEventListener('ecotrack:unauthorized', onUnauthorized)
    return () => window.removeEventListener('ecotrack:unauthorized', onUnauthorized)
  }, [refresh, store])

  const signIn = useCallback(async (email: string, password: string) => {
    const result = await api.login(email, password)
    store.update({ user: result.user, state: 'authenticated', error: null })
  }, [store])

  const signUp = useCallback(async (name: string, email: string, password: string) => {
    await api.register(name, email, password)
  }, [])

  const signOut = useCallback(async () => {
    try {
      await api.logout()
      store.update({ user: null, state: 'anonymous', error: null })
    } catch (reason) {
      if (!(reason instanceof ApiError && reason.status === 401)) {
        throw reason
      }
      store.update({ user: null, state: 'anonymous', error: null })
    }
  }, [store])

  const value = useMemo<AuthContextValue>(
    () => ({ user, state, error, refresh, signIn, signUp, signOut }),
    [user, state, error, refresh, signIn, signUp, signOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

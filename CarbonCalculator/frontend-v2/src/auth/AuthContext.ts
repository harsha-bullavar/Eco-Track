import { createContext } from 'react'
import type { User } from '../api/types'

export type AuthState = 'loading' | 'authenticated' | 'anonymous' | 'error'

export interface AuthContextValue {
  user: User | null
  state: AuthState
  error: string | null
  refresh: () => Promise<void>
  signIn: (email: string, password: string) => Promise<void>
  signUp: (name: string, email: string, password: string) => Promise<void>
  signOut: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

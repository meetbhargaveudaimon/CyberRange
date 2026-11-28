import { createContext, useContext } from 'react';
import type { RegisterRequest, UserResponse } from '../api/types';
import type { SignUpResult } from '../auth/authService';

export interface AuthCtx {
  user: UserResponse | null;
  token: string | null;
  isAuthenticated: boolean;
  /** True while a stored session is being checked after a page load. */
  isLoading: boolean;
  login: (email: string, password: string) => Promise<UserResponse>;
  register: (data: RegisterRequest) => Promise<SignUpResult>;
  logout: () => void;
}

export const AuthContext = createContext<AuthCtx | null>(null);

export function useAuth(): AuthCtx {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}

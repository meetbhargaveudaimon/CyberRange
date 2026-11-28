import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { configureApi } from '../api/client';
import type { RegisterRequest, UserResponse } from '../api/types';
import { restoreSession, signIn, signOut, signUp } from '../auth/authService';
import { getToken } from '../lib/session';
import { AuthContext, type AuthCtx } from './auth';
import { useToast } from './toast';

/**
 * The single place that holds who is signed in.
 * Everything else reads it with useAuth(), so authentication state is never duplicated.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const [user, setUser] = useState<UserResponse | null>(null);
  const [token, setTokenState] = useState<string | null>(null);
  // If a token is already stored we must check it before deciding what to show.
  const [isLoading, setIsLoading] = useState(() => getToken() !== null);
  const userRef = useRef<UserResponse | null>(null);
  // Kept in sync after render so the 401 handler can tell whether someone was signed in.
  useEffect(() => { userRef.current = user; }, [user]);

  const clearSession = useCallback(() => {
    signOut();
    setUser(null);
    setTokenState(null);
  }, []);

  // 1. Tell the API client where the token is and what to do when the server rejects it.
  useEffect(() => {
    configureApi({
      getToken,
      onUnauthorized: () => {
        // Only announce expiry to someone who was signed in; during restore it is silent.
        if (userRef.current) toast('Your session has expired. Please sign in again.', 'info');
        clearSession();
      },
    });
  }, [clearSession, toast]);

  // 2. On app start, restore the session from sessionStorage.
  useEffect(() => {
    const controller = new AbortController();
    restoreSession(controller.signal)
      .then((session) => {
        if (controller.signal.aborted) return;
        if (session) { setUser(session.user); setTokenState(session.token); }
      })
      .catch(() => { /* aborted on unmount */ })
      .finally(() => { if (!controller.signal.aborted) setIsLoading(false); });
    return () => controller.abort();
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const session = await signIn(email, password);
    setUser(session.user);
    setTokenState(session.token);
    return session.user;
  }, []);

  const register = useCallback(async (data: RegisterRequest) => {
    const result = await signUp(data);
    if (result.status === 'signed_in') { setUser(result.user); setTokenState(result.token); }
    return result;
  }, []);

  const value = useMemo<AuthCtx>(() => ({
    user, token, isAuthenticated: user !== null, isLoading, login, register, logout: clearSession,
  }), [user, token, isLoading, login, register, clearSession]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}


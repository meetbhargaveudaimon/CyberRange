import { ApiError } from '../api/errors';
import { fetchMe, loginRequest, registerRequest } from '../api/auth';
import type { RegisterRequest, UserResponse } from '../api/types';
import { clearToken, getToken, setToken } from '../lib/session';

/**
 * The authentication steps without any React in them, so they are easy to read and to test.
 * AuthContext calls these and keeps the results in React state.
 */

/** Sign in with the real backend: store the token (memory + sessionStorage) and return the user. */
export async function signIn(email: string, password: string): Promise<{ token: string; user: UserResponse }> {
  const res = await loginRequest({ email: email.trim(), password });
  setToken(res.access_token);
  return { token: res.access_token, user: res.user };
}

export type SignUpResult =
  | { status: 'signed_in'; token: string; user: UserResponse }
  /** The account exists but the automatic sign-in failed; the learner should sign in manually. */
  | { status: 'created_only'; user: UserResponse };

/** Register, then sign in automatically (register does not return a token). */
export async function signUp(data: RegisterRequest): Promise<SignUpResult> {
  const created = await registerRequest({ ...data, email: data.email.trim(), full_name: data.full_name.trim() });
  try {
    const session = await signIn(data.email, data.password);
    return { status: 'signed_in', ...session };
  } catch {
    return { status: 'created_only', user: created };
  }
}

/**
 * Called once when the app starts. Reads the stored token and asks the backend who it belongs to.
 * - no token            -> null
 * - token accepted      -> the user
 * - 401 or 403          -> token expired, invalid, or account now inactive: clear it, return null
 * - network/server down -> null, but the token is kept so a reload can restore the session later
 */
export async function restoreSession(signal?: AbortSignal): Promise<{ token: string; user: UserResponse } | null> {
  const token = getToken();
  if (!token) return null;
  try {
    const user = await fetchMe(signal);
    return { token, user };
  } catch (err) {
    if (err instanceof ApiError && (err.kind === 'unauthorized' || err.kind === 'forbidden')) clearToken();
    else if (!(err instanceof ApiError)) throw err; // an aborted request is handled by the caller
    return null;
  }
}

/** There is no logout endpoint. The token simply stops being used. */
export function signOut(): void {
  clearToken();
}

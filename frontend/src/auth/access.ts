import type { UserRole } from '../api/types';

export type AccessDecision = 'loading' | 'login' | 'forbidden' | 'allow';

/**
 * The route-protection rule in one small function:
 * - still checking a stored session  -> wait (so the login page never flashes)
 * - not signed in                    -> go to login
 * - signed in but the wrong role     -> forbidden
 * - otherwise                        -> allow
 */
export function decideAccess(
  auth: { isLoading: boolean; user: { role: UserRole } | null },
  allowedRoles?: readonly UserRole[],
): AccessDecision {
  if (auth.isLoading) return 'loading';
  if (!auth.user) return 'login';
  if (allowedRoles && !allowedRoles.includes(auth.user.role)) return 'forbidden';
  return 'allow';
}

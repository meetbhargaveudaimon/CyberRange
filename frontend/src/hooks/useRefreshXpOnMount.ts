import { useEffect, useRef } from 'react';
import { useXp } from '../context/xp';

/** Pages that show XP ask the server again when they open, if what they have is older than this. */
export const XP_PAGE_STALE_AFTER_MS = 30_000;

/**
 * Refreshes the XP summary once when a page opens, but only if it is older than `maxAgeMs`.
 * Runs on mount only. (Depending on the context function itself would re-run it on every state change,
 * which would retry a failing request in a loop.)
 */
export function useRefreshXpOnMount(maxAgeMs: number = XP_PAGE_STALE_AFTER_MS): void {
  const { refreshIfStale } = useXp();
  const latest = useRef(refreshIfStale);
  useEffect(() => { latest.current = refreshIfStale; });
  useEffect(() => { void latest.current(maxAgeMs); }, [maxAgeMs]);
}

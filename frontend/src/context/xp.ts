import { createContext, useContext } from 'react';
import type { XpSummary } from '../api/types';
import type { ResourceView } from '../lib/xpState';

/** Data older than this is fetched again when the window regains focus. */
export const XP_STALE_AFTER_MS = 60_000;

export interface XpCtx {
  /** What to draw: loading, error, ready, signed out, or not applicable (instructors and admins). */
  view: ResourceView<XpSummary>;
  /** Asks the server again, even if the data is fresh. Use after something that can earn XP, and for Retry. */
  refresh: () => Promise<void>;
  /** Asks the server again only if the data is older than `maxAgeMs`. */
  refreshIfStale: (maxAgeMs?: number) => Promise<void>;
}

export const XpContext = createContext<XpCtx | null>(null);

export function useXp(): XpCtx {
  const ctx = useContext(XpContext);
  if (!ctx) throw new Error('useXp must be used inside <XpProvider>');
  return ctx;
}

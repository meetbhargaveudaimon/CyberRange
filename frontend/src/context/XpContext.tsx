import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { fetchXpSummary } from '../api/xp';
import type { XpSummary } from '../api/types';
import { useUserResource } from '../hooks/useUserResource';
import { rolloverTimeZone, startRolloverRefresh } from '../lib/dayRollover';
import { createResourceController } from '../lib/xpState';
import { XP_STALE_AFTER_MS, XpContext, type XpCtx } from './xp';

/**
 * The only holder of the signed-in learner's XP, level, daily goal and streak.
 * Everything comes from GET /progress/xp. Nothing is stored in the browser and nothing is added
 * up locally: to show newer numbers, ask the server again with `refresh`.
 *
 * Must sit inside AuthProvider, because it follows the signed-in user.
 */
export function XpProvider({ children }: { children: ReactNode }) {
  const [controller] = useState(() => createResourceController<XpSummary>((signal) => fetchXpSummary(signal)));
  const view = useUserResource(controller);

  // Picks up awards made elsewhere, and a day change that happened while the tab was in the background.
  useEffect(() => {
    const refreshIfOld = () => { void controller.refresh({ maxAgeMs: XP_STALE_AFTER_MS }); };
    const onVisible = () => { if (document.visibilityState === 'visible') refreshIfOld(); };
    window.addEventListener('focus', refreshIfOld);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.removeEventListener('focus', refreshIfOld);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [controller]);

  // Asks once just after each midnight in the server's zone, so the day, the week row and today's XP change without a
  // click. One timer at a time, never a poll. It exists only while a learner's summary is loaded: it is dropped when
  // the account changes or signs out, and on unmount. A failed request keeps the last good numbers (see xpState).
  const timeZone = rolloverTimeZone(view);
  useEffect(
    () => startRolloverRefresh(timeZone, () => { void controller.refresh(); }),
    [controller, timeZone],
  );

  const value = useMemo<XpCtx>(() => ({
    view,
    refresh: () => controller.refresh(),
    refreshIfStale: (maxAgeMs = XP_STALE_AFTER_MS) => controller.refresh({ maxAgeMs }),
  }), [view, controller]);

  return <XpContext.Provider value={value}>{children}</XpContext.Provider>;
}

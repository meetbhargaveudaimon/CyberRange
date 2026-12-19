import { useEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from 'react';
import { browserStorage, createDemoStore, demoProgressFor, purgeLegacyGameState } from '../lib/demoProgress';
import { useAuth } from './auth';
import { DemoProgressContext, type DemoProgressCtx } from './demo';

/**
 * Holds the demo pages' checklists for the signed-in account (see lib/demoProgress.ts).
 * Must sit inside AuthProvider, because progress is saved per user.
 */
export function DemoProgressProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const userId = user?.id ?? null;
  const [store] = useState(() => createDemoStore(browserStorage()));

  // The old shared key held invented XP and a made-up streak. Remove it on every load; it is a no-op once gone.
  useEffect(() => { purgeLegacyGameState(browserStorage()); }, []);

  useEffect(() => {
    store.setUser(userId);
    return () => store.setUser(null);
  }, [store, userId]);

  const state = useSyncExternalStore(store.subscribe, store.getState, store.getState);

  const value = useMemo<DemoProgressCtx>(() => ({
    ...demoProgressFor(state, userId),
    markDone: store.markDone,
    solveChallenge: store.solve,
    takeHint: store.hint,
    reset: store.reset,
  }), [state, userId, store]);

  return <DemoProgressContext.Provider value={value}>{children}</DemoProgressContext.Provider>;
}

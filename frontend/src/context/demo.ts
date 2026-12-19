import { createContext, useContext } from 'react';
import type { DemoProgress } from '../lib/demoProgress';

/**
 * Progress for the demo pages. It is saved in this browser, per account, and it earns no XP:
 * there is no XP anywhere in it.
 */
export interface DemoProgressCtx extends DemoProgress {
  /** Records a one-time demo activity key. True only the first time. */
  markDone: (key: string) => boolean;
  /** Records a solved CTF flag. True only the first time. */
  solveChallenge: (id: string) => boolean;
  /** Records that a hint was used. True only the first time. */
  takeHint: (id: string) => boolean;
  /** Clears this account's demo checklists. */
  reset: () => void;
}

export const DemoProgressContext = createContext<DemoProgressCtx | null>(null);

export function useDemoProgress(): DemoProgressCtx {
  const ctx = useContext(DemoProgressContext);
  if (!ctx) throw new Error('useDemoProgress must be used inside <DemoProgressProvider>');
  return ctx;
}

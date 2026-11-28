import { createContext, useContext } from 'react';

export interface GameState {
  xp: number;
  streak: number;
  freezes: number;
  todayXp: number;
  lastDay: string; // YYYY-MM-DD of the last day XP was earned
  solved: string[]; // CTF challenge ids
  hinted: string[]; // challenges where a hint was used
  done: string[]; // one-time activity keys, e.g. "lesson:m3", "lab:linux-basics"
}

export interface GameApi extends GameState {
  /** Awards XP once per key. Returns false if this key was already rewarded. */
  award: (amount: number, reason: string, key?: string) => boolean;
  solveChallenge: (id: string, points: number, title: string) => void;
  takeHint: (id: string) => void;
  reset: () => void;
}

export const GameContext = createContext<GameApi | null>(null);

export function useGame(): GameApi {
  const g = useContext(GameContext);
  if (!g) throw new Error('useGame must be used inside <GameProvider>');
  return g;
}

export const HINT_COST = 10;

import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { GameContext, HINT_COST, type GameApi, type GameState } from './game';
import { useToast } from './toast';
import { DAILY_GOAL, STREAK_MILESTONES, levelFor, rankFor } from '../lib/game';
import { BADGES, earnedIds } from '../lib/badges';
import { RankBadge } from '../components/game';

const KEY = 'cr-game-v2';

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const daysBetween = (a: string, b: string) => Math.round((new Date(b).getTime() - new Date(a).getTime()) / 86400000);

/** Demo learner: a few days into a streak, with yesterday as the last active day. */
function initial(): GameState {
  const y = new Date(); y.setDate(y.getDate() - 1);
  return { xp: 340, streak: 4, freezes: 1, todayXp: 0, lastDay: iso(y), solved: ['c1'], hinted: [], done: ['lesson:m1', 'lesson:m2', 'lesson-part:1'] };
}

/** On load, apply the day rollover: a missed day spends a streak freeze if there is one, otherwise the streak resets. */
function rollover(s: GameState): GameState {
  const today = iso(new Date());
  if (s.lastDay === today) return s;
  const gap = daysBetween(s.lastDay, today);
  let { streak, freezes } = s;
  if (gap > 1) {
    const missed = gap - 1;
    if (freezes >= missed) freezes -= missed; else { streak = 0; freezes = 0; }
  }
  return { ...s, streak, freezes, todayXp: 0 };
}

function load(): GameState {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return rollover({ ...initial(), ...JSON.parse(raw) });
  } catch { /* storage unavailable: fall through to the demo state */ }
  return rollover(initial());
}

export function GameProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const [state, setState] = useState<GameState>(load);
  const ref = useRef(state);
  const [levelUp, setLevelUp] = useState<number | null>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* ignore */ }
  }, [state]);
  useEffect(() => { if (levelUp !== null) closeRef.current?.focus(); }, [levelUp]);

  /** Applies a change, then raises toasts for anything it unlocked. */
  const commit = useCallback((next: GameState, gained: number, reason: string) => {
    const prev = ref.current;
    ref.current = next;
    setState(next);
    if (gained > 0) toast(`+${gained} XP · ${reason}`, 'success');
    if (prev.todayXp < DAILY_GOAL && next.todayXp >= DAILY_GOAL) toast('Daily goal reached. Your streak is safe.', 'success');
    if (next.streak > prev.streak && STREAK_MILESTONES.includes(next.streak)) toast(`${next.streak}-day streak!`, 'success');
    const before = earnedIds(prev);
    for (const b of BADGES.filter((x) => earnedIds(next).includes(x.id) && !before.includes(x.id))) toast(`Badge unlocked: ${b.title}`, 'success');
    const lv = levelFor(next.xp).level;
    if (lv > levelFor(prev.xp).level) setLevelUp(lv);
  }, [toast]);

  const gainXp = (s: GameState, amount: number): GameState => {
    const today = iso(new Date());
    const first = s.todayXp === 0;
    return { ...s, xp: s.xp + amount, todayXp: s.todayXp + amount, streak: first ? s.streak + 1 : s.streak, lastDay: today };
  };

  const award: GameApi['award'] = useCallback((amount, reason, key) => {
    const s = ref.current;
    if (key && s.done.includes(key)) return false;
    commit({ ...gainXp(s, amount), done: key ? [...s.done, key] : s.done }, amount, reason);
    return true;
  }, [commit]);

  const solveChallenge: GameApi['solveChallenge'] = useCallback((id, points, title) => {
    const s = ref.current;
    if (s.solved.includes(id)) return;
    const reward = Math.max(points - (s.hinted.includes(id) ? HINT_COST : 0), 0);
    commit({ ...gainXp(s, reward), solved: [...s.solved, id] }, reward, title);
  }, [commit]);

  const takeHint: GameApi['takeHint'] = useCallback((id) => {
    const s = ref.current;
    if (s.hinted.includes(id)) return;
    commit({ ...s, hinted: [...s.hinted, id] }, 0, '');
  }, [commit]);

  const reset = useCallback(() => { const s = initial(); ref.current = s; setState(s); }, []);

  const api: GameApi = { ...state, award, solveChallenge, takeHint, reset };
  const rank = levelUp ? rankFor(levelUp) : null;

  return (
    <GameContext.Provider value={api}>
      {children}
      {levelUp !== null && rank && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true" aria-labelledby="lvl-title">
          <div className="card anim-pop w-full max-w-sm text-center">
            <div className="flex justify-center"><RankBadge xp={state.xp} size={132} /></div>
            <h2 id="lvl-title" className="mt-3 text-3xl font-extrabold">Level {levelUp}</h2>
            <p className="mt-1 text-muted">You are now a <span className="font-semibold text-ink">{rank.name}</span>. {rank.tagline}</p>
            <button ref={closeRef} className="btn-primary mt-5 w-full" onClick={() => setLevelUp(null)}>Keep going</button>
          </div>
        </div>
      )}
    </GameContext.Provider>
  );
}

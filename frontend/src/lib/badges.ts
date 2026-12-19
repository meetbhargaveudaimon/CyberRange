import type { ResourceView } from './xpState';
import type { XpSummary } from '../api/types';

export type Rarity = 'Common' | 'Rare' | 'Epic';

/** Where a badge's numbers come from. `server` badges read the account's XP summary; `demo` badges read this browser's demo checklists. */
export type BadgeSource = 'server' | 'demo';

/** The server's streak and level, or the reason they are not available. Never zeros standing in for "unknown". */
export type ServerBadgeInput =
  | { status: 'ready'; streak: number; level: number }
  | { status: 'loading' | 'unavailable' | 'not_applicable' };

/** The demo checklists kept in this browser. */
export interface DemoBadgeInput { solved: string[]; done: string[] }

export interface BadgeState { server: ServerBadgeInput; demo: DemoBadgeInput }

/** How far along a badge is: a known count, or why it cannot be known right now. */
export type BadgeProgress =
  | { kind: 'known'; have: number; need: number }
  | { kind: 'loading' }
  | { kind: 'unavailable' }
  | { kind: 'not_applicable' };

export interface BadgeDef {
  id: string; title: string; text: string; rarity: Rarity; category: 'Learning' | 'Labs' | 'CTF' | 'Streak' | 'Rank';
  source: BadgeSource;
  /** have/need so locked badges can show progress, not just a padlock. */
  progress: (s: BadgeState) => BadgeProgress;
}

const count = (s: string[], prefix: string) => s.filter((x) => x.startsWith(prefix)).length;
const known = (have: number, need: number): BadgeProgress => ({ kind: 'known', have, need });
const demo = (have: (d: DemoBadgeInput) => number, need: number) => (s: BadgeState): BadgeProgress => known(have(s.demo), need);
const server = (have: (v: { streak: number; level: number }) => number, need: number) => (s: BadgeState): BadgeProgress =>
  s.server.status === 'ready' ? known(have(s.server), need) : { kind: s.server.status };

export const BADGES: BadgeDef[] = [
  { id: 'first-steps', title: 'First steps', text: 'Finish your first lesson.', rarity: 'Common', category: 'Learning', source: 'demo', progress: demo((d) => count(d.done, 'lesson:'), 1) },
  { id: 'quiz-ace', title: 'Quiz ace', text: 'Score 100% on a quiz.', rarity: 'Rare', category: 'Learning', source: 'demo', progress: demo((d) => count(d.done, 'quiz-perfect:'), 1) },
  { id: 'lab-initiate', title: 'Lab initiate', text: 'Finish your first lab.', rarity: 'Common', category: 'Labs', source: 'demo', progress: demo((d) => count(d.done, 'lab:'), 1) },
  { id: 'first-flag', title: 'Flag captured', text: 'Capture your first flag.', rarity: 'Common', category: 'CTF', source: 'demo', progress: demo((d) => d.solved.length, 1) },
  { id: 'flag-hunter', title: 'Flag hunter', text: 'Capture 3 flags.', rarity: 'Rare', category: 'CTF', source: 'demo', progress: demo((d) => d.solved.length, 3) },
  { id: 'on-fire', title: 'On fire', text: 'Keep a 3-day streak.', rarity: 'Common', category: 'Streak', source: 'server', progress: server((v) => v.streak, 3) },
  { id: 'week-warrior', title: 'Week warrior', text: 'Keep a 7-day streak.', rarity: 'Rare', category: 'Streak', source: 'server', progress: server((v) => v.streak, 7) },
  { id: 'operator', title: 'Operator', text: 'Reach level 5.', rarity: 'Epic', category: 'Rank', source: 'server', progress: server((v) => v.level, 5) },
];

/** A badge is earned only when its progress is known and complete. Unknown is never "earned" and never "0". */
export const isEarned = (b: BadgeDef, s: BadgeState) => { const p = b.progress(s); return p.kind === 'known' && p.have >= p.need; };
export const earnedIds = (s: BadgeState) => BADGES.filter((b) => isEarned(b, s)).map((b) => b.id);

/** Turns the XP view into the badge rules' server input. The level comes from the server, not from local XP. */
export function serverBadgeInput(view: ResourceView<XpSummary>): ServerBadgeInput {
  switch (view.kind) {
    case 'ready': return { status: 'ready', streak: view.data.streak_days, level: view.data.level };
    case 'loading': return { status: 'loading' };
    case 'error': return { status: 'unavailable' };
    case 'signed_out':
    case 'not_applicable': return { status: 'not_applicable' };
  }
}

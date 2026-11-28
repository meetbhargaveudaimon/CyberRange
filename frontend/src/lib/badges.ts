import { levelFor } from './game';

export type Rarity = 'Common' | 'Rare' | 'Epic';

/** The slice of learner state the badge rules need. */
export interface BadgeState { xp: number; streak: number; solved: string[]; done: string[] }

export interface BadgeDef {
  id: string; title: string; text: string; rarity: Rarity; category: 'Learning' | 'Labs' | 'CTF' | 'Streak' | 'Rank';
  /** have/need so locked badges can show progress, not just a padlock. */
  progress: (s: BadgeState) => { have: number; need: number };
}

const count = (s: string[], prefix: string) => s.filter((x) => x.startsWith(prefix)).length;

export const BADGES: BadgeDef[] = [
  { id: 'first-steps', title: 'First steps', text: 'Finish your first lesson.', rarity: 'Common', category: 'Learning', progress: (s) => ({ have: count(s.done, 'lesson:'), need: 1 }) },
  { id: 'quiz-ace', title: 'Quiz ace', text: 'Score 100% on a quiz.', rarity: 'Rare', category: 'Learning', progress: (s) => ({ have: count(s.done, 'quiz-perfect:'), need: 1 }) },
  { id: 'lab-initiate', title: 'Lab initiate', text: 'Finish your first lab.', rarity: 'Common', category: 'Labs', progress: (s) => ({ have: count(s.done, 'lab:'), need: 1 }) },
  { id: 'first-flag', title: 'Flag captured', text: 'Capture your first flag.', rarity: 'Common', category: 'CTF', progress: (s) => ({ have: s.solved.length, need: 1 }) },
  { id: 'flag-hunter', title: 'Flag hunter', text: 'Capture 3 flags.', rarity: 'Rare', category: 'CTF', progress: (s) => ({ have: s.solved.length, need: 3 }) },
  { id: 'on-fire', title: 'On fire', text: 'Keep a 3-day streak.', rarity: 'Common', category: 'Streak', progress: (s) => ({ have: s.streak, need: 3 }) },
  { id: 'week-warrior', title: 'Week warrior', text: 'Keep a 7-day streak.', rarity: 'Rare', category: 'Streak', progress: (s) => ({ have: s.streak, need: 7 }) },
  { id: 'operator', title: 'Operator', text: 'Reach level 5.', rarity: 'Epic', category: 'Rank', progress: (s) => ({ have: levelFor(s.xp).level, need: 5 }) },
];

export const isEarned = (b: BadgeDef, s: BadgeState) => { const p = b.progress(s); return p.have >= p.need; };
export const earnedIds = (s: BadgeState) => BADGES.filter((b) => isEarned(b, s)).map((b) => b.id);

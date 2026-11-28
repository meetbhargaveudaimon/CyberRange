/** Pure gamification rules: XP → level → rank. Kept free of React so it is easy to test and reuse in the backend later. */

export interface Rank { name: string; from: number; tagline: string }

export const RANKS: Rank[] = [
  { name: 'Rookie', from: 1, tagline: 'Everyone starts here.' },
  { name: 'Scout', from: 3, tagline: 'You know your way around the basics.' },
  { name: 'Operator', from: 5, tagline: 'Comfortable in a terminal.' },
  { name: 'Specialist', from: 8, tagline: 'You have a real skill set.' },
  { name: 'Hunter', from: 11, tagline: 'You find what others miss.' },
  { name: 'Architect', from: 15, tagline: 'You design secure systems.' },
  { name: 'Legend', from: 20, tagline: 'The top of the range.' },
];

/** Total XP needed to reach level n (level 1 = 0, level 2 = 100, level 3 = 300, level 4 = 600…). */
export const xpToReach = (level: number) => 50 * (level - 1) * level;

export function levelFor(xp: number) {
  let level = 1;
  while (xp >= xpToReach(level + 1)) level++;
  const start = xpToReach(level);
  const next = xpToReach(level + 1);
  return { level, into: xp - start, span: next - start, pct: Math.round(((xp - start) / (next - start)) * 100), toNext: next - xp };
}

export function rankFor(level: number): Rank {
  return [...RANKS].reverse().find((r) => level >= r.from) ?? RANKS[0];
}

export function nextRank(level: number): Rank | undefined {
  return RANKS.find((r) => r.from > level);
}

export const DAILY_GOAL = 50;
export const STREAK_MILESTONES = [3, 7, 14, 30];

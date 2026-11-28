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

/** Short, specific nudge for the daily goal. Keeps to facts: what is left and what it protects. */
export function goalMessage(todayXp: number, streak: number, goal = DAILY_GOAL): string {
  const left = goal - todayXp;
  if (left <= 0) return todayXp > goal ? `Goal reached. Your streak is safe, and you have ${todayXp - goal} bonus XP today.` : 'Goal reached. Your streak is safe.';
  if (todayXp === 0) return streak > 0 ? `Earn ${goal} XP today to keep your ${streak}-day streak.` : `Earn ${goal} XP today to start a streak.`;
  if (todayXp * 2 >= goal) return `Almost there. ${left} XP to go.`;
  return `Good start. ${left} XP to go.`;
}

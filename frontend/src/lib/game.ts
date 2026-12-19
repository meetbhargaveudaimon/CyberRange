/**
 * Ranks: which rank name a LEVEL belongs to. Levels, XP and the daily goal all come from the server
 * (see lib/xpView.ts); nothing here works a level out from XP.
 */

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

export function rankFor(level: number): Rank {
  return [...RANKS].reverse().find((r) => level >= r.from) ?? RANKS[0];
}

export function nextRank(level: number): Rank | undefined {
  return RANKS.find((r) => r.from > level);
}

/**
 * CTF demo points. These are points on the demo scoreboard only: they are not XP, they are kept in this
 * browser, and nothing in the backend reads them. The rules are kept here, away from React, so the number
 * on the page can be tested.
 */

/** Points taken off a flag when its hint was shown before it was solved. */
export const HINT_COST_POINTS = 10;

/** What a solved flag is worth: its points, less the hint cost if the hint was shown. Never below 0. */
export function pointsEarned(points: number, hinted: boolean): number {
  return Math.max(0, points - (hinted ? HINT_COST_POINTS : 0));
}

/**
 * What one challenge's points tag shows. `points` is always the number that counts on the scoreboard for this
 * challenge as things stand: solved means "earned" (after any hint cost), unsolved means "available" (what a
 * solve would earn now, so a hint that was already shown is already taken off). `base` is the full value.
 */
export interface PointsDisplay { state: 'available' | 'earned'; points: number; base: number; hintDeducted: number }

export function pointsDisplay(base: number, solved: boolean, hinted: boolean): PointsDisplay {
  const points = pointsEarned(base, hinted);
  return { state: solved ? 'earned' : 'available', points, base, hintDeducted: base - points };
}

/** One plain sentence explaining a hint deduction, or null when nothing was deducted. */
export function pointsNote(d: PointsDisplay): string | null {
  if (d.hintDeducted === 0) return null;
  return d.state === 'earned'
    ? `Earned ${d.points} of ${d.base} points: ${d.hintDeducted} deducted for using the hint.`
    : `The hint is shown, so a solve now earns ${d.points} of ${d.base} points.`;
}

/** The scoreboard total: the sum over solved flags only. A hint on a flag that is not solved costs nothing yet. */
export function ctfScore(challenges: ReadonlyArray<{ id: string; points: number }>, solved: readonly string[], hinted: readonly string[]): number {
  return challenges
    .filter((c) => solved.includes(c.id))
    .reduce((total, c) => total + pointsEarned(c.points, hinted.includes(c.id)), 0);
}

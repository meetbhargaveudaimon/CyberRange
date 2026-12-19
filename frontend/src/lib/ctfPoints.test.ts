import { describe, expect, it } from 'vitest';
import { HINT_COST_POINTS, ctfScore, pointsDisplay, pointsEarned, pointsNote } from './ctfPoints';

const flags = [
  { id: 'a', points: 50 },
  { id: 'b', points: 75 },
  { id: 'c', points: 5 },
];

describe('pointsEarned', () => {
  it('is the full points without a hint', () => expect(pointsEarned(50, false)).toBe(50));
  it('takes the hint cost off when the hint was shown', () => expect(pointsEarned(50, true)).toBe(50 - HINT_COST_POINTS));
  it('never goes below zero', () => expect(pointsEarned(5, true)).toBe(0));
  it('hint cost is 10 points', () => expect(HINT_COST_POINTS).toBe(10));
});

describe('ctfScore', () => {
  it('is 0 with nothing solved', () => expect(ctfScore(flags, [], [])).toBe(0));
  it('sums solved flags only', () => expect(ctfScore(flags, ['a', 'b'], [])).toBe(125));
  it('subtracts the hint cost for a solved flag that used its hint', () => expect(ctfScore(flags, ['a', 'b'], ['b'])).toBe(50 + 65));
  it('ignores a hint on a flag that is not solved', () => expect(ctfScore(flags, ['a'], ['b'])).toBe(50));
  it('ignores ids that are not challenges', () => expect(ctfScore(flags, ['zzz'], ['zzz'])).toBe(0));
  it('floors each flag at 0 rather than going negative', () => expect(ctfScore(flags, ['c'], ['c'])).toBe(0));
});

describe('pointsDisplay: what a challenge shows', () => {
  it('unsolved, no hint: the full points, "available"', () => {
    expect(pointsDisplay(75, false, false)).toEqual({ state: 'available', points: 75, base: 75, hintDeducted: 0 });
  });
  it('solved, no hint: the full points, "earned"', () => {
    expect(pointsDisplay(75, true, false)).toEqual({ state: 'earned', points: 75, base: 75, hintDeducted: 0 });
  });
  it('solved with the hint: the points actually earned, 10 less', () => {
    expect(pointsDisplay(75, true, true)).toEqual({ state: 'earned', points: 65, base: 75, hintDeducted: 10 });
  });
  it('unsolved with the hint already shown: what a solve would earn now', () => {
    expect(pointsDisplay(75, false, true)).toEqual({ state: 'available', points: 65, base: 75, hintDeducted: 10 });
  });
  it('the deduction is only what was really taken off when the floor applies', () => {
    expect(pointsDisplay(5, true, true)).toEqual({ state: 'earned', points: 0, base: 5, hintDeducted: 5 });
  });
  it('the earned values of the solved challenges add up to the scoreboard', () => {
    const solved = ['a', 'b'], hinted = ['b', 'c'];
    const shown = flags.filter((f) => solved.includes(f.id)).map((f) => pointsDisplay(f.points, true, hinted.includes(f.id)).points);
    expect(shown.reduce((a, b) => a + b, 0)).toBe(ctfScore(flags, solved, hinted));
  });
});

describe('pointsNote', () => {
  it('says nothing when no hint cost was taken', () => {
    expect(pointsNote(pointsDisplay(75, false, false))).toBeNull();
    expect(pointsNote(pointsDisplay(75, true, false))).toBeNull();
  });
  it('explains the deduction on a solved challenge', () => {
    expect(pointsNote(pointsDisplay(75, true, true))).toBe('Earned 65 of 75 points: 10 deducted for using the hint.');
  });
  it('explains the lower value on an unsolved challenge whose hint is shown', () => {
    expect(pointsNote(pointsDisplay(75, false, true))).toBe('The hint is shown, so a solve now earns 65 of 75 points.');
  });
});

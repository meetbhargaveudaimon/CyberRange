import { describe, expect, it } from 'vitest';
import dashboardSrc from './Dashboard.tsx?raw';
import otherSrc from './Other.tsx?raw';
import badgesSrc from '../lib/badges.ts?raw';
import gateSrc from '../components/XpGate.tsx?raw';
import gameSrc from '../components/game.tsx?raw';
import recentSrc from '../components/RecentXp.tsx?raw';

/**
 * Source guard for Step 14: the Dashboard, Profile, Achievements and the badge rules must not go back to the
 * temporary adapter, to client-side XP maths or to invented XP amounts. (noLocalXp.guard.test.ts is the repo-wide version.)
 * The files are read as text with Vite's `?raw` import, so no Node type package is needed.
 */
const other = otherSrc;
const between = (src: string, from: string, to: string) => src.slice(src.indexOf(from), src.indexOf(to));
const profileAndBadges = between(other, 'export function Achievements', 'const Row = ');

const FORBIDDEN: Array<[RegExp, string]> = [
  [/context\/game['"]/, 'the temporary adapter (context/game)'],
  [/useGame\b/, 'useGame'],
  [/\blevelFor\b/, 'levelFor (client-side level maths)'],
  [/\bDAILY_GOAL\b/, 'the built-in DAILY_GOAL'],
  [/\bgoalMessage\b/, 'the old goalMessage wording'],
  [/\bXpTag\b/, 'XpTag (invented XP amounts)'],
  [/\.freezes?\b|freeze/i, 'streak freezes (none exist)'],
  [/localStorage|sessionStorage/, 'browser storage'],
];

describe('server-authoritative pages', () => {
  const files: Array<[string, string]> = [
    ['pages/Dashboard.tsx', dashboardSrc],
    ['Profile and Achievements in pages/Other.tsx', profileAndBadges],
    ['lib/badges.ts', badgesSrc],
    ['components/RecentXp.tsx', recentSrc],
    ['components/XpGate.tsx', gateSrc],
  ];

  it.each(files)('%s has no adapter, client XP maths, XpTag, freeze or storage', (_name, src) => {
    for (const [re, what] of FORBIDDEN) expect(src, `found ${what}`).not.toMatch(re);
  });

  it('the guard actually sees the code it is meant to guard', () => {
    expect(profileAndBadges).toContain('export function Profile');
    expect(profileAndBadges).toContain('RecentXp');
    expect(profileAndBadges).not.toContain('export function SettingsPage');
  });

  it('WeekRow and DailyGoal take their numbers from the summary and read no clock of their own', () => {
    const block = between(gameSrc, 'export function WeekRow', '/** "2 of 5 activities');
    expect(block).toContain('weekDays(summary');
    expect(block).toContain('dailyGoalMessage(summary)');
    expect(block).not.toMatch(/Date\.now|getDay\(\)|useState/);
    expect(block).not.toMatch(/\b50\b/);
  });
});

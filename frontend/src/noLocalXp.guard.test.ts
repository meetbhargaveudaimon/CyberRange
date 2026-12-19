import { describe, expect, it } from 'vitest';

/**
 * Repo-wide source guard (Step 15). XP, levels and the daily goal belong to the server. This test reads every
 * non-test source file under src/ as text (Vite's `?raw` glob, so no Node type package is needed) and fails if
 * any of the old browser-side XP machinery comes back:
 *
 *  - the temporary GameContext adapter (context/game, useGame, gameFromServer) or its award() calls;
 *  - client-side level maths (levelFor, xpToReach), the built-in daily goal or streak milestones;
 *  - the RankBadge `xp` form, "+N XP" literals, XpTag outside its own file;
 *  - browser storage outside the three files that are allowed to use it;
 *  - the old "cr-game" storage key outside the one place that deletes it;
 *  - streak freezes;
 *  - any mention of XP in the demo pages (Academy, Quiz, Labs, CTF).
 *
 * Comments are removed before scanning, so a comment may explain what was removed.
 */

const RAW = import.meta.glob<string>('./**/*.{ts,tsx}', { query: '?raw', import: 'default', eager: true });

const isTestOrFixture = (path: string) => /\.(test|fixtures)\.(ts|tsx)$/.test(path) || path.endsWith('.guard.test.ts');
const stripComments = (src: string) => src.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '$1');

const FILES = Object.entries(RAW)
  .filter(([path]) => !isTestOrFixture(path))
  .map(([path, src]) => ({ path: path.replace(/^\.\//, ''), code: stripComments(src) }));

const where = (re: RegExp) => FILES.filter((f) => re.test(f.code)).map((f) => f.path);

describe('the guard sees the source it is meant to guard', () => {
  it('reads the app, not just a few files', () => {
    const paths = FILES.map((f) => f.path);
    expect(FILES.length).toBeGreaterThan(40);
    for (const p of ['pages/Academy.tsx', 'pages/Quiz.tsx', 'pages/Labs.tsx', 'pages/CTF.tsx', 'pages/Other.tsx', 'pages/Landing.tsx', 'components/game.tsx', 'lib/demoProgress.ts', 'context/XpContext.tsx']) {
      expect(paths, `missing ${p}`).toContain(p);
    }
  });

  it('skips tests and fixtures', () => {
    expect(FILES.some((f) => /\.test\.|\.fixtures\./.test(f.path))).toBe(false);
  });

  it('the comment stripper removes comments and keeps code and URLs', () => {
    expect(stripComments('a(); // award(1)\nb();')).not.toContain('award');
    expect(stripComments('/* levelFor */ c();')).not.toContain('levelFor');
    expect(stripComments("const u = 'https://x.y/award(';")).toContain('award(');
  });
});

describe('no browser-side XP machinery', () => {
  it('the temporary adapter is gone', () => {
    expect(Object.keys(RAW)).not.toContain('./context/game.ts');
    expect(where(/context\/game['"]/)).toEqual([]);
    expect(where(/\buseGame\b|\bgameFromServer\b|\bGameApi\b|\bGameContext\b/)).toEqual([]);
  });

  it('nothing calls award()', () => {
    expect(where(/\baward\s*\(/)).toEqual([]);
  });

  it('there is no client-side level maths, built-in daily goal or milestone list', () => {
    expect(where(/\blevelFor\b|\bxpToReach\b|\bDAILY_GOAL\b|\bSTREAK_MILESTONES\b|\bgoalMessage\b|\bHINT_COST\b/)).toEqual([]);
  });

  it('RankBadge is never given xp, only the server\'s level and pct', () => {
    expect(where(/<RankBadge\b[^>]*\bxp\s*=/)).toEqual([]);
    expect(where(/\bxp\s*:\s*number\s*\}\s*\|/)).toEqual([]);
    const props = FILES.find((f) => f.path === 'components/game.tsx')!.code.match(/RankBadgeProps\s*=[^;]*;/)?.[0] ?? '';
    expect(props).toContain('level: number');
    expect(props, 'RankBadgeProps must not take xp').not.toMatch(/\bxp\b/);
  });

  it('no "+N XP" literal is written anywhere in the app', () => {
    expect(where(/\+\s?\d+\s?XP\b/)).toEqual([]);
  });

  it('XpTag exists only in its own file, so no page can show an invented XP amount', () => {
    expect(where(/\bXpTag\b/)).toEqual(['components/game.tsx']);
  });

  it('there are no streak freezes', () => {
    expect(where(/freeze/i)).toEqual([]);
  });
});

describe('browser storage stays in the files that own it', () => {
  it('localStorage is used only for the demo progress and the theme', () => {
    expect(where(/\blocalStorage\b/).sort()).toEqual(['context/ThemeContext.tsx', 'lib/demoProgress.ts']);
  });

  it('sessionStorage is used only for the sign-in token', () => {
    expect(where(/\bsessionStorage\b/)).toEqual(['lib/session.ts']);
  });

  it('the old "cr-game" key appears only where it is deleted', () => {
    expect(where(/cr-game/)).toEqual(['lib/demoProgress.ts']);
  });
});

describe('demo pages never mention XP', () => {
  it.each(['pages/Academy.tsx', 'pages/Quiz.tsx', 'pages/Labs.tsx', 'pages/CTF.tsx', 'lib/ctfPoints.ts', 'components/DemoNotice.tsx'])('%s', (path) => {
    const file = FILES.find((f) => f.path === path);
    expect(file, `missing ${path}`).toBeDefined();
    // DemoNotice is the one place allowed to say it: its whole job is to say "earns no XP".
    const code = path === 'components/DemoNotice.tsx' ? file!.code.replace(/earns no XP\./, '') : file!.code;
    expect(code).not.toMatch(/\bXP\b/);
  });

  it('demo pages import no XP hook or context', () => {
    for (const path of ['pages/Academy.tsx', 'pages/Quiz.tsx', 'pages/Labs.tsx', 'pages/CTF.tsx']) {
      const code = FILES.find((f) => f.path === path)!.code;
      expect(code, path).not.toMatch(/context\/xp['"]|useXp\b|api\/xp|useXpHistory/);
    }
  });
});

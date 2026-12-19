import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { UserResponse, UserRole, XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER, XP_GOAL_MET, XP_STREAK_AT_RISK } from '../api/xp.fixtures';
import { AuthContext, type AuthCtx } from '../context/auth';
import { DemoProgressContext, type DemoProgressCtx } from '../context/demo';
import { XpContext, type XpCtx } from '../context/xp';
import type { ResourceFailure, ResourceView } from '../lib/xpState';
import Dashboard from './Dashboard';
import { Achievements, Profile } from './Other';

/**
 * Whole-page render tests (Node, no DOM, so effects and clicks do not run). They check what each page draws for each
 * state the server data can be in. The important rule: an unknown value is never drawn as 0.
 */

const FAILURE: ResourceFailure = { kind: 'server', message: 'Something went wrong on our side. Please try again.' };
const ready = (data: XpSummary, failure: ResourceFailure | null = null): ResourceView<XpSummary> => ({ kind: 'ready', data, fetchedAt: Date.parse('2026-12-16T05:00:00Z'), refreshing: false, failure });
const LOADING: ResourceView<XpSummary> = { kind: 'loading' };
const ERROR: ResourceView<XpSummary> = { kind: 'error', failure: FAILURE };
const NA: ResourceView<XpSummary> = { kind: 'not_applicable' };

const mkUser = (role: UserRole): UserResponse => ({ id: 'u1', full_name: 'Test Learner', email: 't@e.co', role, is_active: true, created_at: '' });
const authFor = (user: UserResponse): AuthCtx => ({ user, token: 'tok', isAuthenticated: true, isLoading: false, login: async () => user, register: async () => ({ status: 'created_only', user }), logout: () => {} });
const demoCtx = (over: Partial<DemoProgressCtx> = {}): DemoProgressCtx => ({ solved: [], hinted: [], done: [], markDone: () => false, solveChallenge: () => false, takeHint: () => false, reset: () => {}, ...over });

function page(el: React.ReactElement, view: ResourceView<XpSummary>, { role = 'learner' as UserRole, demo = demoCtx() } = {}) {
  const xp: XpCtx = { view, refresh: vi.fn(async () => {}), refreshIfStale: vi.fn(async () => {}) };
  return renderToString(
    <AuthContext.Provider value={authFor(mkUser(role))}><XpContext.Provider value={xp}><DemoProgressContext.Provider value={demo}>
      <MemoryRouter>{el}</MemoryRouter>
    </DemoProgressContext.Provider></XpContext.Provider></AuthContext.Provider>,
  ).replace(/<!-- -->/g, '');
}
const dash = (v: ResourceView<XpSummary>, o?: Parameters<typeof page>[2]) => page(<Dashboard />, v, o);
const prof = (v: ResourceView<XpSummary>, o?: Parameters<typeof page>[2]) => page(<Profile />, v, o);
const badges = (v: ResourceView<XpSummary>, o?: Parameters<typeof page>[2]) => page(<Achievements />, v, o);

/** What would be a wrong "zero" if drawn while the real value is unknown. */
const ZEROS = [/Level 1 · 0 XP/, /0-day streak/, /\b0 \/ 50 XP/, /0<span class="text-sm font-semibold text-muted"> \/ 50/, /100 XP to level 2/, /Streak safe/];

describe('Dashboard', () => {
  it.each([['loading', LOADING], ['error', ERROR], ['not applicable', NA]] as const)('%s: no XP numbers or zeros are drawn', (_n, view) => {
    const html = dash(view);
    for (const z of ZEROS) expect(html).not.toMatch(z);
    expect(html).not.toContain('-day streak');
    expect(html).not.toContain('Daily goal');
    expect(html).toContain('Pick up where you left off.');
    expect(html).toContain('Introduction to Networking'); // the rest of the page still works
  });

  it('loading: a skeleton card, announced as busy', () => {
    const html = dash(LOADING);
    expect(html).toContain('aria-label="Loading your progress"');
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain('skeleton');
  });

  it('error: "XP unavailable" with the reason and Retry, in the progress card', () => {
    const html = dash(ERROR);
    expect(html).toContain('XP unavailable');
    expect(html).toContain(FAILURE.message);
    expect(html).toContain('aria-label="XP unavailable. Retry"');
  });

  it('instructor or admin: a note that XP belongs to learner accounts, and no Retry', () => {
    const html = dash(NA, { role: 'instructor' });
    expect(html).toContain('XP, levels and streaks are tracked for learner accounts');
    expect(html).not.toContain('Retry');
  });

  it('ready, brand-new learner: the real zeros, with the corrected wording', () => {
    const html = dash(ready(XP_FRESH_LEARNER));
    expect(html).toContain('Rookie');
    expect(html).toContain('Level 1 · 0 XP');
    expect(html).toContain('100 XP to level 2 · next rank Scout at level 3');
    expect(html).toContain('0-day streak');
    expect(html).toContain('Earn any XP today to start a streak.'); // page subtitle
    expect(html).toContain('Earn any XP today to start a streak. Daily goal: 50 XP.');
  });

  it('ready, XP earned today: server level, XP, streak, goal and week row', () => {
    const html = dash(ready(XP_ACTIVE_TODAY));
    expect(html).toContain('Level 2 · 130 XP');
    expect(html).toContain('170 XP to level 3');
    expect(html).toContain('3-day streak');
    expect(html).toContain('25<span class="text-sm font-semibold text-muted"> / 50 XP</span>');
    expect(html).toContain('Streak kept for today. Anything more is a bonus.');
    expect(html).toContain('Wednesday, XP earned, today'); // the week is anchored to when the data was fetched
  });

  it('ready: the rank badge ring shows the server\'s progress to the next level', () => {
    // 130 XP: 30 of the 200 XP in level 2 is 15%.
    expect(dash(ready(XP_ACTIVE_TODAY))).toMatch(/Level 2, \w+, 15% to the next level/);
  });

  it('ready, streak waiting: says any XP keeps it, and today is pending', () => {
    const html = dash(ready(XP_STREAK_AT_RISK));
    expect(html).toContain('Your 3-day streak is waiting. Earn any XP today to keep it.');
    expect(html).toContain('Wednesday, today, no XP yet');
  });

  it('ready, goal met: shown from the server flag', () => {
    expect(dash(ready(XP_GOAL_MET))).toContain('Daily goal reached. Your streak is safe, and you have 10 bonus XP today.');
  });

  it('refresh failed: the last numbers stay and a Retry note appears', () => {
    const html = dash(ready(XP_ACTIVE_TODAY, FAILURE));
    expect(html).toContain('Level 2 · 130 XP');
    expect(html).toContain('Couldn’t refresh');
  });

  it('has no freeze line, no invented XP tags, no hero XP pill and no "quickest way" suggestion in any state', () => {
    for (const v of [LOADING, ERROR, NA, ready(XP_FRESH_LEARNER), ready(XP_ACTIVE_TODAY)]) {
      const html = dash(v);
      expect(html).not.toMatch(/freeze/i);
      expect(html).not.toMatch(/quickest/i);
      expect(html).not.toMatch(/\+\d+ XP/);
      expect(html).not.toMatch(/ever-?\s?XP|reach your daily goal/i);
    }
  });

  it('labels demo content: next steps, roadmap progress and skills are marked Demo and say they earn no XP', () => {
    const html = dash(ready(XP_ACTIVE_TODAY));
    expect(html).toContain('Next steps');
    expect(html).toContain('Suggested demo activities. They earn no XP yet.');
    expect(html).toContain('Demo content'); // the hero pill that replaced "+40 XP"
    expect((html.match(/>Demo</g) ?? []).length).toBeGreaterThanOrEqual(3);
    expect(html).toContain('modules marked complete');
    expect(html).toContain('not verified progress on your account');
    expect(html).not.toContain('modules completed');
  });

  it('demo checklists never change the XP numbers', () => {
    const html = dash(ready(XP_FRESH_LEARNER), { demo: demoCtx({ done: ['lesson:m1', 'lab:linux-basics'], solved: ['c1', 'c2', 'c3'] }) });
    expect(html).toContain('Level 1 · 0 XP');
    expect(html).toContain('0-day streak');
  });
});

describe('valid markup in every state', () => {
  // The browser run found a loading skeleton (<div>) inside a <p> on Profile; React warns about that in the console, but
  // renderToString does not, so check the HTML itself: a <p> must not contain a block element.
  const BLOCK_IN_P = /<p\b[^>]*>(?:(?!<\/p>).)*?<(?:div|ul|ol|section|h[1-6])\b/s;
  const states: Array<[string, ResourceView<XpSummary>, UserRole]> = [
    ['loading', LOADING, 'learner'], ['error', ERROR, 'learner'], ['not applicable', NA, 'instructor'],
    ['ready', ready(XP_ACTIVE_TODAY), 'learner'], ['refresh failed', ready(XP_ACTIVE_TODAY, FAILURE), 'learner'],
  ];
  for (const [name, Page] of [['Dashboard', Dashboard], ['Profile', Profile], ['Badges', Achievements]] as const) {
    it.each(states)(`${name}, %s: no block element inside a <p>`, (_s, view, role) => {
      expect(page(<Page />, view, { role })).not.toMatch(BLOCK_IN_P);
    });
  }
});

describe('Dashboard "Almost unlocked"', () => {
  const section = (html: string) => html.slice(html.indexOf('Almost unlocked'), html.indexOf('Skill development'));

  it('loading: a placeholder for the streak and level badges, and no server badge is shown at 0', () => {
    const s = section(dash(LOADING));
    expect(s).toContain('aria-label="Loading streak and level badges"');
    expect(s).not.toContain('On fire');
    expect(s).not.toContain('Operator');
  });

  it('error: only demo badges, plus a line saying the rest is unavailable', () => {
    const s = section(dash(ERROR));
    expect(s).toContain('Streak and level badges are unavailable until XP loads.');
    expect(s).not.toContain('On fire');
  });

  it.each([['loading', LOADING], ['error', ERROR], ['not applicable', NA]] as const)(
    '%s: an unknown server badge is never listed, even when no demo badge is left to fill the top 3', (_n, view) => {
      // Every demo badge earned, so the list has room: a badge with unknown numbers would be the only thing left to show.
      const allDemoEarned = demoCtx({ solved: ['c1', 'c2', 'c3'], done: ['lesson:m1', 'quiz-perfect:net-intro', 'lab:linux-basics'] });
      const s = section(dash(view, { demo: allDemoEarned }));
      for (const title of ['On fire', 'Week warrior', 'Operator']) expect(s).not.toContain(title);
      expect(s).not.toMatch(/undefined|NaN/);
    });

  it('ready: server badges appear with server numbers; demo badges are tagged Demo', () => {
    const s = section(dash(ready(XP_ACTIVE_TODAY), { demo: demoCtx({ solved: ['c1'] }) }));
    expect(s).toContain('Operator'); // level 2 of 5
    expect(s).toContain('2/5');
    expect(s).toContain('Flag hunter'); // 1 of 3 flags, a demo badge
    expect(s).toMatch(/Flag hunter<span[^>]*>Demo<\/span>/);
  });
});

describe('Profile', () => {
  it.each([['loading', LOADING], ['error', ERROR]] as const)('%s: no XP, streak or badge number is drawn', (_n, view) => {
    const html = prof(view);
    expect(html).not.toMatch(/· Level \d/); // "Rookie · Level 1" (the ladder's own "Level 1+" is fixed reference text, not account data)
    expect(html).not.toMatch(/XP to level/);
    expect(html).not.toMatch(/>0 days?</);
    expect(html).not.toMatch(/>0\/8</);
    expect(html).not.toContain('You are here');
    expect(html).toContain('Test Learner'); // account details are not XP and stay
  });

  it('rank ladder: no rank is dashed as "not reached" while the level is unknown, and ranks above the level are once it is known', () => {
    // Scoped to the ladder: the "XP unavailable" note above it is itself a dashed box.
    const ladder = (html: string) => html.slice(html.indexOf('Rank ladder'), html.indexOf('Learning profile'));
    for (const v of [LOADING, ERROR]) expect(ladder(prof(v))).not.toContain('border-dashed');
    expect(ladder(prof(ready(XP_ACTIVE_TODAY)))).toContain('border-dashed'); // level 2: higher ranks are not reached
  });

  it('loading: skeletons for the badge, the level bar and the stat cards', () => {
    const html = prof(LOADING);
    expect(html).toContain('aria-label="Loading your level"');
    expect(html).toContain('aria-label="Loading recent XP"');
    expect((html.match(/aria-label="Loading"/g) ?? []).length).toBe(3); // Total XP, streak, badges
  });

  it('error: unavailable note with Retry; the stat cards show a dash that screen readers hear as unavailable', () => {
    const html = prof(ERROR);
    expect(html).toContain('XP unavailable');
    expect(html).toContain(FAILURE.message);
    expect(html).toContain('–<span class="sr-only"> unavailable</span>');
  });

  it('instructor: no XP cards and no Recent XP; a note says why', () => {
    const html = prof(NA, { role: 'instructor' });
    expect(html).toContain('XP, levels and streaks are tracked for learner accounts');
    expect(html).not.toContain('Total XP');
    expect(html).not.toContain('Current streak');
    expect(html).not.toContain('Recent XP');
    expect(html).toContain('Flags captured (demo)');
  });

  it('ready, brand-new learner: the real zeros', () => {
    const html = prof(ready(XP_FRESH_LEARNER));
    expect(html).toContain('Rookie · Level 1');
    expect(html).toContain('100 XP to level 2');
    expect(html).toContain('>0</p><p class="text-sm text-muted">Total XP');
    expect(html).toContain('0 days');
    expect(html).toContain('0/8');
    expect(html).toContain('You are here');
  });

  it('ready: server XP, streak, level, and the badge count from server and demo badges together', () => {
    const html = prof(ready({ ...XP_ACTIVE_TODAY, streak_days: 7, level: 5 }), { demo: demoCtx({ solved: ['c1'], done: ['lesson:m1'] }) });
    expect(html).toContain('Level 5');
    expect(html).toContain('7 days');
    // on-fire, week-warrior, operator (server) + first-steps, first-flag (demo)
    expect(html).toContain('5/8');
    expect(html).toContain('>1</p><p class="text-sm text-muted">Flags captured (demo)');
  });

  it('uses the singular for a 1-day streak', () => {
    expect(prof(ready({ ...XP_ACTIVE_TODAY, streak_days: 1 }))).toContain('1 day<');
  });

  it('has a Recent XP card that starts as a loading state (the list itself is tested on its own)', () => {
    expect(prof(ready(XP_ACTIVE_TODAY))).toContain('Recent XP');
  });

  it('marks the "Learning profile" block as sample data and takes nothing from the account into it', () => {
    const html = prof(ready(XP_ACTIVE_TODAY));
    expect(html).toContain('Learning profile');
    expect(html).toContain('Sample values for the demo. They are not read from your account.');
    expect(html).not.toContain('>Role<'); // the hard-coded "Learner" row is gone
  });

  it('refresh failed: last numbers stay with a Retry note', () => {
    const html = prof(ready(XP_ACTIVE_TODAY, FAILURE));
    expect(html).toContain('Level 2');
    expect(html).toContain('Couldn’t refresh');
  });
});

describe('Achievements (Badges)', () => {
  const card = (html: string, title: string) => { const i = html.indexOf(`>${title}</h2>`); return html.slice(i, html.indexOf('</div></div>', i)); };

  it('ready: streak and level badges from the server, activity badges tagged Demo', () => {
    const html = badges(ready({ ...XP_ACTIVE_TODAY, streak_days: 3, level: 2 }), { demo: demoCtx({ solved: ['c1'] }) });
    expect(html).toContain('2 of 8 earned'); // on-fire (server) + flag captured (demo)
    expect(card(html, 'On fire')).toContain('Earned');
    expect(card(html, 'Operator')).toContain('2 of 5');
    expect((html.match(/>Demo</g) ?? []).length).toBe(5); // the five demo badges
    expect(html).toContain('Badges marked Demo come from demo activities stored in this browser.');
  });

  it('loading: server badges show a loading placeholder, never "0 of N"', () => {
    const html = badges(LOADING);
    expect(card(html, 'On fire')).toContain('aria-label="Loading progress"');
    expect(card(html, 'Operator')).not.toMatch(/0 of 5/);
    expect(html).toContain('Loading your streak and level badges.');
    expect(html).not.toContain('of 8 earned');
  });

  it('error: server badges say unavailable, with a Retry above the grid', () => {
    const html = badges(ERROR);
    expect(card(html, 'Week warrior')).toContain('Unavailable until XP loads.');
    expect(html).toContain('Streak and level badges unavailable');
    expect(html).toContain('aria-label="Streak and level badges unavailable. Retry"');
    expect(card(html, 'First steps')).toContain('0 of 1'); // demo badges are real demo values and stay
  });

  it('instructor: server badges say learner accounts only', () => {
    const html = badges(NA, { role: 'instructor' });
    expect(card(html, 'Operator')).toContain('Learner accounts only.');
    expect(html).toContain('Streak and level badges apply to learner accounts.');
  });

  it('refresh failed: the last badge state stays with a Retry note', () => {
    const html = badges(ready(XP_ACTIVE_TODAY, FAILURE));
    expect(html).toContain('Couldn’t refresh');
    expect(card(html, 'Operator')).toContain('2 of 5');
  });
});

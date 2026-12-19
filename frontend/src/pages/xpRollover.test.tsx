import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../api/errors';
import type { UserResponse, UserRole, XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY } from '../api/xp.fixtures';
import { AuthContext, type AuthCtx } from '../context/auth';
import { DemoProgressContext } from '../context/demo';
import { XpContext, type XpCtx } from '../context/xp';
import { rolloverTimeZone, startRolloverRefresh } from '../lib/dayRollover';
import { FakeClock } from '../lib/fakeClock.fixtures';
import { createResourceController, resourceView, type ResourceView } from '../lib/xpState';
import Dashboard from './Dashboard';

/**
 * The midnight rollover end to end, without React effects or real waiting: the real resource controller, the real
 * scheduler and a fake clock, with the real Dashboard drawn from whatever view the controller ends up in.
 * (The wiring of these same functions inside XpProvider is checked in a real browser.)
 */

const MIN = 60_000, HOUR = 3_600_000, DAY = 86_400_000;
const flush = () => new Promise<void>((r) => setTimeout(r, 0)); // lets the controller's promises settle; the fake clock is separate
const START = '2026-12-17T18:00:00Z'; // Thursday 17 Dec, 23:30 IST

const THURSDAY_SUMMARY: XpSummary = { ...XP_ACTIVE_TODAY }; // 130 XP, 3-day streak, 25 XP today
const FRIDAY_SUMMARY: XpSummary = { ...XP_ACTIVE_TODAY, today_xp: 0, goal_met: false }; // a new day: nothing earned yet, streak still waiting

const user = (role: UserRole): UserResponse => ({ id: 'u1', full_name: 'Test Learner', email: 't@e.co', role, is_active: true, created_at: '' });
const authFor = (u: UserResponse): AuthCtx => ({ user: u, token: 'tok', isAuthenticated: true, isLoading: false, login: async () => u, register: async () => ({ status: 'created_only', user: u }), logout: () => {} });
const drawDashboard = (view: ResourceView<XpSummary>) => renderToString(
  <AuthContext.Provider value={authFor(user('learner'))}>
    <XpContext.Provider value={{ view, refresh: async () => {}, refreshIfStale: async () => {} } as XpCtx}>
      <DemoProgressContext.Provider value={{ solved: [], hinted: [], done: [], markDone: () => false, solveChallenge: () => false, takeHint: () => false, reset: () => {} }}>
        <MemoryRouter><Dashboard /></MemoryRouter>
      </DemoProgressContext.Provider>
    </XpContext.Provider>
  </AuthContext.Provider>,
).replace(/<!-- -->/g, '');

/** A signed-in learner whose summary has loaded, with the rollover timer started exactly as XpProvider's effect does. */
async function learnerOpenAtStart(answers: Array<XpSummary | Error>) {
  const clock = new FakeClock(START);
  const fetcher = vi.fn(async () => {
    const next = answers.shift();
    if (next === undefined) throw new Error('unexpected extra request');
    if (next instanceof Error) throw next;
    return next;
  });
  const controller = createResourceController<XpSummary>(fetcher, () => clock.now());
  const viewNow = () => resourceView(controller.getState(), { userId: 'u1', eligible: true });
  controller.setUser('u1');
  await flush();
  const stop = startRolloverRefresh(rolloverTimeZone(viewNow()), () => { void controller.refresh(); }, clock);
  return { clock, controller, fetcher, viewNow, stop };
}

describe('1. the refresh happens at midnight IST', () => {
  it('no request before midnight or at the stroke of it; one request just after; none for a whole further day until the next midnight', async () => {
    const { clock, fetcher } = await learnerOpenAtStart([THURSDAY_SUMMARY, FRIDAY_SUMMARY, FRIDAY_SUMMARY]);
    expect(fetcher).toHaveBeenCalledTimes(1); // the first load

    clock.advance(29 * MIN + 59_000); // 23:59:59 IST
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(1);

    clock.advance(1_500); // 00:00:00.500 IST on Friday: the margin has not passed
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(1);

    clock.advance(1_000); // 00:00:01.500 IST
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(2);

    clock.advance(23 * HOUR); // Friday 23:00 IST: still before the next midnight, and no polling
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(2);

    clock.advance(HOUR); // Saturday 00:00:01.500 IST
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(3);
    expect(clock.pending).toBe(1);
  });

  it('is a forced refresh: data fetched seconds before midnight is not skipped as "fresh"', async () => {
    const { clock, fetcher, controller } = await learnerOpenAtStart([THURSDAY_SUMMARY, FRIDAY_SUMMARY]);
    clock.advance(30 * MIN - 4_000); // 23:59:56 IST
    await controller.refresh(); // an ordinary refresh just before midnight (request 2)
    expect(fetcher).toHaveBeenCalledTimes(2);
    clock.advance(10_000); // 00:00:06 IST, only 10 s after that fetch
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(3); // would stay at 2 if the rollover used a max-age check
  });
});

describe('2. the week row follows the new weekday after a successful refresh', () => {
  it('Thursday before midnight; Friday (today, no XP yet) after; Thursday stays earned as part of the streak', async () => {
    const { clock, viewNow } = await learnerOpenAtStart([THURSDAY_SUMMARY, FRIDAY_SUMMARY]);
    const before = drawDashboard(viewNow());
    expect(before).toContain('Thursday, XP earned, today');
    expect(before).not.toContain('Friday, today');

    clock.advance(31 * MIN);
    await flush();
    const after = drawDashboard(viewNow());
    expect(after).toContain('Friday, today, no XP yet');
    expect(after).not.toContain('Thursday, XP earned, today');
    expect(after).toContain('Thursday, XP earned');
    // and the numbers on the page are the new response's, not an old one with a new label
    expect(after).toContain('Your 3-day streak is waiting. Earn any XP today to keep it.');
    expect(after).not.toContain('Streak kept for today');
  });

  it('the week row is anchored to the new fetch time, which is after midnight IST', async () => {
    const { clock, viewNow } = await learnerOpenAtStart([THURSDAY_SUMMARY, FRIDAY_SUMMARY]);
    clock.advance(31 * MIN);
    await flush();
    const view = viewNow();
    expect(view.kind === 'ready' && view.fetchedAt >= Date.parse('2026-12-17T18:30:00Z')).toBe(true);
  });
});

describe('3. a failed rollover refresh keeps the last good numbers and shows the refresh-failed state', () => {
  const NETWORK = new ApiError('network', 0, null);

  it('keeps 130 XP and the 3-day streak, shows the "Couldn’t refresh" note, and does not show the full error', async () => {
    const { clock, viewNow } = await learnerOpenAtStart([THURSDAY_SUMMARY, NETWORK]);
    clock.advance(31 * MIN);
    await flush();
    const view = viewNow();
    expect(view.kind).toBe('ready');
    expect(view.kind === 'ready' && view.data).toEqual(THURSDAY_SUMMARY);
    expect(view.kind === 'ready' && view.failure).not.toBeNull();

    const html = drawDashboard(view);
    expect(html).toContain('Level 2 · 130 XP');
    expect(html).toContain('3-day streak');
    expect(html).toContain('Couldn’t refresh');
    expect(html).not.toContain('XP unavailable');
    // The last good data is drawn as it was fetched (Thursday); the note says it may be out of date.
    expect(html).toContain('Thursday, XP earned, today');
  });

  it('the following midnight still tries again, and a successful Retry moves the week row on', async () => {
    const { clock, controller, fetcher, viewNow } = await learnerOpenAtStart([THURSDAY_SUMMARY, NETWORK, FRIDAY_SUMMARY, FRIDAY_SUMMARY]);
    clock.advance(31 * MIN);
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(clock.pending).toBe(1); // a failure does not end the chain

    await controller.refresh(); // the learner presses Retry
    const recovered = drawDashboard(viewNow());
    expect(recovered).toContain('Friday, today, no XP yet');
    expect(recovered).not.toContain('Couldn’t refresh');

    clock.advance(DAY); // and the next midnight refreshes again
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(4);
  });
});

describe('4. no XP requests for instructors, admins or signed-out users', () => {
  const noRequests = async (eligible: boolean, userId: string | null) => {
    const clock = new FakeClock(START);
    const fetcher = vi.fn(async () => THURSDAY_SUMMARY);
    const controller = createResourceController<XpSummary>(fetcher, () => clock.now());
    // useUserResource: only an eligible, signed-in learner is given to the controller.
    controller.setUser(eligible ? userId : null);
    await flush();
    const view = resourceView(controller.getState(), { userId, eligible });
    const stop = startRolloverRefresh(rolloverTimeZone(view), () => { void controller.refresh(); }, clock);
    const pendingAtStart = clock.pending;
    clock.advance(3 * DAY);
    await flush();
    stop();
    return { view, fetcher, pendingAtStart };
  };

  it.each([['instructor', 'u-ina'], ['admin', 'u-ada']] as const)('%s: not applicable, no timer, no request across several midnights', async (_role, id) => {
    const { view, fetcher, pendingAtStart } = await noRequests(false, id);
    expect(view.kind).toBe('not_applicable');
    expect(pendingAtStart).toBe(0);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it('signed out: no timer, no request', async () => {
    const { view, fetcher, pendingAtStart } = await noRequests(false, null);
    expect(view.kind).toBe('signed_out');
    expect(pendingAtStart).toBe(0);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it('even if a timer did fire, a controller with nobody signed in does not request anything', async () => {
    const clock = new FakeClock(START);
    const fetcher = vi.fn(async () => THURSDAY_SUMMARY);
    const controller = createResourceController<XpSummary>(fetcher, () => clock.now());
    startRolloverRefresh('Asia/Kolkata', () => { void controller.refresh(); }, clock); // forced wiring, no user set
    clock.advance(2 * DAY);
    await flush();
    expect(fetcher).not.toHaveBeenCalled();
  });

  it('a learner who signs out or switches account: the cleanup removes the timer and nothing is requested later', async () => {
    const { clock, controller, fetcher, stop } = await learnerOpenAtStart([THURSDAY_SUMMARY]);
    expect(clock.pending).toBe(1);
    stop(); // what the effect cleanup does when the zone goes away (view -> signed_out / loading) or the provider unmounts
    controller.setUser(null);
    expect(clock.pending).toBe(0);
    clock.advance(3 * DAY);
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
});

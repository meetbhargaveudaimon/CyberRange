import { describe, expect, it, vi } from 'vitest';
import type { XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY } from '../api/xp.fixtures';
import { ROLLOVER_MARGIN_MS, msUntilNextDay, rolloverTimeZone, startDayRollover, startRolloverRefresh } from './dayRollover';
import { FakeClock } from './fakeClock.fixtures';
import type { ResourceView } from './xpState';

const SEC = 1000, MIN = 60_000, HOUR = 3_600_000, DAY = 86_400_000;
const IST = 'Asia/Kolkata';
// IST is UTC+05:30, so 00:00 IST on 18 Dec is 18:30Z on 17 Dec.
const IST_MIDNIGHT_18_DEC = '2026-12-17T18:30:00.000Z';

describe('msUntilNextDay: time to the next midnight in the SERVER\'s zone', () => {
  const ms = (iso: string, tz = IST) => msUntilNextDay(Date.parse(iso), tz);

  it('23:59 IST is one minute from midnight', () => expect(ms('2026-12-17T18:29:00Z')).toBe(MIN));
  it('23:59:59.250 IST is 750 ms from midnight', () => expect(ms('2026-12-17T18:29:59.250Z')).toBe(750));
  it('exactly 00:00:00.000 IST is a whole day away, not zero', () => expect(ms(IST_MIDNIGHT_18_DEC)).toBe(DAY));
  it('00:00:00.001 IST is a day minus 1 ms', () => expect(ms('2026-12-17T18:30:00.001Z')).toBe(DAY - 1));
  it('05:30 IST (= 00:00 UTC) is 18.5 hours from midnight', () => expect(ms('2026-12-17T00:00:00Z')).toBe(18.5 * HOUR));

  it('follows the given zone, not the browser\'s or UTC: the same instant has a different midnight elsewhere', () => {
    const t = '2026-12-17T18:29:00Z';
    expect(ms(t, IST)).toBe(MIN);
    expect(ms(t, 'UTC')).toBe(5 * HOUR + 31 * MIN);
    expect(ms(t, 'America/New_York')).toBe(10 * HOUR + 31 * MIN); // 13:29 EST
  });

  it('an unknown zone name falls back to the project zone, as the week row does', () => {
    expect(ms('2026-12-17T18:29:00Z', 'Not/AZone')).toBe(MIN);
  });
});

describe('startDayRollover', () => {
  const setup = (startIso: string, tz = IST) => {
    const clock = new FakeClock(startIso);
    const onRollover = vi.fn();
    const stop = startDayRollover(tz, onRollover, clock);
    return { clock, onRollover, stop };
  };

  it('does nothing before midnight, and not at the stroke of midnight either (it waits a short margin)', () => {
    const { clock, onRollover } = setup('2026-12-17T18:00:00Z'); // 23:30 IST
    clock.advance(29 * MIN + 59 * SEC); // 23:59:59 IST
    expect(onRollover).not.toHaveBeenCalled();
    clock.advance(SEC + ROLLOVER_MARGIN_MS - 1); // one ms before midnight + margin
    expect(onRollover).not.toHaveBeenCalled();
  });

  it('fires once, just after midnight IST', () => {
    const { clock, onRollover } = setup('2026-12-17T18:00:00Z');
    clock.advance(30 * MIN + ROLLOVER_MARGIN_MS); // 00:00:01 IST on 18 Dec
    expect(clock.now()).toBe(Date.parse(IST_MIDNIGHT_18_DEC) + ROLLOVER_MARGIN_MS);
    expect(onRollover).toHaveBeenCalledTimes(1);
  });

  it('is not driven by the browser\'s or UTC\'s midnight', () => {
    const { clock, onRollover } = setup('2026-12-17T20:00:00Z'); // 01:30 IST on 18 Dec, 20:00 UTC on the 17th
    clock.advance(4 * HOUR + 1 * MIN); // 00:01 UTC on the 18th: a UTC-based timer would fire here
    expect(onRollover).not.toHaveBeenCalled();
    clock.advance(18 * HOUR + 30 * MIN); // 18:31Z on the 18th: past the next IST midnight (00:00 IST on the 19th = 18:30Z)
    expect(onRollover).toHaveBeenCalledTimes(1);
  });

  it('reschedules: it fires again the following midnight, and only then (no polling in between)', () => {
    const { clock, onRollover } = setup('2026-12-17T18:00:00Z');
    clock.advance(31 * MIN); // first rollover
    expect(onRollover).toHaveBeenCalledTimes(1);
    clock.advance(23 * HOUR); // a whole day later, almost
    expect(onRollover).toHaveBeenCalledTimes(1);
    clock.advance(HOUR); // past the second midnight
    expect(onRollover).toHaveBeenCalledTimes(2);
    clock.advance(DAY);
    expect(onRollover).toHaveBeenCalledTimes(3);
  });

  it('keeps exactly one timer pending at all times, armed for the next midnight', () => {
    const { clock } = setup('2026-12-17T18:00:00Z');
    expect(clock.pending).toBe(1);
    expect(clock.nextDueAt).toBe(Date.parse(IST_MIDNIGHT_18_DEC) + ROLLOVER_MARGIN_MS);
    clock.advance(31 * MIN);
    expect(clock.pending).toBe(1);
    expect(clock.nextDueAt).toBe(Date.parse(IST_MIDNIGHT_18_DEC) + DAY + ROLLOVER_MARGIN_MS);
  });

  it('stop() cancels the pending timer; nothing fires afterwards, and stopping twice is harmless', () => {
    const { clock, onRollover, stop } = setup('2026-12-17T18:00:00Z');
    stop();
    expect(clock.pending).toBe(0);
    clock.advance(3 * DAY);
    expect(onRollover).not.toHaveBeenCalled();
    expect(() => stop()).not.toThrow();
  });

  it('stop() after a rollover still cancels the next one', () => {
    const { clock, onRollover, stop } = setup('2026-12-17T18:00:00Z');
    clock.advance(31 * MIN);
    stop();
    expect(clock.pending).toBe(0);
    clock.advance(3 * DAY);
    expect(onRollover).toHaveBeenCalledTimes(1);
  });

  it('a timer that fires early (before the day has changed) does not call, and arms again for the real midnight', () => {
    const { clock, onRollover } = setup('2026-12-17T18:00:00Z');
    clock.fireNextNow(); // 23:30 IST: still the 17th
    expect(onRollover).not.toHaveBeenCalled();
    expect(clock.pending).toBe(1);
    clock.advance(31 * MIN);
    expect(onRollover).toHaveBeenCalledTimes(1);
  });

  it('after a long sleep the late timer is one call, then the next midnight (not the missed ones) is armed', () => {
    const { clock, onRollover } = setup('2026-12-17T18:00:00Z'); // Thursday 23:30 IST
    clock.sleep(3 * DAY + 5 * HOUR); // wakes 21 Dec 23:00Z = Monday 04:30 IST
    expect(onRollover).toHaveBeenCalledTimes(1);
    expect(clock.pending).toBe(1);
    const nextMidnight = Date.parse('2026-12-21T18:30:00Z'); // 00:00 IST on Tuesday 22 Dec
    expect(clock.nextDueAt).toBe(nextMidnight + ROLLOVER_MARGIN_MS);
  });

  it('a callback that throws does not end the chain', () => {
    const clock = new FakeClock('2026-12-17T18:00:00Z');
    const onRollover = vi.fn(() => { throw new Error('boom'); });
    startDayRollover(IST, onRollover, clock);
    expect(() => clock.advance(31 * MIN)).toThrow('boom');
    expect(clock.pending).toBe(1); // already armed for the next midnight
  });
});

describe('rolloverTimeZone and startRolloverRefresh: who gets a timer', () => {
  const data = (over: Partial<XpSummary> = {}): XpSummary => ({ ...XP_ACTIVE_TODAY, ...over });
  const ready = (d: XpSummary, failure: { kind: 'server'; message: string } | null = null, refreshing = false): ResourceView<XpSummary> => ({ kind: 'ready', data: d, fetchedAt: 1, refreshing, failure });
  const FAIL = { kind: 'server', message: 'm' } as const;

  it('a ready learner gets the zone the server sent', () => {
    expect(rolloverTimeZone(ready(data()))).toBe('Asia/Kolkata');
    expect(rolloverTimeZone(ready(data({ day_timezone: 'UTC' })))).toBe('UTC');
  });

  it('still a zone while a refresh runs or after one failed (the last good data is still on screen)', () => {
    expect(rolloverTimeZone(ready(data(), null, true))).toBe('Asia/Kolkata');
    expect(rolloverTimeZone(ready(data(), FAIL))).toBe('Asia/Kolkata');
  });

  it.each([
    ['signed out', { kind: 'signed_out' }],
    ['instructor or admin (not applicable)', { kind: 'not_applicable' }],
    ['first load running', { kind: 'loading' }],
    ['first load failed', { kind: 'error', failure: FAIL }],
  ] as Array<[string, ResourceView<XpSummary>]>)('%s: no zone, so no timer', (_n, view) => {
    expect(rolloverTimeZone(view)).toBeNull();
  });

  it('no zone: startRolloverRefresh sets no timer, ever, and its cleanup is safe', () => {
    const clock = new FakeClock('2026-12-17T18:00:00Z');
    const refresh = vi.fn();
    const stop = startRolloverRefresh(null, refresh, clock);
    expect(clock.pending).toBe(0);
    clock.advance(5 * DAY);
    expect(refresh).not.toHaveBeenCalled();
    expect(() => stop()).not.toThrow();
  });

  it('with a zone it refreshes after midnight, and the cleanup stops it', () => {
    const clock = new FakeClock('2026-12-17T18:00:00Z');
    const refresh = vi.fn();
    const stop = startRolloverRefresh('Asia/Kolkata', refresh, clock);
    clock.advance(31 * MIN);
    expect(refresh).toHaveBeenCalledTimes(1);
    stop();
    clock.advance(2 * DAY);
    expect(refresh).toHaveBeenCalledTimes(1);
  });
});

import type { RolloverClock } from './dayRollover';

/** A clock for tests: time only moves when the test moves it, and timers run exactly when they come due. */
export class FakeClock implements RolloverClock {
  private t: number;
  private nextId = 1;
  private timers = new Map<number, { at: number; fn: () => void }>();

  constructor(startIso: string) { this.t = Date.parse(startIso); }

  now() { return this.t; }
  setTimer(fn: () => void, ms: number) { const id = this.nextId++; this.timers.set(id, { at: this.t + ms, fn }); return id; }
  clearTimer(handle: unknown) { this.timers.delete(handle as number); }

  /** How many timers are waiting. */
  get pending() { return this.timers.size; }
  /** When the next timer is due, or null. */
  get nextDueAt() { return [...this.timers.values()].reduce<number | null>((m, x) => (m === null || x.at < m ? x.at : m), null); }

  private takeDue(limit: number) {
    let best: [number, { at: number; fn: () => void }] | null = null;
    for (const entry of this.timers) if (entry[1].at <= limit && (best === null || entry[1].at < best[1].at)) best = entry;
    if (best) this.timers.delete(best[0]);
    return best?.[1] ?? null;
  }

  /** Moves time forward, running every timer at the moment it comes due, in order. */
  advance(ms: number) {
    const end = this.t + ms;
    for (let due = this.takeDue(end); due; due = this.takeDue(end)) { this.t = Math.max(this.t, due.at); due.fn(); }
    this.t = end;
  }

  /** A sleeping computer: time passes with no timers running, then every timer that is now late fires once, late. */
  sleep(ms: number) {
    this.t += ms;
    for (let due = this.takeDue(this.t); due; due = this.takeDue(this.t)) due.fn();
  }

  /** A timer that fires before its time (the clock it was set against and the one reading the time can disagree). */
  fireNextNow() {
    const due = this.takeDue(Infinity);
    if (due) due.fn();
  }
}

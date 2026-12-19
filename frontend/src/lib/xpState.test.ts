import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../api/errors';
import { createResourceController, resourceView, type ResourceState } from './xpState';

interface Data { n: number }
interface Call { signal: AbortSignal; resolve: (value: Data) => void; reject: (reason: unknown) => void }

/** A controller whose requests stay pending until the test settles them, with a clock the test controls. */
function setup() {
  const calls: Call[] = [];
  const clock = { t: 1_000 };
  const fetcher = vi.fn((signal: AbortSignal) => new Promise<Data>((resolve, reject) => { calls.push({ signal, resolve, reject }); }));
  const controller = createResourceController<Data>(fetcher, () => clock.t);
  return { calls, clock, fetcher, controller };
}
const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe('createResourceController: starting and loading', () => {
  it('does nothing while nobody is signed in', async () => {
    const { controller, fetcher } = setup();
    await controller.refresh();
    expect(fetcher).not.toHaveBeenCalled();
    expect(controller.getState()).toMatchObject({ userId: null, data: null, loading: false, error: null });
  });

  it('fetches as soon as a user is set, and stores the answer with that user and the time', async () => {
    const { controller, calls, clock, fetcher } = setup();
    controller.setUser('alice');
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(controller.getState()).toMatchObject({ userId: 'alice', data: null, loading: true });
    clock.t = 5_000;
    calls[0].resolve({ n: 1 });
    await tick();
    expect(controller.getState()).toMatchObject({ userId: 'alice', data: { n: 1 }, fetchedAt: 5_000, loading: false, error: null });
  });

  it('setting the same user again does not start another request', () => {
    const { controller, fetcher } = setup();
    controller.setUser('alice');
    controller.setUser('alice');
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('gives every request its own, increasing number', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    const first = controller.getState().seq;
    calls[0].resolve({ n: 1 });
    await tick();
    void controller.refresh();
    expect(controller.getState().seq).toBeGreaterThan(first);
  });
});

describe('createResourceController: users and stale answers', () => {
  it('drops the previous user\'s data at once when the user changes', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    controller.setUser('bob');
    expect(controller.getState()).toMatchObject({ userId: 'bob', data: null, fetchedAt: null, loading: true });
  });

  it('cancels the old request and ignores its late answer after the user changes', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    controller.setUser('bob');
    expect(calls[0].signal.aborted).toBe(true);
    expect(calls[1].signal.aborted).toBe(false);
    calls[0].resolve({ n: 99 }); // alice's answer arrives after bob took over
    await tick();
    expect(controller.getState()).toMatchObject({ userId: 'bob', data: null, loading: true });
    calls[1].resolve({ n: 2 });
    await tick();
    expect(controller.getState()).toMatchObject({ userId: 'bob', data: { n: 2 } });
  });

  it('ignores a late failure from the previous user too', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    controller.setUser('bob');
    calls[0].reject(new ApiError('server', 503, null));
    await tick();
    expect(controller.getState().error).toBeNull();
  });

  it('signing out clears the data, cancels the request and fetches nothing more', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    void controller.refresh();
    controller.setUser(null);
    expect(calls[1].signal.aborted).toBe(true);
    expect(controller.getState()).toMatchObject({ userId: null, data: null, loading: false });
    await controller.refresh();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it('does not treat a cancelled request as a failure', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    controller.setUser(null);
    calls[0].reject(new DOMException('Aborted', 'AbortError'));
    await tick();
    expect(controller.getState().error).toBeNull();
  });

  it('a user can come back after signing out and gets a fresh request', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    controller.setUser(null);
    controller.setUser('alice');
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(controller.getState().data).toBeNull();
  });
});

describe('createResourceController: single-flight refresh', () => {
  it('queues exactly one follow-up however many forced refreshes arrive while a request runs', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    void controller.refresh();
    void controller.refresh();
    void controller.refresh();
    expect(fetcher).toHaveBeenCalledTimes(1);
    calls[0].resolve({ n: 1 });
    await tick();
    expect(fetcher).toHaveBeenCalledTimes(2);
    calls[1].resolve({ n: 2 });
    await tick();
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(controller.getState()).toMatchObject({ data: { n: 2 }, loading: false });
  });

  it('the promise from a refresh resolves only after its follow-up has finished', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    let finished = false;
    void controller.refresh().then(() => { finished = true; });
    calls[0].resolve({ n: 1 });
    await tick();
    expect(finished).toBe(false);
    calls[1].resolve({ n: 2 });
    await tick();
    expect(finished).toBe(true);
  });

  it('a refresh with an age limit while a request runs does not queue another one', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    void controller.refresh({ maxAgeMs: 60_000 });
    calls[0].resolve({ n: 1 });
    await tick();
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it('a user change cancels a queued follow-up', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    void controller.refresh();
    controller.setUser('bob');
    calls[0].resolve({ n: 1 });
    await tick();
    expect(fetcher).toHaveBeenCalledTimes(2); // alice, then bob. No follow-up for alice.
  });
});

describe('createResourceController: age limit', () => {
  it('skips the request while the data is younger than the limit and fetches once it is not', async () => {
    const { controller, calls, clock, fetcher } = setup();
    controller.setUser('alice');
    clock.t = 10_000;
    calls[0].resolve({ n: 1 });
    await tick();
    clock.t = 10_000 + 59_999;
    await controller.refresh({ maxAgeMs: 60_000 });
    expect(fetcher).toHaveBeenCalledTimes(1);
    clock.t = 10_000 + 60_000;
    void controller.refresh({ maxAgeMs: 60_000 });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it('a forced refresh always fetches, even with fresh data', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    void controller.refresh();
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it('keeps showing the old data while a refresh is running', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    void controller.refresh();
    expect(controller.getState()).toMatchObject({ data: { n: 1 }, loading: true });
  });

  it('fetches despite fresh data when the last refresh failed', async () => {
    const { controller, calls, fetcher } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    void controller.refresh();
    calls[1].reject(new ApiError('network', 0, null));
    await tick();
    void controller.refresh({ maxAgeMs: 60_000 });
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
});

describe('createResourceController: failures', () => {
  it('keeps the last good data when a refresh fails, and clears the error on the next success', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    calls[0].resolve({ n: 1 });
    await tick();
    void controller.refresh();
    calls[1].reject(new ApiError('server', 503, 'The service is temporarily unavailable. Please try again shortly.'));
    await tick();
    expect(controller.getState()).toMatchObject({ data: { n: 1 }, loading: false, error: { kind: 'server', message: 'Something went wrong on our side. Please try again.' } });
    void controller.refresh();
    calls[2].resolve({ n: 2 });
    await tick();
    expect(controller.getState()).toMatchObject({ data: { n: 2 }, error: null });
  });

  it('reports an error with no data when the first request fails, and Retry recovers', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    calls[0].reject(new ApiError('network', 0, null));
    await tick();
    expect(controller.getState()).toMatchObject({ data: null, loading: false, error: { kind: 'network' } });
    void controller.refresh();
    calls[1].resolve({ n: 1 });
    await tick();
    expect(controller.getState()).toMatchObject({ data: { n: 1 }, error: null });
  });

  it.each([
    ['forbidden', 403],
    ['unauthorized', 401],
    ['server', 503],
  ] as const)('keeps the %s kind of an ApiError', async (kind, status) => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    calls[0].reject(new ApiError(kind, status, null));
    await tick();
    expect(controller.getState().error?.kind).toBe(kind);
  });

  it('turns any other thrown value into a generic, learner-safe failure', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    calls[0].reject(new TypeError('x is not a function'));
    await tick();
    expect(controller.getState().error).toEqual({ kind: 'unknown', message: 'Something went wrong. Please try again.' });
  });

  it('survives a fetcher that throws before returning a promise', async () => {
    const controller = createResourceController<Data>(() => { throw new ApiError('network', 0, null); });
    controller.setUser('alice');
    await tick();
    expect(controller.getState()).toMatchObject({ loading: false, error: { kind: 'network' } });
  });
});

describe('createResourceController: subscriptions', () => {
  it('notifies on changes, not on a no-op, and stops after unsubscribe', async () => {
    const { controller, calls } = setup();
    const listener = vi.fn();
    const unsubscribe = controller.subscribe(listener);
    controller.setUser('alice');
    const afterStart = listener.mock.calls.length;
    expect(afterStart).toBeGreaterThan(0);
    controller.setUser('alice');
    expect(listener).toHaveBeenCalledTimes(afterStart);
    unsubscribe();
    calls[0].resolve({ n: 1 });
    await tick();
    expect(listener).toHaveBeenCalledTimes(afterStart);
  });

  it('returns the same state object until something changes, as useSyncExternalStore requires', async () => {
    const { controller, calls } = setup();
    controller.setUser('alice');
    const a = controller.getState();
    expect(controller.getState()).toBe(a);
    calls[0].resolve({ n: 1 });
    await tick();
    expect(controller.getState()).not.toBe(a);
  });

  it('dispose cancels the request and removes every listener', async () => {
    const { controller, calls } = setup();
    const listener = vi.fn();
    controller.subscribe(listener);
    controller.setUser('alice');
    const before = listener.mock.calls.length;
    controller.dispose();
    expect(calls[0].signal.aborted).toBe(true);
    calls[0].resolve({ n: 1 });
    await tick();
    controller.setUser('bob'); // a change after dispose must reach nobody
    expect(listener).toHaveBeenCalledTimes(before);
  });
});

describe('resourceView', () => {
  const base: ResourceState<Data> = { userId: 'alice', data: null, fetchedAt: null, error: null, loading: false, seq: 1 };
  const alice = { userId: 'alice', eligible: true };

  it('is signed_out when nobody is signed in, whatever the state holds', () => {
    expect(resourceView({ ...base, data: { n: 1 }, fetchedAt: 1 }, { userId: null, eligible: false })).toEqual({ kind: 'signed_out' });
  });

  it('is not_applicable for an account that has no XP, even if the state holds data for it', () => {
    expect(resourceView({ ...base, data: { n: 1 }, fetchedAt: 1 }, { userId: 'alice', eligible: false })).toEqual({ kind: 'not_applicable' });
  });

  it('is loading, never someone else\'s data, when the state belongs to another user', () => {
    const state: ResourceState<Data> = { ...base, userId: 'bob', data: { n: 7 }, fetchedAt: 1 };
    expect(resourceView(state, alice)).toEqual({ kind: 'loading' });
  });

  it('is loading before the first answer', () => {
    expect(resourceView({ ...base, loading: true }, alice)).toEqual({ kind: 'loading' });
  });

  it('is ready with the data, and says when a refresh is running or has failed', () => {
    const failure = { kind: 'network' as const, message: 'm' };
    expect(resourceView({ ...base, data: { n: 1 }, fetchedAt: 9 }, alice)).toEqual({ kind: 'ready', data: { n: 1 }, fetchedAt: 9, refreshing: false, failure: null });
    expect(resourceView({ ...base, data: { n: 1 }, fetchedAt: 9, loading: true }, alice)).toMatchObject({ kind: 'ready', refreshing: true });
    expect(resourceView({ ...base, data: { n: 1 }, fetchedAt: 9, error: failure }, alice)).toMatchObject({ kind: 'ready', failure });
  });

  it('is error when the first request failed and there is no data', () => {
    const failure = { kind: 'server' as const, message: 'm' };
    expect(resourceView({ ...base, error: failure }, alice)).toEqual({ kind: 'error', failure });
  });
});

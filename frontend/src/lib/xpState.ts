import { ApiError, type ApiErrorKind } from '../api/errors';

/**
 * The one place server data about "the signed-in learner" is held on the client.
 *
 * This file has no React in it, so the rules can be tested in plain Node:
 *  - Data is stored with the id of the user it belongs to. A different user never sees it.
 *  - Every request has a number. A response is applied only if its number and its user are still
 *    the current ones, so a slow answer for a previous user or an older request is dropped.
 *  - Refresh is single-flight. While a request runs, a forced refresh only sets a flag, and exactly
 *    one more request runs afterwards. Repeated focus or mount events cannot pile up requests.
 *  - A failed refresh keeps the last good data and records the error next to it.
 *
 * Nothing here calculates XP. The fetcher returns what the server says and that is what is kept.
 */

export interface ResourceFailure {
  kind: ApiErrorKind;
  /** Text that is safe to show a learner. */
  message: string;
}

export interface ResourceState<T> {
  /** Whose data this is. null when nobody (eligible) is signed in. */
  userId: string | null;
  /** The last good response for `userId`. Kept when a later refresh fails. */
  data: T | null;
  /** When `data` arrived, from the injected clock. */
  fetchedAt: number | null;
  /** The most recent failure, cleared by the next success. */
  error: ResourceFailure | null;
  /** A request is running right now. */
  loading: boolean;
  /** Bumped by every request and every user change. Exposed for tests. */
  seq: number;
}

export interface RefreshOptions {
  /**
   * Skip the request when the data is younger than this many milliseconds (and no error is showing).
   * Leave it out to force a refresh, for example after a future award or when the learner presses Retry.
   */
  maxAgeMs?: number;
}

export interface ResourceController<T> {
  getState(): ResourceState<T>;
  /** For useSyncExternalStore. Returns the unsubscribe function. */
  subscribe(listener: () => void): () => void;
  /** Who the data is for, or null for nobody. Changing the user resets the data and cancels any request. */
  setUser(userId: string | null): void;
  /** Resolves when the request (and the one follow-up it may have queued) has finished. Never rejects. */
  refresh(options?: RefreshOptions): Promise<void>;
  /** Cancels any request and drops every listener. */
  dispose(): void;
}

const GENERIC_FAILURE: ResourceFailure = { kind: 'unknown', message: 'Something went wrong. Please try again.' };

function failureFrom(err: unknown): ResourceFailure {
  return err instanceof ApiError ? { kind: err.kind, message: err.userMessage } : GENERIC_FAILURE;
}

const EMPTY = { data: null, fetchedAt: null, error: null, loading: false } as const;

export function createResourceController<T>(fetcher: (signal: AbortSignal) => Promise<T>, now: () => number = Date.now): ResourceController<T> {
  let state: ResourceState<T> = { userId: null, ...EMPTY, seq: 0 };
  const listeners = new Set<() => void>();
  let active: AbortController | null = null;
  let running: Promise<void> | null = null;
  let dirty = false;

  const set = (next: ResourceState<T>) => {
    state = next;
    for (const listener of [...listeners]) listener();
  };

  function start(): Promise<void> {
    const userId = state.userId;
    const seq = state.seq + 1;
    const controller = new AbortController();
    active = controller;
    set({ ...state, loading: true, seq });

    const stale = () => state.seq !== seq || state.userId !== userId;

    const run = (async () => {
      try {
        const data = await fetcher(controller.signal);
        if (controller.signal.aborted || stale()) return;
        set({ ...state, data, fetchedAt: now(), error: null, loading: false });
      } catch (err) {
        // A cancelled or superseded request says nothing about the current user's data.
        if (controller.signal.aborted || stale()) return;
        set({ ...state, error: failureFrom(err), loading: false });
      }
      if (active !== controller) return;
      active = null;
      running = null;
      if (dirty) {
        dirty = false;
        await start();
      }
    })();
    running = run;
    return run;
  }

  return {
    getState: () => state,

    subscribe(listener) {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },

    setUser(userId) {
      if (userId === state.userId) return;
      active?.abort();
      active = null;
      running = null;
      dirty = false;
      set({ userId, ...EMPTY, seq: state.seq + 1 });
      if (userId !== null) void start();
    },

    refresh(options = {}) {
      if (state.userId === null) return Promise.resolve();
      if (running) {
        // Only a forced refresh asks for newer data than the request already running.
        if (options.maxAgeMs === undefined) dirty = true;
        return running;
      }
      const { maxAgeMs } = options;
      if (maxAgeMs !== undefined && state.data !== null && state.error === null && state.fetchedAt !== null && now() - state.fetchedAt < maxAgeMs) {
        return Promise.resolve();
      }
      return start();
    },

    dispose() {
      active?.abort();
      active = null;
      running = null;
      dirty = false;
      listeners.clear();
    },
  };
}

/**
 * What a screen should draw. It is worked out from the state AND the user who is signed in right now,
 * so there is no frame where one account sees another account's numbers.
 */
export type ResourceView<T> =
  | { kind: 'signed_out' }
  /** Signed in, but this kind of account has no XP (instructors and admins). Nothing is fetched. */
  | { kind: 'not_applicable' }
  | { kind: 'loading' }
  | { kind: 'error'; failure: ResourceFailure }
  | {
      kind: 'ready';
      data: T;
      fetchedAt: number;
      /** A newer request is running; the data shown is still the last good one. */
      refreshing: boolean;
      /** The last refresh failed; the data shown is still the last good one. */
      failure: ResourceFailure | null;
    };

export function resourceView<T>(state: ResourceState<T>, who: { userId: string | null; eligible: boolean }): ResourceView<T> {
  if (who.userId === null) return { kind: 'signed_out' };
  if (!who.eligible) return { kind: 'not_applicable' };
  // The state may still belong to someone else for one render after the account changes.
  if (state.userId !== who.userId) return { kind: 'loading' };
  if (state.data !== null && state.fetchedAt !== null) {
    return { kind: 'ready', data: state.data, fetchedAt: state.fetchedAt, refreshing: state.loading, failure: state.error };
  }
  if (state.error) return { kind: 'error', failure: state.error };
  return { kind: 'loading' };
}

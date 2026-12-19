/**
 * Progress for the demo pages (the mock lesson, quiz, lab and CTF), kept in this browser only.
 *
 * It holds checklists and nothing else: which demo activities were finished, which CTF flags were
 * solved, which hints were used. There is no XP, level, streak or daily-goal field, so nothing
 * here can show or award XP. Real XP comes from the server (see xpState.ts).
 *
 * State is stored per signed-in user under `cr-demo-v1:<userId>`, so two accounts in one browser
 * never share it. The old shared key `cr-game-v2` held invented XP and a made-up streak; it is
 * deleted the first time the app loads.
 */

export interface DemoProgress {
  /** CTF challenge ids that were solved. */
  solved: string[];
  /** CTF challenge ids where a hint was used. */
  hinted: string[];
  /** One-time activity keys, for example "lesson-part:1" or "lab:linux-basics". */
  done: string[];
}

export const DEMO_KEY_PREFIX = 'cr-demo-v1:';
/** The retired key that held invented XP, streak and freezes, shared by every account. */
export const LEGACY_GAME_KEY = 'cr-game-v2';

export const demoKey = (userId: string) => `${DEMO_KEY_PREFIX}${userId}`;

export const emptyDemoProgress = (): DemoProgress => ({ solved: [], hinted: [], done: [] });

/** The part of the Web Storage API used here, so tests can pass a plain object. */
export type StorageLike = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;

/** localStorage, or null where the browser refuses access (private windows, blocked site data). */
export function browserStorage(): StorageLike | null {
  try {
    return typeof localStorage === 'undefined' ? null : localStorage;
  } catch {
    return null;
  }
}

const MAX_ENTRIES = 500;
const MAX_LENGTH = 100;

function cleanList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const out: string[] = [];
  for (const item of value) {
    if (typeof item === 'string' && item.length > 0 && item.length <= MAX_LENGTH && !out.includes(item)) out.push(item);
    if (out.length >= MAX_ENTRIES) break;
  }
  return out;
}

/** Reads saved text defensively. Anything that is not a list of strings is ignored, and unknown fields are dropped. */
export function parseDemoProgress(raw: string | null): DemoProgress {
  if (raw === null) return emptyDemoProgress();
  try {
    const data: unknown = JSON.parse(raw);
    if (typeof data !== 'object' || data === null || Array.isArray(data)) return emptyDemoProgress();
    const record = data as Record<string, unknown>;
    return { solved: cleanList(record.solved), hinted: cleanList(record.hinted), done: cleanList(record.done) };
  } catch {
    return emptyDemoProgress();
  }
}

/** Exactly what is written to storage: a version and the three lists. */
export function serializeDemoProgress(p: DemoProgress): string {
  return JSON.stringify({ v: 1, solved: p.solved, hinted: p.hinted, done: p.done });
}

export function loadDemoProgress(storage: StorageLike | null, userId: string): DemoProgress {
  if (!storage) return emptyDemoProgress();
  try {
    return parseDemoProgress(storage.getItem(demoKey(userId)));
  } catch {
    return emptyDemoProgress();
  }
}

export function saveDemoProgress(storage: StorageLike | null, userId: string, p: DemoProgress): void {
  if (!storage) return;
  try {
    storage.setItem(demoKey(userId), serializeDemoProgress(p));
  } catch {
    /* storage full or blocked: the progress still works for this page load */
  }
}

export function clearDemoProgress(storage: StorageLike | null, userId: string): void {
  if (!storage) return;
  try {
    storage.removeItem(demoKey(userId));
  } catch {
    /* ignore */
  }
}

/** Deletes the retired `cr-game-v2` key. Returns true if it was there. Safe to call on every load. */
export function purgeLegacyGameState(storage: StorageLike | null): boolean {
  if (!storage) return false;
  try {
    const present = storage.getItem(LEGACY_GAME_KEY) !== null;
    if (present) storage.removeItem(LEGACY_GAME_KEY);
    return present;
  } catch {
    return false;
  }
}

// ---- Changes. Each returns the same object when nothing changed, so callers can tell. -------------

const add = (list: string[], item: string) => (list.includes(item) ? null : [...list, item]);

export function withDone(p: DemoProgress, key: string): DemoProgress {
  const done = add(p.done, key);
  return done ? { ...p, done } : p;
}

export function withSolved(p: DemoProgress, id: string): DemoProgress {
  const solved = add(p.solved, id);
  return solved ? { ...p, solved } : p;
}

export function withHinted(p: DemoProgress, id: string): DemoProgress {
  const hinted = add(p.hinted, id);
  return hinted ? { ...p, hinted } : p;
}

// ---- The store ------------------------------------------------------------------------------------

export interface DemoState {
  /** Whose progress this is. null when nobody is signed in. */
  userId: string | null;
  progress: DemoProgress;
}

export interface DemoStore {
  getState(): DemoState;
  subscribe(listener: () => void): () => void;
  /** Loads that user's saved progress (or empty progress for null). Does nothing if the user is unchanged. */
  setUser(userId: string | null): void;
  /** Each returns true only when something new was recorded. With nobody signed in they record nothing. */
  markDone(key: string): boolean;
  solve(id: string): boolean;
  hint(id: string): boolean;
  /** Clears this user's demo checklists. Nothing else is touched. */
  reset(): void;
}

export function createDemoStore(storage: StorageLike | null): DemoStore {
  let state: DemoState = { userId: null, progress: emptyDemoProgress() };
  const listeners = new Set<() => void>();

  const set = (next: DemoState) => {
    state = next;
    for (const listener of [...listeners]) listener();
  };

  const change = (update: (p: DemoProgress) => DemoProgress): boolean => {
    if (state.userId === null) return false;
    const next = update(state.progress);
    if (next === state.progress) return false;
    saveDemoProgress(storage, state.userId, next);
    set({ userId: state.userId, progress: next });
    return true;
  };

  return {
    getState: () => state,
    subscribe(listener) {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    setUser(userId) {
      if (userId === state.userId) return;
      set({ userId, progress: userId === null ? emptyDemoProgress() : loadDemoProgress(storage, userId) });
    },
    markDone: (key) => change((p) => withDone(p, key)),
    solve: (id) => change((p) => withSolved(p, id)),
    hint: (id) => change((p) => withHinted(p, id)),
    reset() {
      if (state.userId === null) return;
      clearDemoProgress(storage, state.userId);
      set({ userId: state.userId, progress: emptyDemoProgress() });
    },
  };
}

/** What a screen should read: the saved progress only if it belongs to the signed-in user, otherwise empty. */
export function demoProgressFor(state: DemoState, userId: string | null): DemoProgress {
  return userId !== null && state.userId === userId ? state.progress : emptyDemoProgress();
}

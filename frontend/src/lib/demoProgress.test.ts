import { describe, expect, it, vi } from 'vitest';
import {
  DEMO_KEY_PREFIX, LEGACY_GAME_KEY, createDemoStore, demoKey, demoProgressFor, emptyDemoProgress, loadDemoProgress, parseDemoProgress,
  purgeLegacyGameState, saveDemoProgress, serializeDemoProgress, withDone, withHinted, withSolved, type StorageLike,
} from './demoProgress';

/** A Map-backed stand-in for localStorage that records writes. */
function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  const storage: StorageLike & { data: Map<string, string>; sets: number } = {
    data,
    sets: 0,
    getItem: (key) => data.get(key) ?? null,
    setItem(key, value) { storage.sets++; data.set(key, value); },
    removeItem: (key) => { data.delete(key); },
  };
  return storage;
}

const throwing: StorageLike = {
  getItem: () => { throw new Error('blocked'); },
  setItem: () => { throw new Error('blocked'); },
  removeItem: () => { throw new Error('blocked'); },
};

describe('keys', () => {
  it('stores each account under its own key', () => {
    expect(demoKey('u1')).toBe('cr-demo-v1:u1');
    expect(demoKey('u1')).not.toBe(demoKey('u2'));
    expect(demoKey('u1').startsWith(DEMO_KEY_PREFIX)).toBe(true);
  });
});

describe('parseDemoProgress', () => {
  it('starts empty: no invented seeds', () => {
    expect(parseDemoProgress(null)).toEqual({ solved: [], hinted: [], done: [] });
    expect(emptyDemoProgress().done).not.toContain('lesson-part:1');
    expect(emptyDemoProgress().solved).not.toContain('c1');
  });

  it('reads saved lists', () => {
    expect(parseDemoProgress('{"v":1,"solved":["c2"],"hinted":["c3"],"done":["lab:x","lesson-part:1"]}')).toEqual({ solved: ['c2'], hinted: ['c3'], done: ['lab:x', 'lesson-part:1'] });
  });

  it.each(['', 'not json', '{', 'null', '42', '"text"', '[]', '[1,2]', 'true'])('treats %j as empty', (raw) => {
    expect(parseDemoProgress(raw)).toEqual(emptyDemoProgress());
  });

  it('ignores a list that is not a list, and entries that are not strings', () => {
    expect(parseDemoProgress('{"solved":"c1","hinted":{"a":1},"done":["ok",1,null,{"x":1},"",["nested"]]}')).toEqual({ solved: [], hinted: [], done: ['ok'] });
  });

  it('removes duplicates, overlong entries and anything past the cap', () => {
    const many = Array.from({ length: 700 }, (_, i) => `k${i}`);
    const parsed = parseDemoProgress(JSON.stringify({ done: ['a', 'a', 'b', 'x'.repeat(101), ...many] }));
    expect(parsed.done.slice(0, 2)).toEqual(['a', 'b']);
    expect(parsed.done).not.toContain('x'.repeat(101));
    expect(parsed.done.length).toBe(500);
  });

  it('never loads XP, streak or freeze values, even from the retired game state', () => {
    const legacy = JSON.stringify({ xp: 340, streak: 4, freezes: 1, todayXp: 0, lastDay: '2026-12-14', solved: ['c1'], hinted: [], done: ['lesson:m1'] });
    const parsed = parseDemoProgress(legacy);
    expect(Object.keys(parsed).sort()).toEqual(['done', 'hinted', 'solved']);
    expect(parsed).not.toHaveProperty('xp');
    expect(parsed).not.toHaveProperty('streak');
  });
});

describe('serializeDemoProgress', () => {
  it('writes a version and the three lists and nothing else, so there is no XP field to store', () => {
    const json = JSON.parse(serializeDemoProgress({ solved: ['c2'], hinted: [], done: ['lab:x'] })) as Record<string, unknown>;
    expect(Object.keys(json).sort()).toEqual(['done', 'hinted', 'solved', 'v']);
  });

  it('round-trips', () => {
    const p = { solved: ['c2', 'c3'], hinted: ['c3'], done: ['lab:x', 'quiz:y'] };
    expect(parseDemoProgress(serializeDemoProgress(p))).toEqual(p);
  });
});

describe('load and save', () => {
  it('keeps two accounts apart', () => {
    const storage = memoryStorage();
    saveDemoProgress(storage, 'u1', { solved: [], hinted: [], done: ['lab:x'] });
    saveDemoProgress(storage, 'u2', { solved: ['c2'], hinted: [], done: [] });
    expect(loadDemoProgress(storage, 'u1').done).toEqual(['lab:x']);
    expect(loadDemoProgress(storage, 'u2').done).toEqual([]);
    expect(loadDemoProgress(storage, 'u3')).toEqual(emptyDemoProgress());
  });

  it('works when storage is missing or throws on every call', () => {
    expect(loadDemoProgress(null, 'u1')).toEqual(emptyDemoProgress());
    expect(loadDemoProgress(throwing, 'u1')).toEqual(emptyDemoProgress());
    expect(() => saveDemoProgress(null, 'u1', emptyDemoProgress())).not.toThrow();
    expect(() => saveDemoProgress(throwing, 'u1', emptyDemoProgress())).not.toThrow();
  });

  it('recovers from a corrupt saved value', () => {
    const storage = memoryStorage({ [demoKey('u1')]: '{{{{' });
    expect(loadDemoProgress(storage, 'u1')).toEqual(emptyDemoProgress());
  });
});

describe('purgeLegacyGameState', () => {
  it('deletes cr-game-v2 and reports that it was there', () => {
    const storage = memoryStorage({ [LEGACY_GAME_KEY]: '{"xp":340,"streak":4}' });
    expect(purgeLegacyGameState(storage)).toBe(true);
    expect(storage.data.has(LEGACY_GAME_KEY)).toBe(false);
  });

  it('is a no-op the second time and touches no other key', () => {
    const storage = memoryStorage({ [LEGACY_GAME_KEY]: 'x', [demoKey('u1')]: '{"done":["a"]}', 'cr-access-token': 'tok' });
    purgeLegacyGameState(storage);
    expect(purgeLegacyGameState(storage)).toBe(false);
    expect([...storage.data.keys()].sort()).toEqual(['cr-access-token', demoKey('u1')].sort());
  });

  it('does not throw when storage is missing or blocked', () => {
    expect(purgeLegacyGameState(null)).toBe(false);
    expect(purgeLegacyGameState(throwing)).toBe(false);
  });
});

describe('changes return the same object when nothing changed', () => {
  const p = { solved: ['c1'], hinted: ['c1'], done: ['a'] };
  it('withDone, withSolved and withHinted', () => {
    expect(withDone(p, 'a')).toBe(p);
    expect(withSolved(p, 'c1')).toBe(p);
    expect(withHinted(p, 'c1')).toBe(p);
    expect(withDone(p, 'b').done).toEqual(['a', 'b']);
    expect(withSolved(p, 'c2').solved).toEqual(['c1', 'c2']);
    expect(withHinted(p, 'c2').hinted).toEqual(['c1', 'c2']);
  });
  it('do not modify the object they were given', () => {
    withDone(p, 'b');
    expect(p.done).toEqual(['a']);
  });
});

describe('createDemoStore', () => {
  it('has no progress and records nothing until a user is set', () => {
    const storage = memoryStorage();
    const store = createDemoStore(storage);
    expect(store.getState()).toEqual({ userId: null, progress: emptyDemoProgress() });
    expect(store.markDone('a')).toBe(false);
    expect(store.solve('c1')).toBe(false);
    expect(store.hint('c1')).toBe(false);
    expect(storage.sets).toBe(0);
  });

  it('loads the signed-in user\'s saved progress', () => {
    const storage = memoryStorage({ [demoKey('u1')]: '{"v":1,"solved":["c2"],"hinted":[],"done":["lab:x"]}' });
    const store = createDemoStore(storage);
    store.setUser('u1');
    expect(store.getState().progress).toEqual({ solved: ['c2'], hinted: [], done: ['lab:x'] });
  });

  it('saves each change under that user\'s key, and only real changes', () => {
    const storage = memoryStorage();
    const store = createDemoStore(storage);
    store.setUser('u1');
    expect(store.markDone('lab:x')).toBe(true);
    expect(store.markDone('lab:x')).toBe(false);
    expect(store.solve('c2')).toBe(true);
    expect(store.hint('c2')).toBe(true);
    expect(storage.sets).toBe(3);
    expect(parseDemoProgress(storage.data.get(demoKey('u1')) ?? null)).toEqual({ solved: ['c2'], hinted: ['c2'], done: ['lab:x'] });
  });

  it('never leaks one account\'s progress to the next', () => {
    const storage = memoryStorage();
    const store = createDemoStore(storage);
    store.setUser('u1');
    store.markDone('lab:x');
    store.setUser('u2');
    expect(store.getState().progress).toEqual(emptyDemoProgress());
    store.markDone('quiz:y');
    store.setUser('u1');
    expect(store.getState().progress.done).toEqual(['lab:x']);
    store.setUser(null);
    expect(store.getState().progress).toEqual(emptyDemoProgress());
    expect(store.markDone('late')).toBe(false);
  });

  it('reset clears this account\'s checklists and storage key, not another account\'s', () => {
    const storage = memoryStorage();
    const store = createDemoStore(storage);
    store.setUser('u1');
    store.markDone('lab:x');
    store.setUser('u2');
    store.markDone('quiz:y');
    store.reset();
    expect(store.getState().progress).toEqual(emptyDemoProgress());
    expect(storage.data.has(demoKey('u2'))).toBe(false);
    expect(storage.data.has(demoKey('u1'))).toBe(true);
  });

  it('keeps working in memory when storage is blocked', () => {
    const store = createDemoStore(throwing);
    store.setUser('u1');
    expect(store.markDone('a')).toBe(true);
    expect(store.getState().progress.done).toEqual(['a']);
  });

  it('works with no storage at all', () => {
    const store = createDemoStore(null);
    store.setUser('u1');
    expect(store.markDone('a')).toBe(true);
  });

  it('notifies subscribers on change, not on a repeat, and stops after unsubscribe', () => {
    const store = createDemoStore(memoryStorage());
    const listener = vi.fn();
    const unsubscribe = store.subscribe(listener);
    store.setUser('u1');
    store.markDone('a');
    store.markDone('a');
    store.setUser('u1');
    expect(listener).toHaveBeenCalledTimes(2);
    unsubscribe();
    store.markDone('b');
    expect(listener).toHaveBeenCalledTimes(2);
  });

  it('writes no XP, streak or level field for any change', () => {
    const storage = memoryStorage();
    const store = createDemoStore(storage);
    store.setUser('u1');
    store.markDone('lab:x');
    store.solve('c2');
    const saved = JSON.parse(storage.data.get(demoKey('u1')) ?? '{}') as Record<string, unknown>;
    for (const field of ['xp', 'streak', 'freezes', 'todayXp', 'level', 'lastDay']) expect(saved).not.toHaveProperty(field);
  });
});

describe('demoProgressFor', () => {
  it('returns the progress only to the user it belongs to', () => {
    const state = { userId: 'u1', progress: { solved: [], hinted: [], done: ['lab:x'] } };
    expect(demoProgressFor(state, 'u1').done).toEqual(['lab:x']);
    expect(demoProgressFor(state, 'u2')).toEqual(emptyDemoProgress());
    expect(demoProgressFor(state, null)).toEqual(emptyDemoProgress());
  });
});

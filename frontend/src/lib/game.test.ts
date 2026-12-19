import { describe, expect, it } from 'vitest';
import { RANKS, nextRank, rankFor } from './game';

describe('ranks', () => {
  it('picks the highest rank whose level has been reached', () => {
    expect(rankFor(1).name).toBe('Rookie');
    expect(rankFor(2).name).toBe('Rookie');
    expect(rankFor(3).name).toBe('Scout');
    expect(rankFor(14).name).toBe('Hunter');
    expect(rankFor(15).name).toBe('Architect');
    expect(rankFor(20).name).toBe('Legend');
    expect(rankFor(99).name).toBe('Legend');
  });

  it('knows the next rank, and that Legend is the last', () => {
    expect(nextRank(1)?.name).toBe('Scout');
    expect(nextRank(19)?.name).toBe('Legend');
    expect(nextRank(20)).toBeUndefined();
  });
});

describe('rank ladder', () => {
  it('starts at level 1 and rises strictly', () => {
    expect(RANKS[0].from).toBe(1);
    RANKS.slice(1).forEach((r, i) => expect(r.from).toBeGreaterThan(RANKS[i].from));
  });
});

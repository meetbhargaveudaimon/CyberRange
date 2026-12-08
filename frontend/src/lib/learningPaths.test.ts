import { describe, expect, it } from 'vitest';
import type { LearningPathSummary } from '../api/types';
import { difficultyFor, formatMinutes, sortPathsByTitle } from './learningPaths';

const p = (title: string): LearningPathSummary => ({ id: title, title, slug: title, description: '', level: 'beginner', estimated_hours: 1 });

describe('sortPathsByTitle', () => {
  it('sorts alphabetically without mutating the input', () => {
    const input = [p('Ethical Hacking'), p('Defensive Security'), p('Foundations')];
    const out = sortPathsByTitle(input);
    expect(out.map((x) => x.title)).toEqual(['Defensive Security', 'Ethical Hacking', 'Foundations']);
    expect(input.map((x) => x.title)).toEqual(['Ethical Hacking', 'Defensive Security', 'Foundations']);
  });
});

describe('difficultyFor', () => {
  it('maps backend levels to badge labels', () => {
    expect(difficultyFor('beginner')).toBe('Beginner');
    expect(difficultyFor('intermediate')).toBe('Intermediate');
    expect(difficultyFor('advanced')).toBe('Advanced');
  });
});

describe('formatMinutes', () => {
  it.each([[45, '45 min'], [60, '1 h'], [90, '1 h 30 min'], [120, '2 h'], [0, '0 min']])('%i -> %s', (m, s) => expect(formatMinutes(m)).toBe(s));
});

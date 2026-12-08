import { describe, expect, it } from 'vitest';
import type { CourseSummary, LearningPathDetail, ModuleSummary } from '../api/types';
import { adaptLearningPath } from './learningRoadmap';

const mod = (id: string, sequence_order: number): ModuleSummary => ({
  id,
  title: `Module ${id}`,
  description: `About ${id}`,
  sequence_order,
  estimated_minutes: 30,
});

const course = (id: string, sequence_order: number, modules: ModuleSummary[]): CourseSummary => ({
  id,
  title: `Course ${id}`,
  slug: `course-${id}`,
  description: `About ${id}`,
  sequence_order,
  modules,
});

const path = (courses: CourseSummary[]): LearningPathDetail => ({
  id: 'p1',
  title: 'Path',
  slug: 'path',
  description: 'A path',
  level: 'beginner',
  estimated_hours: 10,
  courses,
});

describe('adaptLearningPath', () => {
  it('sorts courses and modules by sequence_order', () => {
    const result = adaptLearningPath(
      path([
        course('c3', 3, [mod('m-b', 2), mod('m-a', 1)]),
        course('c1', 1, [mod('m-z', 3), mod('m-x', 1), mod('m-y', 2)]),
        course('c2', 2, []),
      ]),
    );

    expect(result.courses.map((c) => c.id)).toEqual(['c1', 'c2', 'c3']);
    expect(result.courses[0].modules.map((m) => m.id)).toEqual(['m-x', 'm-y', 'm-z']);
    expect(result.courses[2].modules.map((m) => m.id)).toEqual(['m-a', 'm-b']);
  });

  it('sets moduleCount to the number of modules in each course', () => {
    const result = adaptLearningPath(
      path([course('c1', 1, [mod('a', 1), mod('b', 2), mod('c', 3)]), course('c2', 2, [mod('d', 1)])]),
    );
    expect(result.courses.map((c) => c.moduleCount)).toEqual([3, 1]);
  });

  it('returns an empty courses array for a path with no courses', () => {
    expect(adaptLearningPath(path([]))).toEqual({ courses: [] });
  });

  it('returns moduleCount 0 and an empty modules array for a course with no modules', () => {
    const result = adaptLearningPath(path([course('c1', 1, [])]));
    expect(result.courses[0].moduleCount).toBe(0);
    expect(result.courses[0].modules).toEqual([]);
  });

  it('keeps backend fields and adds no status, progress or XP', () => {
    const [c] = adaptLearningPath(path([course('c1', 1, [mod('m1', 1)])])).courses;
    expect(c).toMatchObject({ id: 'c1', title: 'Course c1', slug: 'course-c1', description: 'About c1', sequence_order: 1 });
    expect(c.modules[0]).toEqual(mod('m1', 1));
    for (const key of ['status', 'progress', 'xp']) {
      expect(c).not.toHaveProperty(key);
      expect(c.modules[0]).not.toHaveProperty(key);
    }
  });

  it('does not mutate the input arrays', () => {
    const input = path([
      course('c2', 2, [mod('m2', 2), mod('m1', 1)]),
      course('c1', 1, [mod('m4', 2), mod('m3', 1)]),
    ]);
    const snapshot = structuredClone(input);
    const courseArray = input.courses;
    const moduleArrays = input.courses.map((c) => c.modules);

    const result = adaptLearningPath(input);

    expect(input).toEqual(snapshot); // same order and content as before
    expect(input.courses).toBe(courseArray); // same array object
    input.courses.forEach((c, i) => expect(c.modules).toBe(moduleArrays[i]));
    expect(result.courses).not.toBe(input.courses); // result uses copies
    expect(result.courses[0].modules).not.toBe(input.courses[1].modules);
  });
});

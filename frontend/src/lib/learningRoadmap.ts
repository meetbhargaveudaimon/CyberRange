import type {
  CourseSummary,
  LearningPathDetail,
  ModuleSummary,
} from '../api/types';

/** A course as the Roadmap shows it: modules in order, plus how many there are. */
export interface RoadmapCourse extends Omit<CourseSummary, 'modules'> {
  modules: ModuleSummary[];
  moduleCount: number;
}

export interface RoadmapData {
  courses: RoadmapCourse[];
}

const bySequence = <T extends { sequence_order: number }>(a: T, b: T) =>
  a.sequence_order - b.sequence_order;

/**
 * Converts a backend learning path into the structure the Roadmap UI needs.
 *
 * - Courses and modules are sorted by `sequence_order` (the backend does not
 *   guarantee the order of courses).
 * - Only backend-provided data is used: there is no status, progress or XP here,
 *   because the backend does not provide any for modules yet.
 * - The input is never mutated: arrays are copied before they are sorted.
 */
export function adaptLearningPath(path: LearningPathDetail): RoadmapData {
  const courses = [...path.courses].sort(bySequence).map((course) => {
    const modules = [...course.modules].sort(bySequence);
    return { ...course, modules, moduleCount: modules.length };
  });

  return { courses };
}

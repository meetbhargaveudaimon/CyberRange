import type { LearningPathLevel, LearningPathSummary } from '../api/types';
import type { Difficulty } from '../components/ui';

/** The backend has no path-order field, so paths are listed alphabetically. Returns a copy. */
export function sortPathsByTitle(paths: readonly LearningPathSummary[]): LearningPathSummary[] {
  return [...paths].sort((a, b) => a.title.localeCompare(b.title));
}

const DIFFICULTY: Record<LearningPathLevel, Difficulty> = {
  beginner: 'Beginner',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
};

/** Backend level ("beginner") to the label the DifficultyBadge uses ("Beginner"). */
export const difficultyFor = (level: LearningPathLevel): Difficulty => DIFFICULTY[level];

/** 90 -> "1 h 30 min", 60 -> "1 h", 45 -> "45 min". */
export function formatMinutes(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

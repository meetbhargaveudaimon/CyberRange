import { api } from './client';
import type { LearningPathDetail, LearningPathSummary } from './types';

/** GET /learning-paths/ — fetch all published learning paths. */
export const fetchLearningPaths = (signal?: AbortSignal) =>
  api.get<LearningPathSummary[]>('/learning-paths/', {
    auth: false,
    signal,
  });

/** GET /learning-paths/{id} — fetch a path with its courses and modules. */
export const fetchLearningPath = (id: string, signal?: AbortSignal) =>
  api.get<LearningPathDetail>(`/learning-paths/${encodeURIComponent(id)}`, {
    auth: false,
    signal,
  });

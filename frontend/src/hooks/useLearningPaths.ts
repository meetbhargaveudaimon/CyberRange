import { useEffect, useMemo, useState } from 'react';
import { fetchLearningPath, fetchLearningPaths } from '../api/learning';
import { ApiError } from '../api/errors';
import type { LearningPathDetail, LearningPathSummary } from '../api/types';
import { adaptLearningPath, type RoadmapData } from '../lib/learningRoadmap';
import { sortPathsByTitle } from '../lib/learningPaths';

/**
 * Data hooks for the Roadmap. They own the loading / error / retry logic so the page only draws.
 *
 * How stale responses are avoided: every request has an id (what was asked for + the retry count).
 * The result is stored together with that id, and the hook only reports a result whose id still
 * matches the current request. If the learner switches path while a request is in flight, the
 * old request is aborted and, even if its answer arrived anyway, its id would not match.
 */

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

interface Result<T> { id: string; data: T | null; error: string | null }

const messageFor = (err: unknown, fallback: string) => (err instanceof ApiError ? err.userMessage : fallback);

function statusOf<T>(id: string | null, result: Result<T> | null): LoadStatus {
  if (id === null) return 'idle';
  if (!result || result.id !== id) return 'loading';
  return result.error ? 'error' : 'success';
}

/** GET /learning-paths/ : the published paths, sorted alphabetically. */
export function useLearningPaths() {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result<LearningPathSummary[]> | null>(null);
  const id = `paths#${attempt}`;

  useEffect(() => {
    const controller = new AbortController();
    fetchLearningPaths(controller.signal)
      .then((data) => { if (!controller.signal.aborted) setResult({ id, data: sortPathsByTitle(data), error: null }); })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setResult({ id, data: null, error: messageFor(err, 'Unable to load learning paths. Please try again.') });
      });
    return () => controller.abort();
  }, [id]);

  const current = result?.id === id ? result : null;
  return {
    paths: current?.data ?? [],
    status: statusOf(id, result),
    error: current?.error ?? null,
    reload: () => setAttempt((a) => a + 1),
  };
}

/** GET /learning-paths/{id} : one path with its courses and modules, already sorted. Pass null to do nothing. */
export function useLearningPath(pathId: string | null) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result<LearningPathDetail> | null>(null);
  const id = pathId === null ? null : `${pathId}#${attempt}`;

  useEffect(() => {
    if (id === null || pathId === null) return;
    const controller = new AbortController();
    fetchLearningPath(pathId, controller.signal)
      .then((data) => { if (!controller.signal.aborted) setResult({ id, data, error: null }); })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setResult({ id, data: null, error: messageFor(err, 'Unable to load this learning path. Please try again.') });
      });
    return () => controller.abort();
  }, [id, pathId]);

  const current = id !== null && result?.id === id ? result : null;
  const roadmap: RoadmapData | null = useMemo(() => (current?.data ? adaptLearningPath(current.data) : null), [current]);
  return {
    path: current?.data ?? null,
    roadmap,
    status: statusOf(id, result),
    error: current?.error ?? null,
    reload: () => setAttempt((a) => a + 1),
  };
}

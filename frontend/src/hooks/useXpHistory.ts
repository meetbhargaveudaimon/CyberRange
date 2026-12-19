import { useMemo } from 'react';
import { fetchXpHistory, XP_HISTORY_DEFAULT_LIMIT, clampHistoryLimit } from '../api/xp';
import type { XpHistory } from '../api/types';
import { createResourceController, type ResourceView } from '../lib/xpState';
import { useUserResource } from './useUserResource';

/**
 * GET /progress/xp/history for the signed-in learner: their most recent awards, newest first.
 * Loading, error and empty handling are the same as the XP summary: draw `view`, and call
 * `refresh` for a Retry button. A new controller is made when `limit` changes.
 */
export function useXpHistory(limit: number = XP_HISTORY_DEFAULT_LIMIT): { view: ResourceView<XpHistory>; refresh: () => Promise<void> } {
  const clamped = clampHistoryLimit(limit);
  const controller = useMemo(() => createResourceController<XpHistory>((signal) => fetchXpHistory(clamped, signal)), [clamped]);
  const view = useUserResource(controller);
  return { view, refresh: () => controller.refresh() };
}

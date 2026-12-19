import { useEffect, useMemo, useSyncExternalStore } from 'react';
import { useAuth } from '../context/auth';
import { resourceView, type ResourceController, type ResourceView } from '../lib/xpState';

/**
 * Connects a resource controller (lib/xpState.ts) to the signed-in user.
 *
 * Only learners are eligible: the XP routes answer 403 to instructors and admins, so for them
 * nothing is fetched. When the account changes or the user signs out, the controller drops the old
 * data and cancels any request in flight. The view it returns is worked out from the current
 * user, so a different account's data is never drawn, not even for one render.
 */
export function useUserResource<T>(controller: ResourceController<T>): ResourceView<T> {
  const { user } = useAuth();
  const userId = user?.id ?? null;
  const eligible = user?.role === 'learner';

  useEffect(() => {
    controller.setUser(eligible ? userId : null);
    return () => controller.setUser(null);
  }, [controller, userId, eligible]);

  // The controller's state is replaced, never edited, so it is safe to use as the snapshot.
  const state = useSyncExternalStore(controller.subscribe, controller.getState, controller.getState);
  return useMemo(() => resourceView(state, { userId, eligible }), [state, userId, eligible]);
}

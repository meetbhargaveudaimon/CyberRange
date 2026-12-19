import type { XpHistory } from '../api/types';
import { useXpHistory } from '../hooks/useXpHistory';
import { formatAwardTime } from '../lib/xpPageText';
import type { ResourceView } from '../lib/xpState';
import { Skeleton } from './ui';
import { XpGate } from './XpGate';

/** The list itself, from the history view: loading, unavailable, empty and populated. Kept separate so each state can be rendered in a test. */
export function RecentXpList({ view, onRetry }: { view: ResourceView<XpHistory>; onRetry: () => void }) {
  return (
    <XpGate view={view} onRetry={onRetry} loadingLabel="Loading recent XP" unavailableTitle="Recent XP unavailable"
      skeleton={<ul className="space-y-2">{[0, 1, 2].map((i) => <li key={i}><Skeleton className="h-12 w-full" /></li>)}</ul>}>
      {(history) => history.awards.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line p-6 text-center">
          <p className="font-semibold">No XP earned yet</p>
          <p className="mx-auto mt-1 max-w-sm text-sm text-muted">XP awarded for lessons, activities and assessments will appear here.</p>
        </div>
      ) : (
        <ol className="space-y-2" aria-label="Recent XP awards, newest first">
          {history.awards.map((a, i) => (
            <li key={`${a.created_at}-${i}`} className="flex items-center gap-3 rounded-xl border border-line p-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate font-medium">{a.label}</span>
                <time dateTime={a.created_at} className="text-xs text-muted">{formatAwardTime(a.created_at)}</time>
              </span>
              <span className="rounded-full bg-ember/15 px-2 py-0.5 text-xs font-bold text-ember">+{a.amount} XP</span>
            </li>
          ))}
        </ol>
      )}
    </XpGate>
  );
}

/** The Profile page's "Recent XP" card: the learner's latest awards from the server. Not shown to accounts without XP. */
export function RecentXp({ limit = 10 }: { limit?: number }) {
  const { view, refresh } = useXpHistory(limit);
  if (view.kind === 'not_applicable' || view.kind === 'signed_out') return null;
  return (
    <section className="card mt-4" aria-labelledby="rx-h">
      <h2 id="rx-h" className="text-xl font-bold">Recent XP</h2>
      <div className="mt-4"><RecentXpList view={view} onRetry={() => { void refresh(); }} /></div>
    </section>
  );
}

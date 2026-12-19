import type { ReactNode } from 'react';
import { AlertTriangle, Info } from 'lucide-react';
import type { XpSummary } from '../api/types';
import type { ResourceFailure, ResourceView } from '../lib/xpState';
import { RetryButton } from './XpStatus';

/**
 * The same four outcomes for every block on a page that shows server data:
 *  - loading: `skeleton`, never zeros
 *  - error with nothing loaded: "XP unavailable" with the reason and a Retry button, no numbers
 *  - ready: `children(data)`. If a later refresh failed, `failure` is set and the last good data is still given.
 *  - instructors and admins (no XP): `notApplicable`
 */
export function XpGate<T = XpSummary>({ view, onRetry, skeleton, loadingLabel, notApplicable = null, unavailableTitle, children }: {
  view: ResourceView<T>;
  onRetry: () => void;
  skeleton: ReactNode;
  loadingLabel: string;
  notApplicable?: ReactNode;
  unavailableTitle?: string;
  /** `fetchedAt` is when `data` was fetched (ms since epoch). Use it as the clock for anything that depends on "today" in that data. */
  children: (data: T, info: { failure: ResourceFailure | null; fetchedAt: number }) => ReactNode;
}) {
  switch (view.kind) {
    case 'signed_out': return null;
    case 'not_applicable': return <>{notApplicable}</>;
    case 'loading': return <div role="status" aria-busy="true" aria-label={loadingLabel}>{skeleton}</div>;
    case 'error': return <XpUnavailable failure={view.failure} onRetry={onRetry} title={unavailableTitle} />;
    case 'ready': return <>{children(view.data, { failure: view.failure, fetchedAt: view.fetchedAt })}</>;
  }
}

/** Shown instead of numbers when the server could not be reached and nothing had loaded yet. */
export function XpUnavailable({ failure, onRetry, title = 'XP unavailable' }: { failure: ResourceFailure; onRetry: () => void; title?: string }) {
  return (
    <div role="status" className="rounded-xl border border-dashed border-line p-4 text-sm">
      <p className="flex items-center gap-2 font-semibold"><AlertTriangle size={16} aria-hidden className="text-warning" />{title}</p>
      <p className="mt-1 text-muted">{failure.message}</p>
      <p className="mt-2"><RetryButton onRetry={onRetry} label={`${title}. Retry`}>Retry</RetryButton></p>
    </div>
  );
}

/** One line above or below numbers that are the last ones loaded, after a refresh failed. */
export function RefreshFailedNote({ onRetry }: { onRetry: () => void }) {
  return (
    <p role="status" className="flex flex-wrap items-center gap-2 text-xs text-muted">
      <AlertTriangle size={14} aria-hidden className="text-warning" />
      Couldn’t refresh. These are the last numbers loaded.
      <RetryButton onRetry={onRetry} label="Couldn’t refresh XP. Retry">Retry</RetryButton>
    </p>
  );
}

/** For accounts that have no XP (instructors and admins). */
export function XpNotApplicable({ children }: { children: ReactNode }) {
  return <p className="flex items-start gap-2 text-sm text-muted"><Info size={16} aria-hidden className="mt-0.5 shrink-0" />{children}</p>;
}

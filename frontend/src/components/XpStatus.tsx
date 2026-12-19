import { Link } from 'react-router-dom';
import { AlertTriangle, Flame, RotateCw, Zap } from 'lucide-react';
import type { XpSummary } from '../api/types';
import { levelView } from '../lib/xpView';
import type { ResourceView } from '../lib/xpState';
import { RankBadge, StreakChip, XpChip } from './game';
import { Skeleton } from './ui';

/**
 * The XP pieces of the app shell (sidebar rank card and header chips), for every state the server data can be in.
 *
 *  - loading: a skeleton or an en dash. Never "0 XP", because 0 is a real value the server can send.
 *  - error with nothing loaded yet: "XP unavailable" and a Retry button. No numbers.
 *  - ready: the server's numbers. If the last refresh failed, they stay and a small "Retry" hint appears beside them.
 *  - signed out, or an instructor or admin (who have no XP): nothing is drawn.
 *
 * These are plain functions of `view`, so each state can be rendered and checked without a browser.
 */

const RETRY_RING = 'focus-visible:ring-2 focus-visible:ring-accent';

/**
 * The Retry button used in the error states. `label` is what a screen reader hears.
 * `iconOnlyOnMobile` drops the visible word below the `sm` breakpoint, so the header chip fits a 390px screen.
 */
export function RetryButton({ onRetry, label, children, iconOnlyOnMobile = false }: { onRetry: () => void; label: string; children?: string; iconOnlyOnMobile?: boolean }) {
  return (
    <button type="button" onClick={onRetry} aria-label={label} title={label}
      className={`inline-flex items-center gap-1 rounded-lg font-semibold text-accent underline-offset-2 hover:underline focus:outline-none ${RETRY_RING}`}>
      <RotateCw size={14} aria-hidden />{children && <span className={iconOnlyOnMobile ? 'hidden sm:inline' : undefined}>{children}</span>}
    </button>
  );
}

// ---- Sidebar -------------------------------------------------------------------------------

const CARD = 'mx-3 mb-1 flex items-center gap-3 rounded-2xl border border-line bg-surface2/60 p-3';

/** The rank card at the top of the sidebar and the mobile drawer. */
export function SidebarRankCard({ view, collapsed, onRetry }: { view: ResourceView<XpSummary>; collapsed: boolean; onRetry: () => void }) {
  if (view.kind === 'signed_out' || view.kind === 'not_applicable') return null;
  const center = collapsed ? 'justify-center' : '';

  if (view.kind === 'loading') {
    return (
      <div className={`${CARD} ${center}`} role="status" aria-busy="true" aria-label="Loading your level">
        {/* Same size as the badge it stands in for, so the card does not jump when the numbers arrive. */}
        <Skeleton className={`shrink-0 rounded-full ${collapsed ? 'h-[38px] w-[38px]' : 'h-[52px] w-[52px]'}`} />
        {!collapsed && (
          <span className="min-w-0 flex-1 space-y-2" aria-hidden>
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-3 w-32" />
          </span>
        )}
      </div>
    );
  }

  if (view.kind === 'error') {
    return (
      <div className={`${CARD} ${center}`} role="status">
        {collapsed ? (
          <RetryButton onRetry={onRetry} label="XP unavailable. Retry" />
        ) : (
          <span className="min-w-0 text-xs">
            <span className="flex items-center gap-1 font-semibold"><AlertTriangle size={14} aria-hidden className="text-warning" />XP unavailable</span>
            <span className="mt-1 block text-muted">{view.failure.message}</span>
            <span className="mt-1 block"><RetryButton onRetry={onRetry} label="Retry loading XP">Retry</RetryButton></span>
          </span>
        )}
      </div>
    );
  }

  const lv = levelView(view.data);
  return (
    <Link to="/app/profile" className={`${CARD} hover:border-accent/60 ${center}`}
      aria-label={`Level ${lv.level} ${lv.rank.name}, ${lv.xpToNext} XP to next level. Open profile`}>
      <RankBadge level={lv.level} pct={lv.pct} size={collapsed ? 38 : 52} />
      {!collapsed && (
        <span className="min-w-0">
          <span className="block font-display text-base font-bold leading-tight">{lv.rank.name}</span>
          <span className="block text-xs text-muted">Level {lv.level} · {lv.xpToNext} XP to go</span>
        </span>
      )}
    </Link>
  );
}

// ---- Header --------------------------------------------------------------------------------

/** The streak and XP chips in the header. */
export function HeaderXpStatus({ view, onRetry }: { view: ResourceView<XpSummary>; onRetry: () => void }) {
  if (view.kind === 'signed_out' || view.kind === 'not_applicable') return null;

  if (view.kind === 'loading') {
    return (
      <>
        <span className="chip" role="status" aria-busy="true">
          <Flame size={16} aria-hidden className="text-muted" />
          <span aria-hidden>–</span><span className="sr-only">Loading streak</span>
        </span>
        <span className="hidden sm:inline-flex">
          <span className="chip" role="status" aria-busy="true">
            <Zap size={16} aria-hidden className="text-muted" />
            <span aria-hidden>–</span><span className="sr-only">Loading XP</span>
          </span>
        </span>
      </>
    );
  }

  if (view.kind === 'error') {
    return (
      <span className="chip" role="status">
        <AlertTriangle size={16} aria-hidden className="text-warning" />
        <span className="hidden sm:inline">XP unavailable</span>
        <RetryButton onRetry={onRetry} label="XP unavailable. Retry" iconOnlyOnMobile>Retry</RetryButton>
      </span>
    );
  }

  const { streak_days, today_xp, total_xp } = view.data;
  const streak = <StreakChip streak={streak_days} todayXp={today_xp} />;
  return (
    <>
      {/* The mobile header has no spare width. While the "couldn't refresh" button is showing, the streak chip steps aside
          below the sm breakpoint; the same numbers are in the drawer's rank card. */}
      {view.failure ? <span className="hidden sm:inline-flex">{streak}</span> : streak}
      <span className="hidden sm:inline-flex"><XpChip xp={total_xp} /></span>
      {view.failure && (
        <button type="button" onClick={onRetry} className="chip focus:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          aria-label="Couldn’t refresh XP. Retry" title="Couldn’t refresh XP. The numbers shown are the last ones loaded. Retry">
          <AlertTriangle size={16} aria-hidden className="text-warning" />
          <span className="hidden sm:inline">Couldn’t refresh</span>
          <span className="hidden font-semibold text-accent sm:inline">Retry</span>
        </button>
      )}
    </>
  );
}

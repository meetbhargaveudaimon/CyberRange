import type { XpSummary } from '../api/types';
import { DEFAULT_DAY_TIMEZONE, streakAtRisk } from './xpView';
import type { ResourceView } from './xpState';

/** The line under the Dashboard title. It says nothing about the streak until the server has said something about it. */
export function dashboardSubtitle(view: ResourceView<XpSummary>): string {
  if (view.kind !== 'ready') return 'Pick up where you left off.';
  const s = view.data;
  if (streakAtRisk(s)) return `Your ${s.streak_days}-day streak is waiting. Earn any XP today to keep it.`;
  if (s.today_xp > 0) return 'Streak kept for today. Anything more is a bonus.';
  return 'Earn any XP today to start a streak.';
}

/** "15 Dec, 4:32 pm" in the server's day zone, so a late-evening award is shown on the day the server counted it. */
export function formatAwardTime(iso: string, timeZone: string = DEFAULT_DAY_TIMEZONE): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true, timeZone }).format(d);
}

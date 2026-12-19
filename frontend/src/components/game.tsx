import { Flame, Zap, Check } from 'lucide-react';
import type { XpSummary } from '../api/types';
import { pointsNote, type PointsDisplay } from '../lib/ctfPoints';
import { rankFor } from '../lib/game';
import { dailyGoalMessage, dailyGoalPct, streakAtRisk, weekDays } from '../lib/xpView';

/* Rank colours come from theme tokens so they work in both themes. */
const RANK_COLOR: Record<string, string> = {
  Rookie: '--c-muted', Scout: '--c-success', Operator: '--c-accent', Specialist: '--c-ember',
  Hunter: '--c-danger', Architect: '--c-accent', Legend: '--c-warning',
};

/**
 * The signature element: a shield whose outer ring fills as you approach the next level.
 *
 * Pass the server's `level` and bar `pct` (from `levelView`). The component never works a level out
 * from XP itself: the level always comes from the server.
 */
export type RankBadgeProps = { level: number; pct: number; size?: number; showLabel?: boolean };

export function RankBadge(props: RankBadgeProps) {
  const { size = 72, showLabel = false } = props;
  const { level, pct } = props;
  const rank = rankFor(level);
  const color = `rgb(var(${RANK_COLOR[rank.name]}))`;
  const R = 46, C = 2 * Math.PI * R;
  return (
    <div className="inline-flex flex-col items-center gap-1">
      <svg width={size} height={size} viewBox="0 0 100 100" role="img" aria-label={`Level ${level}, ${rank.name}, ${pct}% to the next level`}>
        <circle cx="50" cy="50" r={R} fill="none" stroke="rgb(var(--c-line))" strokeWidth="6" />
        <circle cx="50" cy="50" r={R} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
          strokeDasharray={C} strokeDashoffset={C * (1 - pct / 100)} transform="rotate(-90 50 50)" style={{ transition: 'stroke-dashoffset .8s ease' }} />
        <path d="M50 18 L76 28 V50 C76 66 64 77 50 83 C36 77 24 66 24 50 V28 Z" fill="rgb(var(--c-surface))" stroke={color} strokeWidth="4" strokeLinejoin="round" />
        <text x="50" y="58" textAnchor="middle" fontSize="28" fontWeight="800" fill="rgb(var(--c-ink))" className="font-display">{level}</text>
      </svg>
      {showLabel && <span className="text-sm font-semibold">{rank.name}</span>}
    </div>
  );
}

/**
 * Streak flame, from the server's `streak_days` and `today_xp`. Any XP earned today keeps the streak,
 * so the flame is lit once today_xp is above 0 and muted while the streak is waiting for today's XP.
 */
export function StreakChip({ streak, todayXp }: { streak: number; todayXp: number }) {
  const earnedToday = todayXp > 0;
  const atRisk = streakAtRisk({ streak_days: streak, today_xp: todayXp });
  const title = earnedToday ? 'Streak kept for today' : streak > 0 ? 'Earn any XP today to keep your streak' : 'Earn any XP today to start a streak';
  return (
    <span className="chip" title={title}>
      <Flame size={16} aria-hidden className={`${earnedToday ? 'text-ember anim-flame' : 'text-muted'}`} fill={earnedToday ? 'currentColor' : 'none'} />
      <span>{streak}<span className="sr-only"> day streak{atRisk ? ', at risk today' : ''}</span></span>
    </span>
  );
}

export function XpChip({ xp }: { xp: number }) {
  return (
    <span className="chip" title="Total XP">
      <Zap size={16} aria-hidden className="text-accent" fill="currentColor" />
      <span>{xp.toLocaleString()}<span className="sr-only"> XP</span></span>
    </span>
  );
}

/**
 * Small "+N XP" tag for a REAL reward the server will pay. No page uses it today: the demo pages earn no XP,
 * and the backend's reward amounts are the only numbers that may appear here. noLocalXp.guard.test.ts keeps
 * pages from importing it until a real lesson or assessment integration needs it.
 */
export function XpTag({ amount }: { amount: number }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-ember/15 px-2 py-0.5 text-xs font-bold text-ember">
      <Zap size={12} aria-hidden fill="currentColor" /> {amount} XP
    </span>
  );
}

/**
 * Points tag for the demo CTF: "75 pts available" before a solve, "65 pts earned" after one, with "−10 hint"
 * when the hint cost was taken off. The number is the one the scoreboard counts. These are demo points, not XP.
 */
export function PointsTag({ display }: { display: PointsDisplay }) {
  const earned = display.state === 'earned';
  return (
    <span className={`inline-flex flex-wrap items-center rounded-full px-2 py-0.5 text-xs font-bold ${earned ? 'bg-success/15 text-success' : 'bg-surface2 text-muted'}`}>
      {display.points} pts {display.state}
      {display.hintDeducted > 0 && <span className="ml-1 font-semibold">· −{display.hintDeducted} hint</span>}
    </span>
  );
}

/** The one-line explanation under the briefing's points tag when a hint cost was taken off. Renders nothing otherwise. */
export function PointsNote({ display }: { display: PointsDisplay }) {
  const note = pointsNote(display);
  return note ? <p className="mt-2 text-xs text-muted">{note}</p> : null;
}

/**
 * Mon–Sun row for the current week in the server's day zone (Asia/Kolkata), from the server's `streak_days` and `today_xp` only.
 * Earned days show a flame: today when today_xp is above 0, earlier days only inside the current streak run.
 * `asOf` is when the summary was fetched: "today" is the day of that data, so the row never disagrees with the numbers beside it.
 * Today with no XP yet is highlighted but never shown as earned. Earlier days outside the streak stay neutral,
 * because the summary has no per-day history and so cannot say they were "missed".
 */
export function WeekRow({ summary, asOf }: { summary: Pick<XpSummary, 'streak_days' | 'today_xp' | 'day_timezone'>; asOf: number | Date }) {
  const days = weekDays(summary, new Date(asOf));
  return (
    <ol className="flex justify-between gap-1" aria-label="This week">
      {days.map((d) => {
        const earned = d.state === 'earned';
        return (
          <li key={d.weekdayIndex} className="flex flex-col items-center gap-1">
            <span className={`flex h-9 w-9 items-center justify-center rounded-full border-2 ${earned ? 'border-ember bg-ember/15 text-ember' : d.isToday ? 'border-accent text-accent' : 'border-line text-muted'}`}>
              {earned ? <Flame size={16} fill="currentColor" aria-hidden /> : <span className="text-xs">{d.isToday ? '•' : ''}</span>}
            </span>
            <span className={`text-xs ${d.isToday ? 'font-bold text-ink' : 'text-muted'}`}>
              {d.label}<span className="sr-only">{d.name}{earned ? ', XP earned' : ''}{d.isToday ? ', today' : ''}{d.state === 'today_pending' ? ', no XP yet' : ''}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

/** Daily XP goal from the server: the bar, the numbers and one sentence. The goal is separate from the streak, which any XP keeps. */
export function DailyGoal({ summary }: { summary: Pick<XpSummary, 'today_xp' | 'daily_goal_xp' | 'goal_met' | 'streak_days'> }) {
  const { today_xp: todayXp, daily_goal_xp: goal, goal_met: done } = summary;
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="font-semibold">Daily goal</span>
        <span className={`font-display text-lg font-extrabold ${done ? 'text-success' : ''}`}>
          {done && <Check size={16} className="mr-1 inline" aria-hidden />}{todayXp}<span className="text-sm font-semibold text-muted"> / {goal} XP</span>
        </span>
      </div>
      <div className="mt-2 h-3 overflow-hidden rounded-full bg-surface2" role="progressbar" aria-label="Daily XP goal" aria-valuenow={Math.min(todayXp, goal)} aria-valuemin={0} aria-valuemax={goal} aria-valuetext={`${todayXp} of ${goal} XP`}>
        <div className={`h-full rounded-full transition-all duration-700 ${done ? 'bg-success' : 'bg-ember'}`} style={{ width: `${dailyGoalPct(summary)}%` }} />
      </div>
      <p className="mt-2 text-sm" aria-live="polite">{dailyGoalMessage(summary)}</p>
    </div>
  );
}

/** "2 of 5 activities completed" with a slim bar. `onAccent` adapts colours for use on the accent hero card. */
export function StepProgress({ done, total, noun = 'activities', onAccent = false }: { done: number; total: number; noun?: string; onAccent?: boolean }) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  return (
    <div className="max-w-sm">
      <p className="text-sm font-semibold">{done} of {total} {noun} completed</p>
      <div className={`mt-1.5 h-2 overflow-hidden rounded-full ${onAccent ? 'bg-white/30 dark:bg-black/20' : 'bg-surface2'}`} role="progressbar" aria-label={`${noun} completed`} aria-valuenow={done} aria-valuemin={0} aria-valuemax={total} aria-valuetext={`${done} of ${total} ${noun} completed`}>
        <div className={`h-full rounded-full transition-all duration-500 ${onAccent ? 'bg-white dark:bg-bg' : 'bg-accent'}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

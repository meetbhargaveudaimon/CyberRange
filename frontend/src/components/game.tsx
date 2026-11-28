import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Flame, Zap, Check } from 'lucide-react';
import { levelFor, rankFor, goalMessage, DAILY_GOAL } from '../lib/game';

/* Rank colours come from theme tokens so they work in both themes. */
const RANK_COLOR: Record<string, string> = {
  Rookie: '--c-muted', Scout: '--c-success', Operator: '--c-accent', Specialist: '--c-ember',
  Hunter: '--c-danger', Architect: '--c-accent', Legend: '--c-warning',
};

/** The signature element: a shield whose outer ring fills as you approach the next level. */
export function RankBadge({ xp, size = 72, showLabel = false }: { xp: number; size?: number; showLabel?: boolean }) {
  const { level, pct } = levelFor(xp);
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

/** Streak flame: ember when today's goal is done or the streak is alive, muted when the streak is at risk. */
export function StreakChip({ streak, todayXp }: { streak: number; todayXp: number }) {
  const safe = todayXp > 0;
  return (
    <span className="chip" title={safe ? 'Streak kept for today' : 'Earn XP today to keep your streak'}>
      <Flame size={16} aria-hidden className={`${safe ? 'text-ember anim-flame' : 'text-muted'}`} fill={safe ? 'currentColor' : 'none'} />
      <span>{streak}<span className="sr-only"> day streak{safe ? '' : ', at risk today'}</span></span>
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

/** Small "+40 XP" tag shown on anything you can earn XP from. */
export function XpTag({ amount }: { amount: number }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-ember/15 px-2 py-0.5 text-xs font-bold text-ember">
      <Zap size={12} aria-hidden fill="currentColor" /> {amount} XP
    </span>
  );
}

/** Mon–Sun row. Past active days show a flame, today shows the daily-goal state. */
export function WeekRow({ streak, todayXp }: { streak: number; todayXp: number }) {
  const [todayIdx] = useState(() => (new Date().getDay() + 6) % 7); // Monday = 0
  const labels = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
  const prior = todayXp > 0 ? streak - 1 : streak;
  return (
    <ol className="flex justify-between gap-1" aria-label="This week">
      {labels.map((l, i) => {
        const active = i < todayIdx ? todayIdx - i <= prior : i === todayIdx ? todayXp > 0 : false;
        const today = i === todayIdx;
        return (
          <li key={i} className="flex flex-col items-center gap-1">
            <span className={`flex h-9 w-9 items-center justify-center rounded-full border-2 ${active ? 'border-ember bg-ember/15 text-ember' : today ? 'border-accent text-accent' : 'border-line text-muted'}`}>
              {active ? <Flame size={16} fill="currentColor" aria-hidden /> : <span className="text-xs">{today ? '•' : ''}</span>}
            </span>
            <span className={`text-xs ${today ? 'font-bold text-ink' : 'text-muted'}`}>{l}<span className="sr-only">{active ? ' active' : today ? ' today' : ''}</span></span>
          </li>
        );
      })}
    </ol>
  );
}

export interface GoalSuggestion { label: string; to: string; xp: number }

/** Daily XP goal: the bar, the numbers, one sentence on what is left, and the quickest way to finish it. */
export function DailyGoal({ todayXp, streak, goal = DAILY_GOAL, suggestion }: { todayXp: number; streak: number; goal?: number; suggestion?: GoalSuggestion }) {
  const pct = Math.min(100, Math.round((todayXp / goal) * 100));
  const done = todayXp >= goal;
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="font-semibold">Daily goal</span>
        <span className={`font-display text-lg font-extrabold ${done ? 'text-success' : ''}`}>
          {done && <Check size={16} className="mr-1 inline" aria-hidden />}{Math.min(todayXp, 9999)}<span className="text-sm font-semibold text-muted"> / {goal} XP</span>
        </span>
      </div>
      <div className="mt-2 h-3 overflow-hidden rounded-full bg-surface2" role="progressbar" aria-label="Daily XP goal" aria-valuenow={Math.min(todayXp, goal)} aria-valuemin={0} aria-valuemax={goal} aria-valuetext={`${todayXp} of ${goal} XP`}>
        <div className={`h-full rounded-full transition-all duration-700 ${done ? 'bg-success' : 'bg-ember'}`} style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-2 text-sm" aria-live="polite">{goalMessage(todayXp, streak, goal)}</p>
      {!done && suggestion && (
        <Link to={suggestion.to} className="mt-1 inline-flex items-center gap-1 text-sm font-semibold text-accent underline-offset-2 hover:underline">
          Quickest way: {suggestion.label} (+{suggestion.xp} XP)
        </Link>
      )}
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

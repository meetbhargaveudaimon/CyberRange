import { Link } from 'react-router-dom';
import { ArrowRight, Check, Circle, Flame } from 'lucide-react';
import { ProgressBar, PageHeader, Skeleton } from '../components/ui';
import { DailyGoal, RankBadge, StepProgress, WeekRow } from '../components/game';
import { DemoTag } from '../components/DemoTag';
import { RefreshFailedNote, XpGate, XpNotApplicable } from '../components/XpGate';
import SkillPreview from '../components/SkillPreview';
import { useAuth } from '../context/auth';
import { useDemoProgress } from '../context/demo';
import { useXp } from '../context/xp';
import { useRefreshXpOnMount } from '../hooks/useRefreshXpOnMount';
import { resolveSkills } from '../lib/skills';
import { resolveRoadmap, flatModules, nextUp, overallProgress, activityProgress } from '../lib/progress';
import { BADGES, serverBadgeInput } from '../lib/badges';
import { levelView } from '../lib/xpView';
import { dashboardSubtitle } from '../lib/xpPageText';

/** Placeholder with the same blocks as the progress card, so the card does not jump when the numbers arrive. */
function ProgressSkeleton() {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center gap-4">
        <Skeleton className="h-24 w-24 shrink-0 rounded-full" />
        <div className="min-w-0 flex-1 space-y-2"><Skeleton className="h-7 w-28" /><Skeleton className="h-4 w-40" /><Skeleton className="h-3 w-48" /></div>
      </div>
      <div className="space-y-3">
        <Skeleton className="h-6 w-36" />
        <div className="flex justify-between gap-1">{[0, 1, 2, 3, 4, 5, 6].map((i) => <Skeleton key={i} className="h-9 w-9 rounded-full" />)}</div>
      </div>
      <div className="space-y-2"><Skeleton className="h-5 w-full" /><Skeleton className="h-3 w-full rounded-full" /><Skeleton className="h-4 w-3/4" /></div>
    </div>
  );
}

export default function Dashboard() {
  const { view: xpView, refresh } = useXp();
  const demo = useDemoProgress();
  useRefreshXpOnMount();
  const retryXp = () => { void refresh(); };
  const { user: account } = useAuth();
  const firstName = account?.full_name.split(' ')[0] ?? 'there';
  const map = resolveRoadmap(demo.done);
  const modules = flatModules(map);
  const done = modules.filter((m) => m.status === 'Completed').length;
  const next = nextUp(map);
  const steps = next ? activityProgress(next, demo.done) : null;
  const cta = steps?.next?.cta ?? (next?.to?.includes('labs') ? 'Open lab' : 'Continue lesson');
  const ctaTo = steps?.next?.to ?? next?.to ?? '/app/roadmap';
  const skills = resolveSkills(demo.done, demo.solved);
  const corePick = ['Networking', 'Linux', 'Security Fundamentals'].map((c) => skills.find((x) => x.category === c)!.skills[0]);

  // Plain next steps from the demo curriculum. They carry no XP numbers: nothing here can award XP.
  const quests = [
    ...(next ? [{ id: next.completesWith!, label: `${cta}: ${steps?.next?.label ?? next.title}`, to: ctaTo, done: false }] : []),
    { id: 'flag:c2', label: 'Capture the Port Detective flag', to: '/app/ctf', done: demo.solved.includes('c2') },
    ...(next?.completesWith !== 'lab:linux-basics' ? [{ id: 'lab:linux-basics', label: 'Complete the Linux Basics lab', to: '/app/labs/linux-basics', done: demo.done.includes('lab:linux-basics') }] : []),
  ];

  // Badges you are closest to earning. A badge whose numbers are not known yet (the server has not answered) is left out, not shown at 0.
  const badgeState = { server: serverBadgeInput(xpView), demo: { solved: demo.solved, done: demo.done } };
  const close = BADGES.map((b) => ({ b, p: b.progress(badgeState) }))
    .flatMap(({ b, p }) => (p.kind === 'known' && p.have < p.need ? [{ b, have: p.have, need: p.need }] : []))
    .sort((a, c) => c.have / c.need - a.have / a.need).slice(0, 3);
  const serverBadgesPending = badgeState.server.status === 'loading';

  return (
    <>
      <PageHeader
        title={`Hey ${firstName}, ready for today?`}
        subtitle={dashboardSubtitle(xpView)}
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        {/* One dominant action. */}
        <section aria-labelledby="next-h" className="relative overflow-hidden rounded-3xl bg-accent p-6 text-white shadow-[0_6px_0_rgb(var(--c-ink)/0.25)] dark:text-bg md:p-8">
          <svg aria-hidden className="pointer-events-none absolute -right-10 -top-10 h-64 w-64 opacity-15" viewBox="0 0 100 100" fill="none" stroke="currentColor" strokeWidth="1.5">
            <circle cx="50" cy="50" r="46" /><circle cx="50" cy="50" r="32" /><circle cx="50" cy="50" r="18" /><path d="M50 4v92M4 50h92" />
          </svg>
          {next ? (<>
            <p className="text-sm font-semibold opacity-90">{next.path} · up next</p>
            <h2 id="next-h" className="mt-1 max-w-xl text-3xl font-extrabold md:text-4xl">{next.title}</h2>
            <p className="mt-2 max-w-xl opacity-90">{next.objectives[0]}.</p>
            <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
              <span className="rounded-full bg-white/20 px-3 py-1 font-semibold dark:bg-black/15">Beginner</span>
              <span>About {next.minutes ?? 25} min</span>
              <span className="rounded-full bg-white/20 px-3 py-1 font-semibold dark:bg-black/15">Demo content</span>
            </div>
            {steps && steps.total > 1 && <div className="mt-5"><StepProgress done={steps.done} total={steps.total} onAccent /></div>}
            <Link to={ctaTo} className="mt-6 inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 font-bold text-accent shadow-[0_3px_0_rgb(0_0_0/0.25)] transition hover:brightness-95 active:translate-y-0.5 dark:bg-bg dark:text-accent">
              {cta} <ArrowRight size={18} aria-hidden />
            </Link>
          </>) : (<>
            <h2 id="next-h" className="text-3xl font-extrabold md:text-4xl">You have finished everything available</h2>
            <p className="mt-2 max-w-xl opacity-90">New modules are on the way. Meanwhile, hunt flags in the CTF Arena.</p>
            <Link to="/app/ctf" className="mt-6 inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 font-bold text-accent dark:bg-bg">Open the CTF Arena <ArrowRight size={18} aria-hidden /></Link>
          </>)}
        </section>

        {/* Rank + streak in one card: the two things learners check most. All numbers come from the server. */}
        <section className="card flex flex-col gap-5" aria-label="Your progress">
          <XpGate view={xpView} onRetry={retryXp} loadingLabel="Loading your progress" skeleton={<ProgressSkeleton />}
            notApplicable={<XpNotApplicable>XP, levels and streaks are tracked for learner accounts. This account does not have them.</XpNotApplicable>}>
            {(s, { failure, fetchedAt }) => {
              const lv = levelView(s);
              return (<>
                <div className="flex items-center gap-4">
                  <RankBadge level={lv.level} pct={lv.pct} size={96} />
                  <div className="min-w-0">
                    <p className="font-display text-2xl font-extrabold leading-tight">{lv.rank.name}</p>
                    <p className="text-sm text-muted">Level {lv.level} · {s.total_xp.toLocaleString()} XP</p>
                    <p className="mt-1 text-xs text-muted">{lv.xpToNext} XP to level {lv.level + 1}{lv.nextRank && ` · next rank ${lv.nextRank.name} at level ${lv.nextRank.from}`}</p>
                  </div>
                </div>
                <div>
                  <div className="mb-3 flex items-center gap-2"><Flame size={20} className="text-ember" fill="currentColor" aria-hidden /><span className="font-display text-xl font-extrabold">{s.streak_days}-day streak</span></div>
                  <WeekRow summary={s} asOf={fetchedAt} />
                </div>
                <DailyGoal summary={s} />
                {failure && <RefreshFailedNote onRetry={retryXp} />}
              </>);
            }}
          </XpGate>
        </section>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <section className="card lg:col-span-2" aria-labelledby="q-h">
          <div className="flex items-center gap-2"><h2 id="q-h" className="text-xl font-bold">Next steps</h2><DemoTag /></div>
          <p className="text-sm text-muted">Suggested demo activities. They earn no XP yet.</p>
          <ul className="mt-4 space-y-2">
            {quests.map((q) => (
              <li key={q.id}>
                <Link to={q.to} className={`flex items-center gap-3 rounded-xl border border-line p-3 transition hover:border-accent/60 ${q.done ? 'bg-surface2' : ''}`}>
                  {q.done ? <Check size={20} className="text-success" aria-hidden /> : <Circle size={20} className="text-muted" aria-hidden />}
                  <span className={`flex-1 font-medium ${q.done ? 'line-through' : ''}`}>{q.label}<span className="sr-only">{q.done ? ' (completed)' : ''}</span></span>
                </Link>
              </li>))}
          </ul>
        </section>

        <section className="card" aria-labelledby="b-h">
          <h2 id="b-h" className="text-xl font-bold">Almost unlocked</h2>
          <ul className="mt-4 space-y-4">
            {close.map(({ b, have, need }) => (
              <li key={b.id}>
                <div className="flex justify-between text-sm"><span className="flex items-center gap-2 font-semibold">{b.title}{b.source === 'demo' && <DemoTag />}</span><span className="text-muted">{have}/{need}</span></div>
                <p className="text-xs text-muted">{b.text}</p>
                <div className="mt-1.5"><ProgressBar name={`${b.title} progress`} value={Math.round((have / need) * 100)} /></div>
              </li>))}
          </ul>
          {serverBadgesPending && <div role="status" aria-busy="true" aria-label="Loading streak and level badges" className="mt-4"><Skeleton className="h-10 w-full" /></div>}
          {badgeState.server.status === 'unavailable' && <p className="mt-3 text-xs text-muted">Streak and level badges are unavailable until XP loads.</p>}
          <Link to="/app/achievements" className="mt-4 inline-block text-sm font-semibold text-accent">See all badges</Link>
        </section>
      </div>

      <div className="mt-4">
        <section className="card" aria-labelledby="sk-h">
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="sk-h" className="flex items-center gap-2 text-xl font-bold">Skill development <DemoTag /></h2>
            <Link to="/app/skills" className="text-sm font-semibold text-accent">All skills</Link>
          </div>
          <div className="mt-4 grid gap-6 md:grid-cols-[1fr_2fr]">
            <div>
              <p className="mb-2 text-sm font-medium">Roadmap progress</p>
              <ProgressBar value={overallProgress(map)} label={`${done} of ${modules.length} modules marked complete`} />
              <p className="mt-3 text-xs text-muted">Sample curriculum. Some modules are pre-marked complete in the demo data, so this is not verified progress on your account.</p>
              <p className="mt-2 text-xs text-muted">Skills rise when you show them in quizzes, flags and labs, not by reading lessons.</p>
            </div>
            <SkillPreview skills={corePick} />
          </div>
        </section>
      </div>
    </>
  );
}

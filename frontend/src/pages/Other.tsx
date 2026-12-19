import { useState, type ReactNode } from 'react';
import { Trophy, Lock, Users, Activity, FlaskConical, FileCheck, AlertTriangle } from 'lucide-react';
import { PageHeader, DifficultyBadge, SkillIndicator, ProgressBar, Skeleton } from '../components/ui';
import { missions, user } from '../data/mock';
import { resolveSkills } from '../lib/skills';
import { useDemoProgress } from '../context/demo';
import { useXp } from '../context/xp';
import { useRefreshXpOnMount } from '../hooks/useRefreshXpOnMount';
import { RankBadge } from '../components/game';
import { DemoNotice } from '../components/DemoNotice';
import { DemoTag } from '../components/DemoTag';
import { RecentXp } from '../components/RecentXp';
import { RefreshFailedNote, XpNotApplicable, XpUnavailable } from '../components/XpGate';
import { RANKS } from '../lib/game';
import { levelView } from '../lib/xpView';
import { BADGES, isEarned, serverBadgeInput, type Rarity } from '../lib/badges';
import { useTheme, type ThemeSetting } from '../context/theme';
import { useToast } from '../context/toast';
import { useAuth } from '../context/auth';

export function Missions() {
  return (
    <>
      <PageHeader title="Missions" subtitle="Realistic scenarios that combine several skills. Planned for a later release." />
      <div className="grid gap-4 md:grid-cols-2">{missions.map((m) => (
        <div key={m.id} className="card">
          <div className="flex items-center justify-between"><h2 className="text-lg font-bold">{m.title}</h2><span className="text-xs text-muted">{m.status}</span></div>
          <p className="mt-2 text-sm text-muted">{m.text}</p>
          <div className="mt-3 flex flex-wrap items-center gap-2"><DifficultyBadge level={m.difficulty} />{m.skills.map((s) => <span key={s} className="rounded-full bg-surface2 px-2 py-0.5 text-xs">{s}</span>)}</div>
          <p className="mt-4 rounded-xl bg-surface2 p-3 text-sm text-muted">Missions are planned for a later release. Your progress in labs and flags will count toward them.</p>
        </div>))}</div>
    </>
  );
}

export function Skills() {
  const demo = useDemoProgress();
  const skillGroups = resolveSkills(demo.done, demo.solved);
  return (
    <>
      <PageHeader title="My Skills" subtitle="Skills are earned by demonstrating them in assessments and labs — not by finishing lessons." />
      <DemoNotice />
      <div className="grid gap-4 md:grid-cols-2">{skillGroups.map((g) => (
        <section key={g.category} className="card">
          <h2 className="font-semibold">{g.category}</h2>
          {g.skills.map((s) => (
            <div key={s.name} className="mt-3 border-t border-line pt-3 first:border-0 first:pt-0">
              <p className="text-sm font-medium">{s.name}</p>
              <div className="mt-1"><SkillIndicator level={s.level} /></div>
              <p className="mt-2 text-xs text-muted">Evidence: {s.evidence}</p>
              <p className="text-xs text-accent">Next: {s.next}</p>
            </div>))}
        </section>))}</div>
    </>
  );
}

const RARITY: Record<Rarity, string> = {
  Common: 'bg-surface2 text-ink',
  Rare: 'border border-accent text-ink',
  Epic: 'bg-ember/15 text-ember',
};

export function Achievements() {
  const { view: xpView, refresh } = useXp();
  const demo = useDemoProgress();
  useRefreshXpOnMount();
  const state = { server: serverBadgeInput(xpView), demo: { solved: demo.solved, done: demo.done } };
  const earned = BADGES.filter((b) => isEarned(b, state));
  const demoNote = 'Badges marked Demo come from demo activities stored in this browser.';
  const subtitle = {
    ready: `${earned.length} of ${BADGES.length} earned. Locked badges show how close you are. ${demoNote}`,
    loading: `Loading your streak and level badges. ${demoNote}`,
    unavailable: `Streak and level badges are unavailable right now. ${demoNote}`,
    not_applicable: `Streak and level badges apply to learner accounts. ${demoNote}`,
  }[state.server.status];
  return (
    <>
      <PageHeader title="Badges" subtitle={subtitle} />
      {xpView.kind === 'error' && <div className="mb-4 max-w-xl"><XpUnavailable failure={xpView.failure} onRetry={() => { void refresh(); }} title="Streak and level badges unavailable" /></div>}
      {xpView.kind === 'ready' && xpView.failure && <div className="mb-4"><RefreshFailedNote onRetry={() => { void refresh(); }} /></div>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{BADGES.map((b) => {
        const p = b.progress(state);
        const got = p.kind === 'known' && p.have >= p.need;
        return (
          <div key={b.id} className={`card ${got ? 'border-accent/50' : ''}`}>
            <div className="flex items-center justify-between">
              <span className={`flex h-14 w-14 items-center justify-center rounded-2xl ${got ? 'bg-accent text-white dark:text-bg' : 'bg-surface2 text-muted'}`}>
                {got ? <Trophy size={26} aria-hidden /> : <Lock size={22} aria-hidden />}
              </span>
              <span className="flex items-center gap-2">
                {b.source === 'demo' && <DemoTag />}
                <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${RARITY[b.rarity]}`}>{b.rarity}</span>
              </span>
            </div>
            <h2 className="mt-3 text-lg font-bold">{b.title}</h2>
            <p className="text-sm text-muted">{b.text}</p>
            <div className="mt-3">{badgeFooter(p, got)}</div>
          </div>);
      })}</div>
    </>
  );
}

function badgeFooter(p: ReturnType<(typeof BADGES)[number]['progress']>, got: boolean) {
  if (got) return <p className="text-sm font-semibold text-success">Earned</p>;
  switch (p.kind) {
    case 'known': return <ProgressBar value={Math.round((Math.min(p.have, p.need) / p.need) * 100)} label={`${Math.min(p.have, p.need)} of ${p.need}`} />;
    case 'loading': return <div role="status" aria-busy="true" aria-label="Loading progress"><Skeleton className="h-6 w-full" /></div>;
    case 'unavailable': return <p className="text-sm text-muted">Unavailable until XP loads.</p>;
    case 'not_applicable': return <p className="text-sm text-muted">Learner accounts only.</p>;
  }
}

export function Profile() {
  const { view: xpView, refresh } = useXp();
  const demo = useDemoProgress();
  useRefreshXpOnMount();
  const retryXp = () => { void refresh(); };
  const { user: account } = useAuth();
  const data = xpView.kind === 'ready' ? xpView.data : null;
  const lv = data ? levelView(data) : null;
  const earned = BADGES.filter((b) => isEarned(b, { server: serverBadgeInput(xpView), demo: { solved: demo.solved, done: demo.done } })).length;
  const hasXp = xpView.kind !== 'not_applicable' && xpView.kind !== 'signed_out';
  // A card whose number is not known yet shows a placeholder, never 0.
  const pending = xpView.kind === 'loading'
    ? <span role="status" aria-busy="true" aria-label="Loading" className="skeleton block h-8 w-16" />
    : <span>–<span className="sr-only"> unavailable</span></span>;
  const stats: Array<{ k: string; v: ReactNode }> = [
    ...(hasXp ? [
      { k: 'Total XP', v: data ? data.total_xp.toLocaleString() : pending },
      { k: 'Current streak', v: data ? `${data.streak_days} ${data.streak_days === 1 ? 'day' : 'days'}` : pending },
    ] : []),
    { k: 'Flags captured (demo)', v: String(demo.solved.length) },
    ...(hasXp ? [{ k: 'Badges', v: data ? `${earned}/${BADGES.length}` : pending }] : []),
  ];
  return (
    <>
      <PageHeader title="Profile" />
      <section className="card flex flex-wrap items-center gap-6">
        {data && lv && <RankBadge level={lv.level} pct={lv.pct} size={120} />}
        {xpView.kind === 'loading' && <Skeleton className="h-[120px] w-[120px] shrink-0 rounded-full" />}
        <div className="min-w-[200px] flex-1">
          <p className="text-3xl font-extrabold">{account?.full_name}</p>
          <p className="text-sm text-muted">{account?.email} · <span className="capitalize">{account?.role}</span></p>
          {data && lv && (<>
            <p className="text-muted">{lv.rank.name} · Level {lv.level}</p>
            <div className="mt-3 max-w-sm"><ProgressBar value={lv.pct} label={`${lv.xpToNext} XP to level ${lv.level + 1}`} /></div>
            {xpView.kind === 'ready' && xpView.failure && <div className="mt-3"><RefreshFailedNote onRetry={retryXp} /></div>}
          </>)}
          {xpView.kind === 'loading' && <div role="status" aria-busy="true" aria-label="Loading your level" className="mt-2 space-y-3"><Skeleton className="h-5 w-40" /><Skeleton className="h-3 w-full max-w-sm" /></div>}
          {xpView.kind === 'error' && <div className="mt-3 max-w-sm"><XpUnavailable failure={xpView.failure} onRetry={retryXp} /></div>}
          {!hasXp && <div className="mt-3 max-w-sm"><XpNotApplicable>XP, levels and streaks are tracked for learner accounts. This account does not have them.</XpNotApplicable></div>}
        </div>
      </section>
      <div className={`mt-4 grid grid-cols-2 gap-4 ${stats.length === 4 ? 'lg:grid-cols-4' : stats.length === 3 ? 'lg:grid-cols-3' : ''}`}>{stats.map((x) => (
        <div key={x.k} className="card"><p className="font-display text-2xl font-extrabold">{x.v}</p><p className="text-sm text-muted">{x.k}</p></div>))}</div>
      <RecentXp />
      <section className="card mt-4" aria-labelledby="rk-h">
        <h2 id="rk-h" className="text-xl font-bold">Rank ladder</h2>
        <ol className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{RANKS.map((r) => {
          const here = !!lv && r.name === lv.rank.name; const reached = !lv || lv.level >= r.from;
          return (<li key={r.name} className={`rounded-xl border p-3 ${here ? 'border-accent bg-accent/10' : 'border-line'} ${reached ? '' : 'border-dashed'}`}>
            <p className="font-bold">{r.name}{here && <span className="ml-2 text-xs font-semibold text-accent">You are here</span>}</p>
            <p className="text-xs text-muted">Level {r.from}+ · {r.tagline}</p></li>);
        })}</ol>
      </section>
      <div className="card mt-4 max-w-xl space-y-3">
        <div className="flex items-center gap-2"><h2 className="text-lg font-bold">Learning profile</h2><DemoTag /></div>
        <p className="text-xs text-muted">Sample values for the demo. They are not read from your account.</p>
        <Row k="Current level" v={user.level} /><Row k="Selected paths" v="Ethical Hacking, Defensive Security" />
        <p className="text-xs text-muted">Changing your learning goals never removes progress you have already earned.</p>
      </div>
    </>
  );
}
const Row = ({ k, v }: { k: string; v: string }) => (<div className="flex justify-between border-b border-line pb-2 text-sm"><span className="text-muted">{k}</span><span>{v}</span></div>);

export function SettingsPage() {
  const { setting, setSetting } = useTheme();
  const toast = useToast();
  const demo = useDemoProgress();
  const opts: ThemeSetting[] = ['light', 'dark', 'system'];
  return (
    <>
      <PageHeader title="Settings" />
      <div className="max-w-xl space-y-4">
        <section className="card"><h2 className="font-semibold">Theme</h2>
          <div className="mt-3 flex gap-2" role="group" aria-label="Theme">{opts.map((o) => (
            <button key={o} aria-pressed={setting === o} onClick={() => setSetting(o)}
              className={`rounded-xl border-2 px-4 py-2 text-sm font-semibold capitalize ${setting === o ? 'border-accent bg-accent/10' : 'border-line'}`}>{o}</button>))}</div></section>
        <section className="card"><h2 className="font-semibold">Password</h2>
          <button className="btn-secondary mt-2" onClick={() => toast('Password change will be available once the backend is connected.', 'info')}>Change password</button></section>
        <section className="card"><h2 className="font-semibold">Demo progress</h2><p className="mt-1 text-sm text-muted">Demo checklists and demo badges are stored in this browser and earn no XP. Resetting clears only those. Your XP, level and streak are kept on your account and are not affected.</p>
          <button className="btn-secondary mt-2" onClick={() => { demo.reset(); toast('Demo progress reset.', 'info'); }}>Reset demo progress</button></section>
      </div>
    </>
  );
}

export function Help() {
  return (<><PageHeader title="Help and Support" />
    <div className="card max-w-xl space-y-2 text-sm"><p><strong>Where do I start?</strong> Your dashboard always shows one recommended next activity.</p>
      <p><strong>What's the difference between progress and skills?</strong> Progress is what you've completed. Skills are what you've demonstrated.</p>
      <p><strong>Are labs safe?</strong> Yes — each lab runs in an isolated, disposable environment with no access to other users or the host.</p></div></>);
}

export function Admin() {
  const [tab, setTab] = useState('Overview');
  const tabs = ['Overview', 'Users', 'Curriculum', 'Assessments', 'Labs', 'CTF'];
  const stats = [{ Icon: Users, k: 'Registered users', v: '128' }, { Icon: Activity, k: 'Active learners (7d)', v: '41' }, { Icon: FileCheck, k: 'Assessments completed', v: '312' }, { Icon: FlaskConical, k: 'Active lab sessions', v: '3' }];
  return (
    <>
      <PageHeader title="Administrator" subtitle="All administrative actions are permission-controlled and logged." />
      <div className="mb-6 flex flex-wrap gap-2" role="tablist">{tabs.map((t) => (
        <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
          className={`rounded-full border-2 px-4 py-1.5 text-sm font-semibold ${tab === t ? 'border-accent bg-accent text-white dark:text-bg' : 'border-line text-muted'}`}>{t}</button>))}</div>
      {tab === 'Overview' ? (<>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{stats.map(({ Icon, k, v }) => (
          <div key={k} className="card"><Icon className="text-accent" size={18} aria-hidden /><p className="mt-2 text-2xl font-bold">{v}</p><p className="text-sm text-muted">{k}</p></div>))}</div>
        <div className="card mt-4"><h2 className="flex items-center gap-2 font-semibold"><AlertTriangle size={16} className="text-warning" aria-hidden /> Platform alerts</h2>
          <p className="mt-2 text-sm text-muted">No alerts. (Placeholder — will show lab and resource warnings.)</p></div>
      </>) : (
        <div className="card"><h2 className="font-semibold">{tab} management</h2>
          <p className="mt-1 text-sm text-muted">This section will be built together with the backend API.</p>
          <div className="mt-4 max-w-xs"><ProgressBar value={0} label="Not yet implemented" /></div></div>)}
    </>
  );
}

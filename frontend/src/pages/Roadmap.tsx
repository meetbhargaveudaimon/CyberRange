import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, Lock, Play, X } from 'lucide-react';
import { PageHeader, ProgressBar, StatusBadge, EmptyState } from '../components/ui';
import { XpTag } from '../components/game';
import { paths, comingSoon } from '../data/mock';
import { useGame } from '../context/game';
import { resolveRoadmap, overallProgress, type ResolvedModule } from '../lib/progress';
import type { Status } from '../components/ui';

/** One node on the trail. Status is shown by icon and label as well as colour. */
function Node({ status }: { status: Status }) {
  const base = 'flex h-12 w-12 items-center justify-center rounded-full border-4 border-bg';
  if (status === 'Completed') return <span className={`${base} bg-success text-white dark:text-bg`}><Check size={22} aria-hidden /></span>;
  if (status === 'In Progress') return <span className={`${base} bg-accent text-white ring-4 ring-accent/30 dark:text-bg`}><Play size={20} fill="currentColor" aria-hidden /></span>;
  if (status === 'Available') return <span className={`${base} bg-surface text-accent ring-2 ring-accent`}><Play size={20} aria-hidden /></span>;
  return <span className={`${base} bg-surface2 text-muted`}><Lock size={18} aria-hidden /></span>;
}

export default function Roadmap() {
  const [path, setPath] = useState('Foundations');
  const g = useGame();
  const map = resolveRoadmap(g.done);
  const [openId, setOpenId] = useState<string | null>(null);
  const stages = map[path];
  const open: ResolvedModule | undefined = stages?.flatMap((x) => x.modules).find((m) => m.id === openId);
  const setOpen = (m: ResolvedModule | null) => setOpenId(m ? m.id : null);

  return (
    <>
      <PageHeader title="My roadmap" subtitle="Follow the trail. The glowing node is your next step." />
      <div className="mb-4 max-w-md"><ProgressBar value={overallProgress(map)} label="Overall progress" /></div>

      <div className="mb-8 flex flex-wrap gap-2" role="tablist" aria-label="Learning paths">
        {paths.map((p) => (
          <button key={p} role="tab" aria-selected={path === p} onClick={() => { setPath(p); setOpen(null); }}
            className={`rounded-full border-2 px-4 py-1.5 text-sm font-semibold ${path === p ? 'border-accent bg-accent text-white dark:text-bg' : 'border-line text-muted hover:text-ink'}`}>
            {p}{comingSoon.includes(p) && ' (soon)'}
          </button>))}
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div>
          {!stages ? <EmptyState title="Coming in a later release" text="This specialization path is planned but not yet available." /> : stages.map((s) => (
            <section key={s.id} className="mb-10" aria-labelledby={`h-${s.id}`}>
              <div className="mb-6 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-2xl border border-line bg-surface p-4">
                <div className="min-w-0 flex-1">
                  <h2 id={`h-${s.id}`} className="text-xl font-bold">{s.name}</h2>
                  <p className="text-sm text-muted">{s.description}</p>
                </div>
                <div className="w-32"><ProgressBar value={s.progress} label="Stage" /></div>
              </div>
              <ol className="relative before:absolute before:inset-y-0 before:left-6 before:border-l-4 before:border-dotted before:border-line md:before:left-1/2 md:before:-translate-x-1/2">
                {s.modules.map((m, idx) => {
                  const right = idx % 2 === 1;
                  return (
                    <li key={m.id} className={`relative mb-6 pl-16 md:w-1/2 ${right ? 'md:ml-auto md:pl-10' : 'md:pl-0 md:pr-10 md:text-right'}`}>
                      <span className={`absolute left-0 top-1/2 -translate-y-1/2 ${right ? 'md:-left-6' : 'md:left-auto md:-right-6 md:translate-x-0'}`}><Node status={m.status} /></span>
                      <button onClick={() => setOpen(m)} aria-label={`${m.title}, ${m.status}`}
                        className={`card card-hover w-full text-left ${m.status === 'In Progress' ? 'border-accent' : ''} ${m.status === 'Locked' ? 'bg-surface2' : ''} ${right ? '' : 'md:text-right'}`}>
                        <span className="block text-base font-bold">{m.title}</span>
                        <span className={`mt-2 flex flex-wrap items-center gap-2 ${right ? '' : 'md:justify-end'}`}>
                          <StatusBadge status={m.status} />
                          {m.status !== 'Completed' && <XpTag amount={m.xp ?? 40} />}
                        </span>
                      </button>
                    </li>);
                })}
              </ol>
            </section>))}
        </div>

        <aside aria-live="polite" className={open ? 'fixed inset-x-0 bottom-0 z-30 max-h-[75vh] overflow-y-auto rounded-t-3xl border-t border-line bg-surface p-5 shadow-2xl lg:static lg:max-h-none lg:rounded-none lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none' : ''}>
          {open ? (
            <div className="lg:card lg:sticky lg:top-0">
              <div className="flex items-start justify-between"><h2 className="text-xl font-bold">{open.title}</h2>
                <button onClick={() => setOpen(null)} aria-label="Close details" className="p-1"><X size={18} /></button></div>
              <div className="mt-1 flex items-center gap-3"><StatusBadge status={open.status} />{open.status !== 'Completed' && <XpTag amount={open.xp ?? 40} />}</div>
              {open.status === 'Locked' && (
                <p className="mt-3 rounded-xl border border-warning/40 bg-warning/10 p-3 text-sm">
                  Locked. Complete first: <strong>{open.prerequisites.join(', ')}</strong>
                </p>)}
              <Detail title="Objectives" items={open.objectives} />
              <Detail title="Skills you build" items={open.skills} />
              <Detail title="Prerequisites" items={open.prerequisites.length ? open.prerequisites : ['None']} />
              <Detail title="Activities" items={open.activities} />
              <Detail title="Assessment" items={[open.assessment]} />
              {open.status !== 'Locked' && (open.to
                ? <Link to={open.to} className="btn-primary mt-4 w-full">{open.status === 'Completed' ? 'Review' : open.status === 'In Progress' ? 'Continue' : 'Start'}</Link>
                : <p className="mt-4 rounded-xl bg-surface2 p-3 text-sm text-muted">Content for this module is not available yet.</p>)}
            </div>
          ) : <div className="hidden lg:block"><EmptyState title="Select a node" text="Pick any module on the trail to see what it teaches and what unlocks it." /></div>}
        </aside>
      </div>
    </>
  );
}

function Detail({ title, items }: { title: string; items: string[] }) {
  return (<div className="mt-4"><h3 className="text-sm font-bold">{title}</h3>
    <ul className="mt-1 list-disc pl-5 text-sm text-muted">{items.map((i) => <li key={i}>{i}</li>)}</ul></div>);
}

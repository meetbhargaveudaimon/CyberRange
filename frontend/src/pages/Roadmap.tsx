import { useState } from 'react';
import { X } from 'lucide-react';
import { PageHeader, EmptyState, DifficultyBadge } from '../components/ui';
import { useLearningPath, useLearningPaths } from '../hooks/useLearningPaths';
import { difficultyFor, formatMinutes } from '../lib/learningPaths';

/** One node on the trail. Neutral on purpose: it shows the module's order, not a progress state. */
function Node({ order }: { order: number }) {
  return (
    <span className="flex h-12 w-12 items-center justify-center rounded-full border-4 border-bg bg-surface font-display text-base font-bold text-ink ring-2 ring-line" aria-hidden>
      {order}
    </span>
  );
}

/** Loading, error (with retry) and empty messages share one look. */
function Notice({ kind, children, onRetry }: { kind: 'loading' | 'error'; children: string; onRetry?: () => void }) {
  return (
    <div className={`card mb-6 text-sm ${kind === 'error' ? 'border-warning' : 'text-muted'}`} role={kind === 'error' ? 'alert' : 'status'}>
      {children}
      {onRetry && <button className="ml-3 font-semibold text-accent underline" onClick={onRetry}>Retry</button>}
    </div>
  );
}

export default function Roadmap() {
  const list = useLearningPaths();
  const [chosenId, setChosenId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

  // The chosen tab, or the first path (alphabetically) until the learner picks one.
  const selected = list.paths.find((p) => p.id === chosenId) ?? list.paths[0] ?? null;
  const detail = useLearningPath(selected?.id ?? null);

  const courses = detail.roadmap?.courses ?? [];
  const openCourse = courses.find((c) => c.modules.some((m) => m.id === openId));
  const open = openCourse?.modules.find((m) => m.id === openId);
  const choose = (id: string) => { setChosenId(id); setOpenId(null); };

  return (
    <>
      <PageHeader title="My roadmap" subtitle="Courses and modules in each learning path." />

      {list.status === 'loading' && <Notice kind="loading">Loading learning paths…</Notice>}
      {list.status === 'error' && <Notice kind="error" onRetry={list.reload}>{list.error ?? 'Unable to load learning paths.'}</Notice>}
      {list.status === 'success' && list.paths.length === 0 && (
        <EmptyState title="No learning paths available" text="Published learning paths will appear here when they become available." />
      )}

      {list.paths.length > 0 && (
        <div className="mb-6 flex flex-wrap gap-2" role="tablist" aria-label="Learning paths">
          {list.paths.map((p) => (
            <button key={p.id} role="tab" id={`tab-${p.id}`} aria-selected={selected?.id === p.id} aria-controls="path-panel" onClick={() => choose(p.id)}
              className={`rounded-full border-2 px-4 py-1.5 text-sm font-semibold ${selected?.id === p.id ? 'border-accent bg-accent text-white dark:text-bg' : 'border-line text-muted hover:text-ink'}`}>
              {p.title}
            </button>))}
        </div>
      )}

      {selected && (
        <div id="path-panel" role="tabpanel" aria-labelledby={`tab-${selected.id}`}>
          <section className="card mb-6" aria-label="About this path">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-bold">{selected.title}</h2>
              <DifficultyBadge level={difficultyFor(selected.level)} />
              <span className="text-sm text-muted">{selected.estimated_hours} hours estimated</span>
            </div>
            {selected.description && <p className="mt-2 max-w-3xl text-sm text-muted">{selected.description}</p>}
          </section>

          {detail.status === 'loading' && <Notice kind="loading">Loading courses…</Notice>}
          {detail.status === 'error' && <Notice kind="error" onRetry={detail.reload}>{detail.error ?? 'Unable to load this learning path.'}</Notice>}

          {detail.status === 'success' && courses.length === 0 && (
            <EmptyState title="No courses published yet." text="Courses for this path will appear here once they are published." />
          )}

          {courses.length > 0 && (
            <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
              <div>
                {courses.map((c) => (
                  <section key={c.id} className="mb-10" aria-labelledby={`h-${c.id}`}>
                    <div className="mb-6 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-2xl border border-line bg-surface p-4">
                      <div className="min-w-0 flex-1">
                        <h3 id={`h-${c.id}`} className="text-xl font-bold">{c.title}</h3>
                        <p className="text-sm text-muted">{c.description}</p>
                      </div>
                      <p className="text-sm font-semibold text-muted">{c.moduleCount} {c.moduleCount === 1 ? 'module' : 'modules'}</p>
                    </div>
                    {c.modules.length === 0 ? (
                      <p className="mb-6 rounded-xl bg-surface2 p-3 text-sm text-muted">No modules published yet for this course.</p>
                    ) : (
                      <ol className="relative before:absolute before:inset-y-0 before:left-6 before:border-l-4 before:border-dotted before:border-line md:before:left-1/2 md:before:-translate-x-1/2">
                        {c.modules.map((m, idx) => {
                          const right = idx % 2 === 1;
                          return (
                            <li key={m.id} className={`relative mb-6 pl-16 md:w-1/2 ${right ? 'md:ml-auto md:pl-10' : 'md:pl-0 md:pr-10 md:text-right'}`}>
                              <span className={`absolute left-0 top-1/2 -translate-y-1/2 ${right ? 'md:-left-6' : 'md:left-auto md:-right-6 md:translate-x-0'}`}><Node order={m.sequence_order} /></span>
                              <button onClick={() => setOpenId(m.id)} aria-pressed={openId === m.id} aria-label={`Module ${m.sequence_order}: ${m.title}, ${formatMinutes(m.estimated_minutes)}`}
                                className={`card card-hover w-full text-left ${openId === m.id ? 'border-accent' : ''} ${right ? '' : 'md:text-right'}`}>
                                <span className="block text-base font-bold">{m.title}</span>
                                <span className="mt-1 block text-sm text-muted">{formatMinutes(m.estimated_minutes)}</span>
                              </button>
                            </li>);
                        })}
                      </ol>
                    )}
                  </section>))}
              </div>

              <aside aria-live="polite" className={open ? 'fixed inset-x-0 bottom-0 z-30 max-h-[75vh] overflow-y-auto rounded-t-3xl border-t border-line bg-surface p-5 shadow-2xl lg:static lg:max-h-none lg:rounded-none lg:border-0 lg:bg-transparent lg:p-0 lg:shadow-none' : ''}>
                {open && openCourse ? (
                  <div className="lg:card lg:sticky lg:top-0">
                    <div className="flex items-start justify-between">
                      <h2 className="text-xl font-bold">{open.title}</h2>
                      <button onClick={() => setOpenId(null)} aria-label="Close details" className="p-1"><X size={18} /></button>
                    </div>
                    <dl className="mt-3 space-y-2 text-sm">
                      <div><dt className="font-bold">Course</dt><dd className="text-muted">{openCourse.title}</dd></div>
                      <div><dt className="font-bold">Order</dt><dd className="text-muted">Module {open.sequence_order} of {openCourse.moduleCount}</dd></div>
                      <div><dt className="font-bold">Estimated duration</dt><dd className="text-muted">{formatMinutes(open.estimated_minutes)}</dd></div>
                      <div><dt className="font-bold">Description</dt><dd className="text-muted">{open.description}</dd></div>
                    </dl>
                    <p className="mt-4 rounded-xl bg-surface2 p-3 text-sm text-muted">Module progress and lesson access will be available in a later phase.</p>
                  </div>
                ) : (
                  <div className="hidden lg:block"><EmptyState title="Select a module" text="Pick any module on the trail to see its description and estimated duration." /></div>
                )}
              </aside>
            </div>
          )}
        </div>
      )}
    </>
  );
}

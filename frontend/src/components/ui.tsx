import type { ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { CheckCircle2, Circle, CircleDot, Lock, ChevronRight, Inbox } from 'lucide-react';
import { PROFICIENCY, type Proficiency } from '../lib/proficiency';

/* ---------- Progress ---------- */
export function ProgressBar({ value, label, name }: { value: number; label?: string; name?: string }) {
  return (
    <div>
      {label && (
        <div className="mb-1 flex justify-between text-xs text-muted">
          <span>{label}</span>
          <span>{value}%</span>
        </div>
      )}
      <div
        className="h-2 w-full overflow-hidden rounded-full bg-surface2"
        role="progressbar"
        aria-label={label ?? name ?? 'Progress'}
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

/* ---------- Difficulty ---------- */
export type Difficulty = 'Beginner' | 'Intermediate' | 'Advanced';
const diffStyle: Record<Difficulty, string> = {
  Beginner: 'text-success border-success/40 bg-success/10',
  Intermediate: 'text-warning border-warning/40 bg-warning/10',
  Advanced: 'text-danger border-danger/40 bg-danger/10',
};
const diffBars: Record<Difficulty, number> = { Beginner: 1, Intermediate: 2, Advanced: 3 };
export function DifficultyBadge({ level }: { level: Difficulty }) {
  // Signal bars plus the word: difficulty is never conveyed by colour alone.
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold ${diffStyle[level]}`}>
      <span aria-hidden className="flex h-3 items-end gap-0.5">
        {[1, 2, 3].map((i) => <span key={i} className={`w-1 rounded-sm bg-current ${i <= diffBars[level] ? '' : 'opacity-25'}`} style={{ height: `${i * 4}px` }} />)}
      </span>
      {level}
    </span>
  );
}

/* ---------- Status ---------- */
export type Status = 'Completed' | 'In Progress' | 'Available' | 'Locked';
export function StatusBadge({ status }: { status: Status }) {
  const map = {
    Completed: { Icon: CheckCircle2, cls: 'text-success' },
    'In Progress': { Icon: CircleDot, cls: 'text-accent' },
    Available: { Icon: Circle, cls: 'text-muted' },
    Locked: { Icon: Lock, cls: 'text-muted' },
  }[status];
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-medium ${map.cls}`}>
      <map.Icon size={14} aria-hidden /> {status}
    </span>
  );
}

/* ---------- Skill proficiency (5 states from spec §13) ---------- */
export function SkillIndicator({ level }: { level: Proficiency }) {
  const idx = PROFICIENCY.indexOf(level);
  return (
    <div className="flex items-center gap-2">
      <div className="flex gap-1" aria-hidden>
        {[1, 2, 3, 4].map((i) => (
          <span key={i} className={`h-2 w-6 rounded-sm ${i <= idx ? 'bg-accent' : 'bg-surface2'}`} />
        ))}
      </div>
      <span className="text-xs text-muted">{level}</span>
    </div>
  );
}

/* ---------- Page header / breadcrumb / empty ---------- */
const AREA: Record<string, string> = {
  roadmap: 'learn', academy: 'learn', quiz: 'learn', labs: 'practice', ctf: 'practice', missions: 'practice',
  skills: 'progress', achievements: 'progress', profile: 'account', settings: 'account', help: 'account', admin: 'admin',
};
const SLUG: Record<string, string> = { achievements: 'badges' };

/** Shell-style location, e.g. ~/practice/ctf. Decorative: the real page name is the h1. */
function routePath(pathname: string) {
  const parts = pathname.replace(/^\/app\/?/, '').split('/').filter(Boolean);
  if (parts.length === 0) return '~/dashboard';
  const first = parts[0];
  return ['~', AREA[first], SLUG[first] ?? first, ...parts.slice(1)].filter(Boolean).join('/');
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <p aria-hidden className="mb-1 flex items-center gap-2 font-mono text-xs text-muted">
          <span className="h-2 w-2 rounded-full bg-success" />{routePath(pathname)}
        </p>
        <h1 className="text-3xl font-extrabold leading-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

/** A window-style surface for the places where the learner actually does something (terminal, briefing, flag entry). */
export function Panel({ title, children, className = '', right }: { title: string; children: ReactNode; className?: string; right?: ReactNode }) {
  return (
    <section aria-label={title} className={`overflow-hidden rounded-2xl border border-line bg-surface ${className}`}>
      <div className="flex items-center gap-3 border-b border-line bg-surface2 px-4 py-2">
        <span aria-hidden className="flex gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-danger/70" /><span className="h-2.5 w-2.5 rounded-full bg-warning/70" /><span className="h-2.5 w-2.5 rounded-full bg-success/70" /></span>
        <span className="font-mono text-xs text-muted">{title}</span>
        {right && <span className="ml-auto">{right}</span>}
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

export function Breadcrumb({ items }: { items: { label: string; to?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-sm text-muted">
      {items.map((it, i) => (
        <span key={i} className="flex items-center gap-1">
          {i > 0 && <ChevronRight size={14} aria-hidden />}
          {it.to ? (
            <Link to={it.to} className="hover:text-ink">{it.label}</Link>
          ) : (
            <span className="text-ink">{it.label}</span>
          )}
        </span>
      ))}
    </nav>
  );
}

export function EmptyState({ title, text }: { title: string; text: string }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line p-10 text-center">
      <Inbox size={28} className="text-muted" aria-hidden />
      <p className="font-semibold">{title}</p>
      <p className="max-w-sm text-sm text-muted">{text}</p>
    </div>
  );
}

export function Skeleton({ className = 'h-24' }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden />;
}

/* ---------- Confirm dialog ---------- */
export function ConfirmDialog({
  open, title, text, confirmLabel = 'Confirm', onConfirm, onCancel,
}: { open: boolean; title: string; text: string; confirmLabel?: string; onConfirm: () => void; onCancel: () => void }) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true" aria-labelledby="dlg-title">
      <div className="card w-full max-w-md">
        <h2 id="dlg-title" className="text-lg font-semibold">{title}</h2>
        <p className="mt-2 text-sm text-muted">{text}</p>
        <div className="mt-5 flex justify-end gap-2">
          <button className="btn-secondary" onClick={onCancel}>Cancel</button>
          <button className="btn-primary" onClick={onConfirm}>{confirmLabel}</button>
        </div>
      </div>
    </div>
  );
}

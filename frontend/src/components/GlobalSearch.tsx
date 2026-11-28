import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import { challenges, labs, roadmap } from '../data/mock';

interface Hit { label: string; kind: string; to: string }

const pages: Hit[] = [
  ['Dashboard', '/app'], ['My roadmap', '/app/roadmap'], ['Cyber Academy', '/app/academy'], ['Virtual labs', '/app/labs'], ['CTF Arena', '/app/ctf'],
  ['Missions', '/app/missions'], ['My skills', '/app/skills'], ['Badges', '/app/achievements'], ['Profile', '/app/profile'], ['Settings', '/app/settings'],
].map(([label, to]) => ({ label, kind: 'Page', to }));

/** Real search over everything the app knows about. Press / to focus, arrow keys to choose, Enter to open. */
export default function GlobalSearch() {
  const nav = useNavigate();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const index = useMemo<Hit[]>(() => [
    ...pages,
    ...Object.values(roadmap).flat().flatMap((s) => s.modules).map((m) => ({ label: m.title, kind: 'Module', to: m.to ?? '/app/roadmap' })),
    ...labs.map((l) => ({ label: l.title, kind: 'Lab', to: l.available ? `/app/labs/${l.id}` : '/app/labs' })),
    ...challenges.map((c) => ({ label: c.title, kind: 'Challenge', to: '/app/ctf' })),
  ], []);
  const hits = q.trim() ? index.filter((h) => h.label.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 7) : [];

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(t.tagName) && !t.isContentEditable) { e.preventDefault(); input.current?.focus(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const go = (h: Hit) => { nav(h.to); setQ(''); setOpen(false); input.current?.blur(); };
  const show = open && q.trim().length > 0;

  return (
    <div className="relative w-full max-w-sm">
      <Search size={16} className="pointer-events-none absolute left-3 top-2.5 text-muted" aria-hidden />
      <input
        ref={input} className="input pl-9 pr-9" placeholder="Search labs, modules, flags" aria-label="Search the platform"
        role="combobox" aria-expanded={show} aria-controls={`${id}-list`} aria-autocomplete="list" aria-activedescendant={show && hits[active] ? `${id}-${active}` : undefined}
        value={q} onChange={(e) => { setQ(e.target.value); setActive(0); setOpen(true); }} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, hits.length - 1)); }
          else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === 'Enter' && hits[active]) { e.preventDefault(); go(hits[active]); }
          else if (e.key === 'Escape') { setQ(''); setOpen(false); }
        }}
      />
      <kbd aria-hidden className="pointer-events-none absolute right-2.5 top-2 rounded border border-line px-1.5 font-mono text-xs text-muted">/</kbd>
      {show && (
        <ul id={`${id}-list`} role="listbox" aria-label="Search results" className="absolute z-40 mt-2 w-full overflow-hidden rounded-xl border border-line bg-surface shadow-xl">
          {hits.length === 0 && <li className="px-3 py-3 text-sm text-muted">No matches for “{q}”.</li>}
          {hits.map((h, i) => (
            <li key={h.kind + h.label} id={`${id}-${i}`} role="option" aria-selected={i === active} onMouseDown={(e) => { e.preventDefault(); go(h); }} onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-center justify-between gap-3 px-3 py-2 text-sm ${i === active ? 'bg-accent text-white dark:text-bg' : ''}`}>
              <span className="font-medium">{h.label}</span><span className={`text-xs ${i === active ? 'opacity-90' : 'text-muted'}`}>{h.kind}</span>
            </li>))}
        </ul>
      )}
    </div>
  );
}

import { useState } from 'react';
import { CheckCircle2, Lightbulb, X } from 'lucide-react';
import { PageHeader, DifficultyBadge, EmptyState, Panel } from '../components/ui';
import { PointsNote, PointsTag } from '../components/game';
import { DemoNotice } from '../components/DemoNotice';
import { challenges, type Challenge } from '../data/mock';
import { useDemoProgress } from '../context/demo';
import { HINT_COST_POINTS, ctfScore, pointsDisplay } from '../lib/ctfPoints';

const cats = ['All', 'Web Security', 'Networking', 'Linux', 'Cryptography', 'General Security'];
const diffs = ['All', 'Beginner', 'Intermediate', 'Advanced'];

export default function CTF() {
  const demo = useDemoProgress();
  const [cat, setCat] = useState('All');
  const [diff, setDiff] = useState('All');
  const [q, setQ] = useState('');
  const [openId, setOpenId] = useState<string | null>(null);
  const [flag, setFlag] = useState('');
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const open: Challenge | undefined = challenges.find((c) => c.id === openId);
  const solved = (c: Challenge) => demo.solved.includes(c.id);
  const shown = challenges.filter((c) => (cat === 'All' || c.category === cat) && (diff === 'All' || c.difficulty === diff) && c.title.toLowerCase().includes(q.toLowerCase()));
  const shownPoints = (c: Challenge) => pointsDisplay(c.points, solved(c), demo.hinted.includes(c.id));
  const score = ctfScore(challenges, demo.solved, demo.hinted);

  const submit = () => {
    if (!open) return;
    // TODO: POST /ctf/{id}/submit. Validation must happen on the server, never in the browser.
    if (flag.trim() === open.flag) {
      demo.solveChallenge(open.id);
      setMsg({ ok: true, text: 'Correct. Flag captured.' });
    } else {
      setMsg({ ok: false, text: 'Not quite. Check your answer and the required format, then try again.' });
    }
  };
  const pick = (c: Challenge) => { setOpenId(c.id); setFlag(''); setMsg(null); };

  return (
    <>
      <PageHeader title="CTF Arena" subtitle={`${demo.solved.length} of ${challenges.length} flags captured · ${score} points`} />
      <DemoNotice />
      <div className="mb-4 flex flex-wrap gap-3">
        <input className="input max-w-xs" placeholder="Search challenges…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search challenges" />
        <select className="input max-w-[200px]" value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Category">{cats.map((c) => <option key={c}>{c}</option>)}</select>
        <select className="input max-w-[160px]" value={diff} onChange={(e) => setDiff(e.target.value)} aria-label="Difficulty">{diffs.map((c) => <option key={c}>{c}</option>)}</select>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
        {shown.length === 0 ? <EmptyState title="No challenges found" text="Try changing your filters." /> : (
          <div className="grid gap-4 sm:grid-cols-2">{shown.map((c) => (
            <button key={c.id} onClick={() => pick(c)} aria-pressed={openId === c.id}
              className={`card card-hover text-left ${openId === c.id ? 'border-accent' : ''} ${solved(c) ? 'bg-success/5' : ''}`}>
              <div className="flex items-center justify-between"><span className="font-mono text-xs text-muted">{c.category.toLowerCase().replace(/ /g, '-')}</span>
                {solved(c) && <span className="flex items-center gap-1 text-sm font-semibold text-success"><CheckCircle2 size={16} aria-hidden /> Captured</span>}</div>
              <h2 className="mt-1 text-lg font-bold">{c.title}</h2>
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2"><DifficultyBadge level={c.difficulty} /><PointsTag display={shownPoints(c)} /></div>
            </button>))}</div>)}

        <aside aria-live="polite">
          {open ? (
            <Panel title={`briefing/${open.id}`} className="sticky top-0" right={<button onClick={() => setOpenId(null)} aria-label="Close"><X size={14} /></button>}>
              <h2 className="text-xl font-bold">{open.title}</h2>
              <div className="mt-2 flex flex-wrap items-center gap-3"><DifficultyBadge level={open.difficulty} /><PointsTag display={shownPoints(open)} /></div>
              <PointsNote display={shownPoints(open)} />
              <p className="mt-3 text-sm">{open.scenario}</p>
              <p className="mt-3 text-sm text-muted">Format: <code className="font-mono">{open.format}</code></p>
              {demo.hinted.includes(open.id)
                ? <p className="mt-3 rounded-xl bg-surface2 p-3 text-sm"><span className="font-semibold">Hint:</span> {open.hint}</p>
                : !solved(open) && <button className="btn-secondary mt-3" onClick={() => demo.takeHint(open.id)}><Lightbulb size={16} aria-hidden /> Show hint (−{HINT_COST_POINTS} points)</button>}
              {solved(open) ? <p className="mt-4 flex items-center gap-2 font-semibold text-success"><CheckCircle2 size={16} aria-hidden /> You captured this flag</p> : (
                <form className="mt-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); submit(); }}>
                  <input className="input font-mono" value={flag} onChange={(e) => setFlag(e.target.value)} placeholder="CR{...}" aria-label="Flag" />
                  <button className="btn-primary">Submit</button>
                </form>)}
              {msg && <p role="alert" className={`mt-3 text-sm ${msg.ok ? 'text-success' : 'text-danger'}`}>{msg.text}</p>}
            </Panel>
          ) : <EmptyState title="Pick a challenge" text="Select a card to read the briefing and submit a flag." />}
        </aside>
      </div>
    </>
  );
}

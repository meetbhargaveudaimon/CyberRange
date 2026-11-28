import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Lock, Clock, Loader2, CheckSquare, Square, RotateCcw, Power } from 'lucide-react';
import { PageHeader, DifficultyBadge, ConfirmDialog, Breadcrumb, Panel } from '../components/ui';
import { labs } from '../data/mock';
import { useGame } from '../context/game';
import { XpTag } from '../components/game';

export function LabsHome() {
  return (
    <>
      <PageHeader title="Virtual Labs" subtitle="Practise in isolated, disposable environments." />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {labs.map((l) => (
          <div key={l.id} className="card card-hover flex flex-col">
            <p className="text-xs text-muted">{l.path}</p>
            <h2 className="mt-1 text-lg font-semibold">{l.title}</h2>
            <p className="mt-2 flex-1 text-sm text-muted">{l.description}</p>
            <div className="mt-3 flex items-center gap-3 text-sm"><DifficultyBadge level={l.difficulty} /><span className="flex items-center gap-1 text-muted"><Clock size={14} aria-hidden />{l.minutes} min</span><span className="ml-auto"><XpTag amount={80} /></span></div>
            <p className="mt-2 text-xs text-muted">Skills: {l.skills.join(', ')}</p>
            {l.available
              ? <Link to={`/app/labs/${l.id}`} className="btn-primary mt-4">View lab</Link>
              : <p className="mt-4 flex items-center gap-2 rounded-lg bg-surface2 p-2 text-sm text-muted"><Lock size={14} aria-hidden /> {l.prerequisite}</p>}
          </div>))}
      </div>
    </>
  );
}

export function LabDetail() {
  const { id } = useParams();
  const lab = labs.find((l) => l.id === id) ?? labs[0];
  return (
    <>
      <div className="mb-4"><Breadcrumb items={[{ label: 'Virtual Labs', to: '/app/labs' }, { label: lab.title }]} /></div>
      <PageHeader title={lab.title} subtitle={lab.description} />
      <Panel title={`labs/${lab.id}/briefing`} className="max-w-2xl"><div className="space-y-4">
        <section><h2 className="font-semibold">Scenario</h2><p className="text-sm text-muted">You have access to a training server. Explore it using the command line.</p></section>
        <section><h2 className="font-semibold">Learning objectives</h2><ul className="list-disc pl-5 text-sm"><li>Navigate directories</li><li>List and read files</li></ul></section>
        <section><h2 className="font-semibold">Before you start</h2><p className="text-sm text-muted">Estimated {lab.minutes} minutes. The environment is private to you and is deleted when you finish or the timer expires.</p></section>
        <div className="flex items-center gap-3"><Link to={`/app/labs/${lab.id}/run`} className="btn-primary">Start lab</Link><XpTag amount={80} /></div>
      </div></Panel>
    </>
  );
}

type State = 'Not Started' | 'Preparing Environment' | 'Running' | 'Completed' | 'Failed' | 'Expired' | 'Terminating';

const tasks = ['Print the current directory', 'List all files, including hidden ones', 'Read the file notes.txt'];

export function LabWorkspace() {
  const nav = useNavigate();
  const game = useGame();
  const { id } = useParams();
  const lab = labs.find((l) => l.id === id) ?? labs[0];
  const [state, setState] = useState<State>('Preparing Environment');
  const [secs, setSecs] = useState(30 * 60);
  const [done, setDone] = useState<boolean[]>(tasks.map(() => false));
  const [lines, setLines] = useState<string[]>([]);
  const [cmd, setCmd] = useState('');
  const [confirm, setConfirm] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const start = () => {
    setState('Preparing Environment'); setLines([]); setDone(tasks.map(() => false)); setSecs(30 * 60);
    setTimeout(() => { setState('Running'); setLines(['Welcome to the CyberRange Linux lab.', 'Type commands below.']); }, 1500); // TODO: POST /labs/start + WebSocket
  };
  // Initial environment start-up (simulated). State begins as 'Preparing Environment', so no synchronous setState here.
  useEffect(() => {
    const t = setTimeout(() => { setState('Running'); setLines(['Welcome to the CyberRange Linux lab.', 'Type commands below.']); }, 1500);
    return () => clearTimeout(t);
  }, []);

  useEffect(() => {
    if (state !== 'Running') return;
    const t = setInterval(() => setSecs((s) => { if (s <= 1) { setState('Expired'); return 0; } return s - 1; }), 1000);
    return () => clearInterval(t);
  }, [state]);
  useEffect(() => { endRef.current?.scrollIntoView(); }, [lines]);

  const run = (c: string) => {
    const t = c.trim();
    let out: string[] = [];
    const mark = (i: number) => setDone((d) => d.map((x, k) => (k === i ? true : x)));
    if (t === 'pwd') { out = ['/home/learner']; mark(0); }
    else if (t === 'ls') out = ['notes.txt', 'docs'];
    else if (t === 'ls -a' || t === 'ls -la') { out = ['.  ..  .secret  notes.txt  docs']; mark(1); }
    else if (t.startsWith('cat notes.txt')) { out = ['Remember: always get permission before testing a system.']; mark(2); }
    else if (t === 'help') out = ['Try: pwd, ls, ls -a, cat notes.txt'];
    else if (t) out = [`${t.split(' ')[0]}: command not available in this simulated preview`];
    setLines((l) => [...l, `learner@lab:~$ ${t}`, ...out]);
  };

  useEffect(() => { if (state === 'Running' && done.every(Boolean)) { setState('Completed'); game.award(80, 'Lab complete', `lab:${lab.id}`); } }, [done, state]); // eslint-disable-line

  const end = () => {
    setConfirm(false); setState('Terminating');
    setTimeout(() => nav('/app/labs'), 1200); // TODO: DELETE /labs/session
  };
  const mm = String(Math.floor(secs / 60)).padStart(2, '0'), ss = String(secs % 60).padStart(2, '0');
  const busy = state === 'Preparing Environment' || state === 'Terminating';

  return (
    <>
      <h1 className="sr-only">{lab.title} — lab workspace</h1>
      <div className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-3">
        <span className="flex items-center gap-2 text-sm font-medium">{busy && <Loader2 size={14} className="animate-spin" aria-hidden />} Status: <strong>{state}</strong></span>
        <span className="flex items-center gap-1 font-mono text-sm"><Clock size={14} aria-hidden /> {mm}:{ss}</span>
        <div className="ml-auto flex gap-2">
          <button className="btn-secondary" onClick={start} disabled={busy}><RotateCcw size={14} /> Restart Lab</button>
          <button className="btn-primary" onClick={() => setConfirm(true)} disabled={state === 'Terminating'}><Power size={14} /> End Lab</button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Panel title="objectives" className="h-fit">
          <h2 className="sr-only">Objectives</h2>
          <ul className="mt-2 space-y-2 text-sm">{tasks.map((t, i) => (
            <li key={t} className="flex items-start gap-2">{done[i] ? <CheckSquare size={16} className="mt-0.5 text-success" aria-label="Done" /> : <Square size={16} className="mt-0.5 text-muted" aria-label="Not done" />} {t}</li>))}</ul>
          <details className="mt-4 text-sm"><summary className="cursor-pointer font-medium">Need a hint?</summary><p className="mt-1 text-muted">Hidden files start with a dot. Try the -a option.</p></details>
        </Panel>
        <section aria-label="Terminal" className="flex min-h-[380px] flex-col overflow-hidden rounded-xl border border-line bg-[#100E26] text-[#F4F2FF]">
          <div className="border-b border-[#2B2656] px-4 py-2 text-xs text-[#B2ADD4]">Environment: training-linux · isolated · no internet access</div>
          <div className="flex-1 overflow-y-auto p-4 font-mono text-[13px] leading-relaxed">
            {state === 'Preparing Environment' && <p>Preparing your environment…</p>}
            {state === 'Terminating' && <p>Terminating environment…</p>}
            {state === 'Expired' && <p>Session expired. Restart the lab to continue.</p>}
            {lines.map((l, i) => <div key={i} className="whitespace-pre-wrap">{l}</div>)}
            <div ref={endRef} />
          </div>
          <form onSubmit={(e) => { e.preventDefault(); run(cmd); setCmd(''); }} className="flex items-center gap-2 border-t border-[#2B2656] px-4 py-2 font-mono text-[13px]">
            <span className="text-[#38D6AA]">$</span>
            <input value={cmd} onChange={(e) => setCmd(e.target.value)} disabled={state !== 'Running'} aria-label="Terminal input" autoComplete="off" spellCheck={false}
              className="flex-1 bg-transparent outline-none placeholder:text-[#B2ADD4]" placeholder={state === 'Running' ? 'type a command' : 'terminal unavailable'} />
          </form>
        </section>
      </div>
      <p className="mt-2 text-xs text-muted">Preview terminal — will be replaced by xterm.js connected to a Docker container over WebSocket.</p>
      <ConfirmDialog open={confirm} title="End this lab?" text="Your environment will be deleted. Completed objectives are kept." confirmLabel="End Lab" onConfirm={end} onCancel={() => setConfirm(false)} />
    </>
  );
}

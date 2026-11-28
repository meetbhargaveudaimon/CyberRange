import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Circle } from 'lucide-react';
import { PageHeader, DifficultyBadge } from '../components/ui';
import { nextActivity } from '../data/mock';
import { resolveRoadmap, flatModules, nextUp } from '../lib/progress';
import { useGame } from '../context/game';
import { XpTag } from '../components/game';

export function Academy() {
  const [q, setQ] = useState('');
  const g = useGame();
  const map = resolveRoadmap(g.done);
  const modules = flatModules(map);
  const next = nextUp(map);
  const shown = modules.filter((m) => m.title.toLowerCase().includes(q.toLowerCase()));
  return (
    <>
      <PageHeader title="Cyber Academy" subtitle="Structured lessons organised by your roadmap." />
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-accent p-5 text-white dark:text-bg">
        <div>
          <p className="text-sm font-semibold opacity-90">Pick up where you left off</p>
          <h2 className="mt-1 text-2xl font-extrabold">{next ? next.title : 'All available lessons complete'}</h2>
        </div>
        <Link to={next?.to ?? '/app/roadmap'} className="rounded-xl bg-white px-5 py-2.5 font-bold text-accent shadow-[0_3px_0_rgb(0_0_0/0.25)] dark:bg-bg">{next ? 'Continue' : 'View roadmap'}</Link>
      </section>
      <div className="my-6 max-w-sm"><input className="input" placeholder="Search modules…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search modules" /></div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((m) => (
          <div key={m.id} className="card card-hover">
            <p className="text-xs text-muted">{m.path}</p>
            <h3 className="mt-1 font-semibold">{m.title}</h3>
            <p className="mt-2 text-sm text-muted">{m.objectives[0]}</p>
            <div className="mt-3 flex items-center justify-between"><DifficultyBadge level="Beginner" />
              <span className="flex items-center gap-2 text-xs text-muted">{m.status === 'Completed' ? 'Completed' : m.status === 'Locked' ? 'Locked' : m.to ? <XpTag amount={m.xp ?? 40} /> : 'Coming soon'}</span></div>
          </div>))}
      </div>
    </>
  );
}

const lessons = [
  { id: 1, title: 'What is a network?', done: true },
  { id: 2, title: 'IP addresses and ports', done: false },
  { id: 3, title: 'DNS and HTTP', done: false },
];

export function Lesson() {
  const game = useGame();
  const [i, setI] = useState(1);
  const l = lessons[i];
  return (
    <>
      <PageHeader title="Introduction to Networking" subtitle="Foundations · Stage 2" />
      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <nav className="card h-fit" aria-label="Lessons">
          <ul className="space-y-1">{lessons.map((x, idx) => (
            <li key={x.id}><button onClick={() => setI(idx)} aria-current={idx === i}
              className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm ${idx === i ? 'bg-accent text-white dark:text-bg' : 'hover:bg-surface2'}`}>
              {x.done ? <CheckCircle2 size={16} className="text-success" aria-label="Completed" /> : <Circle size={16} aria-label="Not completed" />} {x.title}</button></li>))}</ul>
        </nav>
        <article className="card">
          <h2 className="text-3xl font-extrabold">{l.title}</h2>
          <div className="mt-3 rounded-lg bg-surface2 p-4 text-sm">
            <p className="font-semibold">Learning objectives</p>
            <ul className="mt-1 list-disc pl-5"><li>Explain what an IP address is</li><li>Describe the role of a port</li></ul>
          </div>
          <p className="mt-4 leading-relaxed">Every device on a network needs an address so that data knows where to go. An IP address works like a street address, and a port is like a specific door in that building.</p>
          <pre className="mt-4 overflow-x-auto rounded-lg bg-bg p-4 font-mono text-[13px]">$ ping 8.8.8.8{'\n'}64 bytes from 8.8.8.8: icmp_seq=1 ttl=117 time=14.2 ms</pre>
          <div className="mt-4 rounded-lg border border-line p-4 text-sm"><p className="font-semibold">Practical exercise</p><p className="mt-1 text-muted">Find your device's IP address and explain which part identifies the network.</p></div>
          <div className="mt-6 flex justify-between">
            <button className="btn-secondary" disabled={i === 0} onClick={() => setI(i - 1)}>Previous</button>
            {i < lessons.length - 1 ? <button className="btn-primary" onClick={() => { game.award(15, 'Lesson part done', `lesson-part:${l.id}`); setI(i + 1); }}>Next lesson · +15 XP</button>
              : <Link to="/app/quiz" className="btn-primary" onClick={() => { game.award(15, 'Lesson part done', `lesson-part:${l.id}`); game.award(nextActivity.xp, 'Lesson complete', 'lesson:m3'); }}>Finish and take the quiz</Link>}
          </div>
        </article>
      </div>
    </>
  );
}

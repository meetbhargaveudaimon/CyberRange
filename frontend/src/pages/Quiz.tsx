import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, XCircle } from 'lucide-react';
import { PageHeader, ProgressBar } from '../components/ui';
import { quiz } from '../data/mock';
import { useDemoProgress } from '../context/demo';
import { DemoNotice } from '../components/DemoNotice';

export default function Quiz() {
  const demo = useDemoProgress();
  const [i, setI] = useState(0);
  const [ans, setAns] = useState<(number | undefined)[]>([]);
  const [done, setDone] = useState(false);
  const n = quiz.questions.length;

  if (done) {
    const correct = quiz.questions.filter((q, k) => ans[k] === q.answer).length;
    const pct = Math.round((correct / n) * 100);
    const pass = pct >= quiz.passMark;
    const next = pct < 50 ? 'Revisit the prerequisites' : pct < 70 ? 'Try the guided exercises' : pct < 85 ? 'Continue to the next module' : 'Try an extra challenge in the CTF Arena';
    return (
      <>
        <PageHeader title="Results" subtitle={quiz.title} />
        <DemoNotice />
        <div className="card">
          <p className="font-display text-5xl font-extrabold">{pct}%</p>
          <p className={`mt-1 font-medium ${pass ? 'text-success' : 'text-warning'}`}>{pass ? 'Passed' : `Not yet passed — ${quiz.passMark}% required`}</p>
          <p className="mt-2 text-sm text-muted">Recommended next: {next}</p>
        </div>
        <ul className="mt-4 space-y-3">{quiz.questions.map((q, k) => {
          const ok = ans[k] === q.answer;
          return (<li key={k} className="card">
            <p className="flex items-start gap-2 font-medium">{ok ? <CheckCircle2 className="text-success" size={18} aria-label="Correct" /> : <XCircle className="text-danger" size={18} aria-label="Incorrect" />} {q.q}</p>
            <p className="mt-1 text-sm">Your answer: {ans[k] !== undefined ? q.options[ans[k]!] : '—'} · Correct: {q.options[q.answer]}</p>
            <p className="mt-1 text-sm text-muted">{q.why}</p></li>);
        })}</ul>
        <div className="mt-4 flex gap-2"><button className="btn-secondary" onClick={() => { setDone(false); setI(0); setAns([]); }}>Retake</button><Link to="/app/roadmap" className="btn-primary">Back to roadmap</Link></div>
      </>
    );
  }

  const q = quiz.questions[i];
  return (
    <>
      <PageHeader title={quiz.title} subtitle={`${n} questions · pass mark ${quiz.passMark}%`} />
      <DemoNotice />
      <div className="card max-w-2xl">
        <ProgressBar value={Math.round(((i + 1) / n) * 100)} label={`Question ${i + 1} of ${n}`} />
        <h2 className="mt-5 text-lg font-semibold">{q.q}</h2>
        <div className="mt-3 space-y-2" role="radiogroup">{q.options.map((o, j) => (
          <button key={o} role="radio" aria-checked={ans[i] === j} onClick={() => setAns((a) => { const c = [...a]; c[i] = j; return c; })}
            className={`block w-full rounded-lg border p-3 text-left ${ans[i] === j ? 'border-accent bg-accent/10' : 'border-line hover:bg-surface2'}`}>{o}</button>))}</div>
        <div className="mt-6 flex justify-between">
          <button className="btn-secondary" disabled={i === 0} onClick={() => setI(i - 1)}>Previous</button>
          {i < n - 1 ? <button className="btn-primary" onClick={() => setI(i + 1)}>Next</button>
            : <button className="btn-primary" onClick={() => {
              const ok = quiz.questions.filter((qq, k) => ans[k] === qq.answer).length;
              const score = Math.round((ok / n) * 100);
              if (score >= quiz.passMark) demo.markDone('quiz:net-intro');
              if (score === 100) demo.markDone('quiz-perfect:net-intro');
              setDone(true);
            }}>Submit</button>}
        </div>
      </div>
    </>
  );
}

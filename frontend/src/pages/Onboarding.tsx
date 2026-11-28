import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ProgressBar } from '../components/ui';

const levels = ['Complete Beginner', 'Basic Computer Knowledge', 'Some Programming or IT Knowledge', 'Familiar with Cybersecurity'];
const areas = ['Linux', 'Networking', 'Programming', 'Operating systems', 'Cybersecurity tools'];
const goals = ['Ethical Hacking', 'Defensive Security', 'Digital Forensics', 'Cryptography', 'General Cybersecurity Knowledge', 'Not Sure Yet'];
const diag = [
  { q: 'What does an IP address identify?', o: ['A website', 'A device on a network', 'A password'], a: 1 },
  { q: 'Which command lists files in a Linux directory?', o: ['ls', 'cd', 'rm'], a: 0 },
];

export default function Onboarding() {
  const nav = useNavigate();
  const [step, setStep] = useState(1);
  const [level, setLevel] = useState('');
  const [fam, setFam] = useState<Record<string, boolean>>({});
  const [notFam, setNotFam] = useState(false);
  const [sel, setSel] = useState<string[]>([]);
  const [ans, setAns] = useState<number[]>([]);
  const [skipDiag, setSkipDiag] = useState(false);

  const toggleGoal = (g: string) => setSel((s) => (s.includes(g) ? s.filter((x) => x !== g) : [...s, g]));
  const score = ans.filter((a, i) => a === diag[i].a).length;
  const strong = !skipDiag && ans.length === diag.length && score === diag.length && level !== 'Complete Beginner';

  const canNext =
    (step === 1 && !!level) || (step === 2 && (notFam || Object.values(fam).some(Boolean))) ||
    (step === 3 && sel.length > 0) || step === 4 || step === 5;

  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <div className="card w-full max-w-2xl">
        <ProgressBar value={Math.round((step / 5) * 100)} label={`Step ${step} of 5`} />
        <div className="mt-6 min-h-[260px]">
          {step === 1 && (<>
            <h1 className="text-2xl font-bold">What is your experience level?</h1>
            <div className="mt-4 grid gap-2">{levels.map((l) => (
              <button key={l} onClick={() => setLevel(l)} aria-pressed={level === l}
                className={`rounded-lg border p-3 text-left ${level === l ? 'border-accent bg-accent/10' : 'border-line hover:bg-surface2'}`}>{l}</button>))}</div>
          </>)}
          {step === 2 && (<>
            <h1 className="text-2xl font-bold">What are you familiar with?</h1>
            <div className="mt-4 grid gap-2">
              {areas.map((a) => (
                <label key={a} className="flex items-center gap-2 rounded-lg border border-line p-3">
                  <input type="checkbox" disabled={notFam} checked={!!fam[a]} onChange={(e) => setFam((f) => ({ ...f, [a]: e.target.checked }))} /> {a}
                </label>))}
              <label className="flex items-center gap-2 rounded-lg border border-line p-3">
                <input type="checkbox" checked={notFam} onChange={(e) => { setNotFam(e.target.checked); if (e.target.checked) setFam({}); }} /> Not familiar with any of these
              </label>
            </div>
          </>)}
          {step === 3 && (<>
            <h1 className="text-2xl font-bold">What do you want to learn?</h1>
            <p className="text-sm text-muted">Choose one or more.</p>
            <div className="mt-4 grid gap-2 sm:grid-cols-2">{goals.map((g) => (
              <button key={g} onClick={() => toggleGoal(g)} aria-pressed={sel.includes(g)}
                className={`rounded-lg border p-3 text-left ${sel.includes(g) ? 'border-accent bg-accent/10' : 'border-line hover:bg-surface2'}`}>{g}</button>))}</div>
          </>)}
          {step === 4 && (<>
            <h1 className="text-2xl font-bold">Quick diagnostic <span className="text-sm font-normal text-muted">(optional)</span></h1>
            {skipDiag ? <p className="mt-4 text-muted">Skipped — you can take it later from your roadmap.</p> : (
              <div className="mt-4 space-y-4">{diag.map((d, i) => (
                <div key={i}><p className="font-medium">{i + 1}. {d.q}</p>
                  <div className="mt-2 flex flex-wrap gap-2">{d.o.map((o, j) => (
                    <button key={o} aria-pressed={ans[i] === j} onClick={() => setAns((a) => { const n = [...a]; n[i] = j; return n; })}
                      className={`rounded-lg border px-3 py-1.5 text-sm ${ans[i] === j ? 'border-accent bg-accent/10' : 'border-line'}`}>{o}</button>))}</div></div>))}</div>)}
            <button className="btn-secondary mt-4" onClick={() => setSkipDiag((s) => !s)}>{skipDiag ? 'Take the diagnostic' : 'Skip diagnostic'}</button>
          </>)}
          {step === 5 && (<>
            <h1 className="text-2xl font-bold">Your recommended starting point</h1>
            <div className="card mt-4 bg-surface2">
              <p className="text-xs uppercase text-muted">Recommended level</p>
              <p className="text-lg font-semibold">{strong ? 'Intermediate' : 'Beginner'}</p>
              <p className="mt-3 text-xs uppercase text-muted">Suggested starting module</p>
              <p className="font-semibold">{strong ? 'Network Protocols in Depth' : 'Introduction to Networking'}</p>
              <p className="mt-3 text-sm text-muted">
                {strong ? 'Your answers show a solid grounding, so we skip the very basics.' : 'This gives you the foundations that later security exercises rely on.'}
              </p>
            </div>
            <button className="btn-secondary mt-4" onClick={() => nav('/app')}>Begin from the fundamentals instead</button>
          </>)}
        </div>
        <div className="mt-6 flex justify-between">
          <button className="btn-secondary" disabled={step === 1} onClick={() => setStep((s) => s - 1)}>Back</button>
          {step < 5 ? <button className="btn-primary" disabled={!canNext} onClick={() => setStep((s) => s + 1)}>Next</button>
            : <button className="btn-primary" onClick={() => nav('/app')}>Start My Journey</button>}
        </div>
      </div>
    </div>
  );
}

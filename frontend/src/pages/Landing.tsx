import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, Map, FlaskConical, Flag, Gauge, TrendingUp, Target, Clock, CheckCircle2, Lock, CircleDot, ArrowRight } from 'lucide-react';
import ThemeSelector from '../components/ThemeSelector';
import { DifficultyBadge, type Difficulty } from '../components/ui';
import { RANKS } from '../lib/game';

/* Each feature card links to the matching section of the app (all of these routes exist). */
const features = [
  { Icon: Map, t: 'Guided cybersecurity learning', d: 'A clear roadmap shows where you are and what to do next.', to: '/app/roadmap' },
  { Icon: FlaskConical, t: 'Hands-on virtual laboratories', d: 'Practise in safe, isolated, disposable environments.', to: '/app/labs' },
  { Icon: Flag, t: 'Capture The Flag challenges', d: 'Solve challenges and get instant, automatic feedback.', to: '/app/ctf' },
  { Icon: Gauge, t: 'XP, ranks and streaks', d: 'Completing lessons, activities and assessments earns XP. Level up from Rookie to Legend.', to: '/app/profile' },
  { Icon: TrendingUp, t: 'Skill progression', d: 'Track demonstrated skills, not just completed lessons.', to: '/app/skills' },
  { Icon: Target, t: 'Practical security missions', d: 'Apply several skills together in realistic scenarios.', to: '/app/missions' },
];

const pathCards: { t: string; d: string; level: Difficulty | null; duration: string; outcomes: string[]; soon?: boolean }[] = [
  { t: 'Ethical Hacking & Penetration Testing', d: 'Learn how attackers think — in controlled labs.', level: 'Intermediate', duration: '~8 weeks', outcomes: ['Scan and map a test network', 'Recognise common web flaws', 'Write a basic findings report'] },
  { t: 'Defensive Security & SOC', d: 'Detect, investigate and respond to incidents.', level: 'Beginner', duration: '~6 weeks', outcomes: ['Read and analyse logs', 'Spot suspicious activity', 'Follow an incident response process'] },
  { t: 'Digital Forensics & Investigation', d: 'Collect and analyse digital evidence.', level: null, duration: 'Not yet scheduled', outcomes: ['Evidence handling basics', 'Timeline reconstruction'], soon: true },
  { t: 'Cryptography & Secure Systems', d: 'Understand how data is protected.', level: null, duration: 'Not yet scheduled', outcomes: ['Encryption fundamentals', 'Secure key handling'], soon: true },
];

const steps = [
  { t: 'Tell us your experience', d: 'A short questionnaire and optional quiz find the right starting point — you can always start from the basics.' },
  { t: 'Follow your roadmap', d: 'Lessons are ordered so you never meet a topic before its prerequisites.' },
  { t: 'Practise in labs and challenges', d: 'Apply what you learn in isolated labs and CTF challenges with instant feedback.' },
  { t: 'Prove your skills', d: 'Quizzes and labs show which skills you have actually demonstrated and what to improve next.' },
];

/** Illustration of the roadmap idea (sample data only — clearly labelled so it is never mistaken for real learner progress). */
function RoadmapVisual() {
  const stages = [
    { label: 'Computer Fundamentals', state: 'done' },
    { label: 'Networking & Linux', state: 'current' },
    { label: 'Security Fundamentals', state: 'locked' },
    { label: 'Specialization', state: 'locked' },
  ] as const;
  return (
    <figure className="card mx-auto w-full max-w-sm text-left">
      <div className="mb-3 flex items-center justify-between gap-2">
        <p className="font-mono text-xs text-muted"><span className="text-accent">$</span> cyberrange --roadmap</p>
        <span className="rounded-full border border-line px-2 py-0.5 text-xs font-medium">Illustrative preview</span>
      </div>
      <ol className="relative space-y-3 border-l-2 border-line pl-5">
        {stages.map((s) => (
          <li key={s.label} className="relative flex items-center justify-between gap-2 rounded-lg bg-surface2 px-3 py-2 text-sm">
            <span className="absolute -left-[27px] flex h-4 w-4 items-center justify-center rounded-full bg-bg">
              {s.state === 'done' && <CheckCircle2 size={16} className="text-success" aria-hidden />}
              {s.state === 'current' && <CircleDot size={16} className="text-accent" aria-hidden />}
              {s.state === 'locked' && <Lock size={14} className="text-muted" aria-hidden />}
            </span>
            <span className={s.state === 'locked' ? 'text-muted' : 'font-medium'}>{s.label}</span>
            <span className="text-xs text-muted">{s.state === 'done' ? 'Completed' : s.state === 'current' ? 'In progress' : 'Locked'}</span>
          </li>
        ))}
      </ol>
      <figcaption className="mt-3 text-xs text-muted">Sample stages for illustration only — this is not real learner progress.</figcaption>
    </figure>
  );
}


/** A playable taste of the product. Local state only: it never touches the learner's saved progress. */
function TryIt() {
  const [flag, setFlag] = useState('');
  const [state, setState] = useState<'idle' | 'wrong' | 'won'>('idle');
  return (
    <section className="card relative w-full max-w-md justify-self-center p-6 shadow-[0_6px_0_rgb(var(--c-line))]" aria-labelledby="try-h">
      <div className="flex items-start gap-4">
        <span className={`flex h-[84px] w-[84px] shrink-0 items-center justify-center rounded-full border-[6px] ${state === 'won' ? 'border-success text-success' : 'border-accent text-accent'}`} aria-hidden="true">
          <Flag size={32} />
        </span>
        <div>
          <h2 id="try-h" className="text-xl font-extrabold">Try a challenge</h2>
          <p className="text-sm text-muted">Live demo. Nothing here is saved.</p>
        </div>
      </div>
      <p className="mt-4 font-semibold">Which port does HTTPS use by default?</p>
      <p className="mt-1 text-sm text-muted">Answer in the format <code className="font-mono">CR{'{port}'}</code></p>
      {state === 'won' ? (
        <div className="anim-pop mt-4 rounded-xl border border-success/40 bg-success/10 p-4">
          <p className="font-bold text-success">Flag captured.</p>
          <p className="mt-1 text-sm">This was a live demo and nothing was saved. Create an account to start learning.</p>
          <Link to="/register" className="btn-primary mt-3 w-full">Create an account</Link>
        </div>
      ) : (
        <form className="mt-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); setState(flag.trim().toLowerCase() === 'cr{443}' ? 'won' : 'wrong'); }}>
          <input className="input font-mono" value={flag} onChange={(e) => { setFlag(e.target.value); setState('idle'); }} placeholder="CR{...}" aria-label="Your flag" autoComplete="off" spellCheck={false} />
          <button className="btn-primary">Submit</button>
        </form>
      )}
      {state === 'wrong' && <p role="alert" className="mt-3 text-sm text-danger">Not quite. Hint: it is a three-digit number.</p>}
    </section>
  );
}

const navLink = 'hidden rounded py-1 text-sm text-muted hover:text-ink md:inline';

export default function Landing() {
  return (
    <div className="min-h-full overflow-y-auto bg-bg">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white dark:focus:text-bg"
      >
        Skip to main content
      </a>

      <header className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-5">
        <span className="flex items-center gap-2 font-display text-xl font-extrabold"><ShieldCheck className="text-accent" aria-hidden /> CyberRange</span>
        <nav className="flex items-center gap-2 sm:gap-3" aria-label="Site">
          <a href="#paths" className={navLink}>Learning paths</a>
          <a href="#features" className={navLink}>Features</a>
          <a href="#how" className={navLink}>How it works</a>
          <ThemeSelector />
          <Link to="/login" className="btn-secondary">Sign in</Link>
          <Link to="/register" className="btn-primary">Get Started</Link>
        </nav>
      </header>

      <main id="main" tabIndex={-1} className="focus:outline-none">
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 sm:px-5 lg:grid-cols-[1.1fr_1fr] lg:py-20">
          <div className="text-center lg:text-left">
            <h1 className="text-4xl font-extrabold leading-[1.05] sm:text-5xl md:text-6xl">
              Learn cybersecurity by doing it.
            </h1>
            <p className="mt-5 max-w-xl text-base text-muted sm:text-lg lg:max-w-lg">
              Break into practice labs, capture flags, keep your streak alive and climb from Rookie to Legend. Every step is hands-on, in a safe sandbox.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3 lg:justify-start">
              <Link to="/register" className="btn-primary px-6 py-3 text-base">Get Started</Link>
              <a href="#paths" className="btn-secondary px-6 py-3 text-base">Explore Learning Paths</a>
            </div>
            <p className="mt-5 text-sm text-muted">A safe learning environment, not an unrestricted hacking platform.</p>
          </div>
          <TryIt />
        </section>

        <section aria-labelledby="rank-h" className="mx-auto max-w-6xl px-4 py-12 sm:px-5">
          <div className="grid items-center gap-8 lg:grid-cols-2">
            <div>
              <h2 id="rank-h" className="text-3xl font-extrabold">See exactly where you stand</h2>
              <p className="mt-3 max-w-md text-muted">Completing lessons, activities and assessments earns XP. Levels turn into ranks, a daily goal keeps you moving, and your roadmap always highlights the next step.</p>
              <ol className="mt-6 flex flex-wrap gap-2" aria-label="Ranks, from first to last">
                {RANKS.map((r) => (
                  <li key={r.name} className="rounded-full border border-line bg-surface px-3 py-1 text-sm font-semibold">{r.name}<span className="ml-1.5 font-normal text-muted">Level {r.from}+</span></li>
                ))}
              </ol>
            </div>
            <RoadmapVisual />
          </div>
        </section>

        <section id="paths" aria-labelledby="paths-h" className="mx-auto max-w-6xl scroll-mt-4 px-4 py-12 sm:px-5">
          <h2 id="paths-h" className="mb-6 text-3xl font-extrabold">Learning paths</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {pathCards.map((p) => (
              <div key={p.t} className={`card flex flex-col ${p.soon ? 'border-dashed' : ''}`}>
                <span
                  className={`mb-3 inline-flex w-fit items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${
                    p.soon ? 'border-line text-muted' : 'border-success/40 bg-success/10 text-success'
                  }`}
                >
                  {p.soon ? <Clock size={12} aria-hidden /> : <CheckCircle2 size={12} aria-hidden />}
                  {p.soon ? 'Coming soon' : 'Available now'}
                </span>
                <h3 className="font-semibold">{p.t}</h3>
                <p className="mt-2 text-sm text-muted">{p.d}</p>
                <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
                  {p.level && <DifficultyBadge level={p.level} />}
                  <span className="flex items-center gap-1 text-muted"><Clock size={14} aria-hidden /> {p.duration}</span>
                </div>
                <p className="mt-4 text-sm font-semibold">{p.soon ? 'Planned outcomes' : 'You will learn to'}</p>
                <ul className="mt-1 flex-1 list-disc space-y-1 pl-5 text-sm">{p.outcomes.map((o) => <li key={o}>{o}</li>)}</ul>
                {p.soon
                  ? <p className="mt-4 text-sm text-muted">Planned for a later release</p>
                  : <Link to="/register" className="mt-4 inline-flex items-center gap-1 py-1 text-sm font-medium text-accent">Start this path <ArrowRight size={14} aria-hidden /></Link>}
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted">Durations are estimates for a learner studying a few hours per week.</p>
        </section>

        <section id="features" aria-labelledby="features-h" className="mx-auto max-w-6xl scroll-mt-4 px-4 py-12 sm:px-5">
          <h2 id="features-h" className="mb-6 text-3xl font-extrabold">Platform features</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {features.map(({ Icon, t, d, to }) => (
              <Link key={t} to={to} className="card card-hover block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                <Icon className="text-accent" aria-hidden />
                <h3 className="mt-3 font-semibold">{t}</h3>
                <p className="mt-1 text-sm text-muted">{d}</p>
                <span className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-accent">Take a look <ArrowRight size={14} aria-hidden /></span>
              </Link>
            ))}
          </div>
        </section>

        <section id="how" aria-labelledby="how-h" className="mx-auto max-w-6xl scroll-mt-4 px-4 py-12 sm:px-5">
          <h2 id="how-h" className="mb-6 text-3xl font-extrabold">How CyberRange works</h2>
          <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((s, i) => (
              <li key={s.t} className="card">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-accent font-display font-bold text-white dark:text-bg">{i + 1}</span>
                <p className="mt-2 font-semibold">{s.t}</p>
                <p className="mt-1 text-sm text-muted">{s.d}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="mx-auto max-w-4xl px-4 py-16 text-center sm:px-5">
          <h2 className="text-2xl font-bold sm:text-3xl">Ready to start your journey?</h2>
          <Link to="/register" className="btn-primary mt-6 px-6 py-3">Create your free account</Link>
        </section>
      </main>

      <footer className="border-t border-line py-6 text-center text-sm text-muted">© 2026 CyberRange — B.Tech CSE Final-Semester Project</footer>
    </div>
  );
}

import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, ShieldCheck, Loader2 } from 'lucide-react';

function PasswordField({ id, label, value, onChange, error }: { id: string; label: string; value: string; onChange: (v: string) => void; error?: string }) {
  const [show, setShow] = useState(false);
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">{label}</label>
      <div className="relative">
        <input id={id} type={show ? 'text' : 'password'} className="input pr-10" value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={!!error} />
        <button type="button" onClick={() => setShow((s) => !s)} className="absolute right-3 top-2.5 text-muted" aria-label={show ? 'Hide password' : 'Show password'}>
          {show ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
      {error && <p className="mt-1 text-xs text-danger">{error}</p>}
    </div>
  );
}

function Shell({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <div className="card w-full max-w-md">
        <Link to="/" className="mb-4 flex items-center gap-2 font-bold"><ShieldCheck className="text-accent" aria-hidden /> CyberRange</Link>
        <h1 className="mb-5 text-2xl font-bold">{title}</h1>
        {children}
      </div>
    </div>
  );
}

const emailOk = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e);

export function Login() {
  const nav = useNavigate();
  const [email, setEmail] = useState('');
  const [pw, setPw] = useState('');
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const er: Record<string, string> = {};
    if (!emailOk(email)) er.email = 'Enter a valid email address.';
    if (!pw) er.pw = 'Enter your password.';
    setErrs(er);
    if (Object.keys(er).length) return;
    setLoading(true);
    setTimeout(() => nav('/app'), 700); // TODO: replace with POST /auth/login
  };

  return (
    <Shell title="Sign in">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="email" className="mb-1 block text-sm font-medium">Email</label>
          <input id="email" type="email" className="input" value={email} onChange={(e) => setEmail(e.target.value)} aria-invalid={!!errs.email} />
          {errs.email && <p className="mt-1 text-xs text-danger">{errs.email}</p>}
        </div>
        <PasswordField id="pw" label="Password" value={pw} onChange={setPw} error={errs.pw} />
        <button className="btn-primary w-full" disabled={loading}>{loading && <Loader2 size={16} className="animate-spin" />} Sign in</button>
      </form>
      <p className="mt-4 text-center text-sm text-muted">New here? <Link to="/register" className="font-semibold text-accent underline">Create an account</Link></p>
    </Shell>
  );
}

export function Register() {
  const nav = useNavigate();
  const [f, setF] = useState({ name: '', email: '', pw: '', pw2: '', terms: false });
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const set = (k: string) => (v: string | boolean) => setF((s) => ({ ...s, [k]: v }));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const er: Record<string, string> = {};
    if (f.name.trim().length < 2) er.name = 'Enter your full name.';
    if (!emailOk(f.email)) er.email = 'Enter a valid email address.';
    if (f.pw.length < 8) er.pw = 'Use at least 8 characters.';
    if (f.pw2 !== f.pw) er.pw2 = 'Passwords do not match.';
    if (!f.terms) er.terms = 'Please accept the terms to continue.';
    setErrs(er);
    if (Object.keys(er).length) return;
    setLoading(true);
    setTimeout(() => nav('/onboarding'), 700); // TODO: POST /auth/register
  };

  return (
    <Shell title="Create your account">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="name" className="mb-1 block text-sm font-medium">Full name</label>
          <input id="name" className="input" value={f.name} onChange={(e) => set('name')(e.target.value)} aria-invalid={!!errs.name} />
          {errs.name && <p className="mt-1 text-xs text-danger">{errs.name}</p>}
        </div>
        <div>
          <label htmlFor="remail" className="mb-1 block text-sm font-medium">Email address</label>
          <input id="remail" type="email" className="input" value={f.email} onChange={(e) => set('email')(e.target.value)} aria-invalid={!!errs.email} />
          {errs.email && <p className="mt-1 text-xs text-danger">{errs.email}</p>}
        </div>
        <PasswordField id="rpw" label="Password" value={f.pw} onChange={set('pw') as (v: string) => void} error={errs.pw} />
        <PasswordField id="rpw2" label="Confirm password" value={f.pw2} onChange={set('pw2') as (v: string) => void} error={errs.pw2} />
        <div>
          <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-1" checked={f.terms} onChange={(e) => set('terms')(e.target.checked)} /> I accept the terms and conditions, and will only use CyberRange labs for learning.</label>
          {errs.terms && <p className="mt-1 text-xs text-danger">{errs.terms}</p>}
        </div>
        <button className="btn-primary w-full" disabled={loading}>{loading && <Loader2 size={16} className="animate-spin" />} Create Account</button>
      </form>
      <p className="mt-4 text-center text-sm text-muted">Already registered? <Link to="/login" className="font-semibold text-accent underline">Sign in instead</Link></p>
    </Shell>
  );
}

import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from './api.js';
import { Wordmark, useSession } from './session.jsx';

export default function Auth({ mode }) {
  useEffect(() => {
    document.title = mode === 'signup' ? 'Create account · Schbang × Creator Ads' : 'Sign in · Schbang × Creator Ads';
  }, [mode]);
  const up = mode === 'signup';
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const { refresh } = useSession();
  const [f, setF] = useState({ name: '', email: '', password: '' });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setErr(''); setBusy(true);
    try {
      await api(up ? '/auth/signup' : '/auth/login', { method: 'POST', body: up ? f : { email: f.email, password: f.password } });
      await refresh();
      const next = sp.get('next');
      nav(next && next.startsWith('/') && !next.startsWith('//') ? next : '/app', { replace: true });
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  }

  return (
    <div className="auth">
      <Wordmark />
      <form className="auth-card" onSubmit={submit} noValidate>
        <h1>{up ? 'Create your account' : 'Sign in'}</h1>
        {up && <label className="fld"><span>Name</span><input value={f.name} onChange={set('name')} autoComplete="name" required /></label>}
        <label className="fld"><span>Work email</span><input type="email" value={f.email} onChange={set('email')} autoComplete="email" required /></label>
        <label className="fld"><span>Password</span>
          <input type="password" value={f.password} onChange={set('password')} autoComplete={up ? 'new-password' : 'current-password'} minLength={up ? 10 : undefined} required aria-describedby={up ? 'pw-h' : undefined} />
          {up && <small id="pw-h">At least 10 characters.</small>}
        </label>
        {err && <p className="err" role="alert">{err}</p>}
        <button className="btn btn-ink btn-lg wide" disabled={busy}>{busy ? 'One moment' : up ? 'Create account' : 'Sign in'}</button>
        <p className="auth-alt">{up ? <>Already have an account? <Link to="/login">Sign in</Link></> : <>New here? <Link to="/signup">Create an account</Link></>}</p>
      </form>
    </div>
  );
}

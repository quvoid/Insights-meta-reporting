import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api.js';
import { Wordmark, useSession } from '../App.jsx';

export function AppBar({ children }) {
  const { user, setUser } = useSession();
  const nav = useNavigate();
  // No saved choice = follow the system setting; only a click saves a theme.
  const [dark, setDark] = useState(() => {
    const t = document.documentElement.dataset.theme;
    return t ? t === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches;
  });
  function toggle() {
    const next = !dark;
    setDark(next);
    document.documentElement.dataset.theme = next ? 'dark' : 'light';
    try { localStorage.setItem('rb-theme', next ? 'dark' : 'light'); } catch { /* storage blocked (private mode): the theme still applies for this visit */ }
  }
  async function out() { await api('/auth/logout', { method: 'POST' }); setUser(null); nav('/'); }
  return (
    <header className="appbar">
      <Wordmark />
      <div className="appbar-mid">{children}</div>
      <Link to="/app" className="lnk">Workspaces</Link>
      <button className="iconbtn" onClick={toggle} aria-label={dark ? 'Use light theme' : 'Use dark theme'} aria-pressed={dark}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M12 3a9 9 0 1 0 9 9 7 7 0 0 1-9-9Z" /></svg>
      </button>
      {user && <button className="lnk" onClick={out}>Sign out</button>}
    </header>
  );
}

export function Logo({ src, name, size = 36 }) {
  const [bad, setBad] = useState(false);
  const initials = (name || '?').split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase();
  return src && !bad
    ? <img className="logo" src={src} alt="" width={size} height={size} onError={() => setBad(true)} />
    : <span className="logo logo-x" style={{ width: size, height: size }} aria-hidden="true">{initials}</span>;
}

export function useWorkspace(slug) {
  const [ws, setWs] = useState(null);
  const [err, setErr] = useState('');
  useEffect(() => { api(`/workspaces/${slug}`).then(setWs).catch((e) => setErr(e.message)); }, [slug]);
  return [ws, setWs, err];
}

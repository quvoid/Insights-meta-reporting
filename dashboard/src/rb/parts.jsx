import { useEffect, useState } from 'react';
import { api } from './api.js';

// The dashboard's sidebar and top bar replace RivalBrief's own app bar.
export function AppBar() { return null; }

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

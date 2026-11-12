import { useEffect, useState } from 'react';
import { initials } from '../lib/data';

const P = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' };
const paths = {
  grid: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></>,
  map: <><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2z" /><path d="M9 4v14M15 6v14" /></>,
  users: <><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20c.8-3.5 3.5-5.5 6.5-5.5s5.7 2 6.5 5.5" /><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.8c1.8.8 3 2.6 3.5 5.2" /></>,
  search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.6-3.6" /></>,
  chev: <path d="m9 6 6 6-6 6" />,
  left: <path d="m15 18-6-6 6-6" />,
  right: <path d="m9 18 6-6-6-6" />,
  x: <path d="M18 6 6 18M6 6l12 12" />,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
  moon: <path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z" />,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  ext: <><path d="M14 4h6v6M20 4l-9 9" /><path d="M19 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5" /></>,
  dl: <><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></>,
  copy: <><rect x="9" y="9" width="12" height="12" rx="2" /><path d="M5 15V5a2 2 0 0 1 2-2h10" /></>,
  link: <><path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1" /><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1" /></>,
  play: <path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none" />,
  eye: <><path d="M2.5 12S6 5 12 5s9.5 7 9.5 7-3.5 7-9.5 7-9.5-7-9.5-7z" /><circle cx="12" cy="12" r="3" /></>,
  heart: <path d="M12 20s-7-4.4-9.3-8.6C1 8 3 4.5 6.6 4.5c2 0 3.4 1.1 4.4 2.5 1-1.4 2.4-2.5 4.4-2.5C19 4.5 21 8 19.3 11.4 17 15.6 12 20 12 20z" />,
  comment: <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z" />,
  pulse: <path d="M22 12h-4l-3 9L9 3l-3 9H2" />,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  cal: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 10h18" /></>,
  coin: <><circle cx="12" cy="12" r="9" /><path d="M15 9.5c-.5-1-1.6-1.5-3-1.5-1.7 0-3 .9-3 2s1.3 1.7 3 2 3 .9 3 2-1.3 2-3 2c-1.4 0-2.5-.5-3-1.5M12 6v2M12 16v2" /></>,
  reuse: <><path d="m17 2 4 4-4 4" /><path d="M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4" /><path d="M21 13v2a3 3 0 0 1-3 3H3" /></>,
  user: <><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 5-6 8-6s6.5 2 8 6" /></>,
  globe: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 3 2.5 15 0 18M12 3c-2.5 3-2.5 15 0 18" /></>,
  lang: <><path d="M4 5h8M8 3v2M5 9c1 3 4 6 7 7M11 5c-1 4-4 8-7 10" /><path d="m14 21 4-9 4 9M15.5 18h5" /></>,
  film: <><rect x="3" y="6" width="13" height="12" rx="2" /><path d="m16 10 5-3v10l-5-3" /></>,
  photo: <><rect x="3" y="4" width="18" height="16" rx="3" /><circle cx="9" cy="10" r="2" /><path d="m21 16-5-5-9 9" /></>,
  id: <path d="M4 7h16M4 12h16M4 17h10" />,
  store: <><path d="M3 9 5 4h14l2 5" /><path d="M4 9v11h16V9" /><path d="M3 9a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  zoomin: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.6-3.6M8 11h6M11 8v6" /></>,
  zoomout: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.6-3.6M8 11h6" /></>,
  text: <path d="M5 6h14M5 12h14M5 18h9" />,
  spark: <path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6" />,
};
export function Icon({ n, size, style }) {
  return <svg viewBox="0 0 24 24" {...P} width={size} height={size} style={style} aria-hidden="true">{paths[n]}</svg>;
}

export function Avatar({ src, name, size = '' }) {
  const [bad, setBad] = useState(!src);
  useEffect(() => setBad(!src), [src]);
  if (bad) return <div className={`av ${size}`}>{initials(name)}</div>;
  return <img className={`av ${size}`} src={src} alt="" loading="lazy" onError={() => setBad(true)} />;
}

export const Logo = ({ k, title }) => <i className={`logo ${k}`} title={title} />;

export function Seg({ value, onChange, options }) {
  return (
    <div className="seg" role="tablist">
      {options.map(([k, l]) => (
        <button key={k} role="tab" aria-selected={value === k} className={value === k ? 'on' : ''} onClick={() => onChange(k)}>{l}</button>
      ))}
    </div>
  );
}

export function Bars({ pairs, total }) {
  const t = total ?? pairs.reduce((s, p) => s + p[1], 0);
  if (!t) return <p className="muted" style={{ fontSize: 13 }}>No data</p>;
  return (
    <div className="bars">
      {pairs.map(([k, n]) => (
        <div key={k}><em><span>{k}</span><span>{Math.round((100 * n) / t)}%</span></em><s><u style={{ width: `${Math.round((100 * n) / t)}%` }} /></s></div>
      ))}
    </div>
  );
}

export function Kpis({ items }) {
  return (
    <div className="kpis">
      {items.filter(Boolean).map(([v, l, sub, icon]) => (
        <div className="kpi" key={l}><small>{icon}{l}</small><b title={String(v)}>{v}</b>{sub ? <span>{sub}</span> : null}</div>
      ))}
    </div>
  );
}

export function Empty({ title, children, heading = false }) {
  const T = heading ? 'h1' : 'b'; // a whole-page empty state (not found) is the page's heading
  return <div className="empty"><T className="empty-t">{title}</T>{children}</div>;
}

export function Loading({ rows = 3 }) {
  return (
    <div>
      <div className="kpis">{[0, 1, 2, 3].map((i) => <div key={i} className="skel" style={{ height: 96 }} />)}</div>
      {Array.from({ length: rows }).map((_, i) => <div key={i} className="skel" style={{ height: 120, marginBottom: 12 }} />)}
    </div>
  );
}

let toastTimer;
export function toast(msg) {
  let el = document.querySelector('.toast');
  if (!el) { el = document.createElement('div'); el.className = 'toast'; document.body.appendChild(el); }
  el.textContent = msg; el.style.display = 'block';
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { el.style.display = 'none'; }, 1700);
}

export function useKey(key, fn, on = true) {
  useEffect(() => {
    if (!on) return;
    const h = (e) => { if (e.key === key) fn(e); };
    addEventListener('keydown', h);
    return () => removeEventListener('keydown', h);
  }, [key, fn, on]);
}

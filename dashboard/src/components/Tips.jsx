import { useEffect, useRef, useState } from 'react';

// One tooltip for every chart mark. Charts keep using plain `title` (or `data-tip`) attributes; this
// shows them on hover AND on tap, so touch screens get the numbers too. The native title is moved to
// data-tip on first touch so the browser's own slow tooltip doesn't double up.
export default function Tips() {
  const [tip, setTip] = useState(null);
  const pinned = useRef(false);
  useEffect(() => {
    const find = (t) => {
      const el = t?.closest?.('.page [title], .page [data-tip]');
      if (!el || el.closest('a, button, input, select, textarea, label')) return null; // controls keep native titles
      if (el.hasAttribute('title')) {
        el.dataset.tip = el.getAttribute('title');
        if (!el.hasAttribute('aria-label')) el.setAttribute('aria-label', el.dataset.tip);
        el.removeAttribute('title');
      }
      return el.dataset.tip ? el : null;
    };
    const show = (el) => { const r = el.getBoundingClientRect(); setTip({ text: el.dataset.tip, x: r.left + r.width / 2, y: r.top }); };
    const over = (e) => { if (pinned.current) return; const el = find(e.target); if (el) show(el); else setTip(null); };
    const tap = (e) => {
      const el = find(e.target);
      if (el) { pinned.current = true; show(el); } else if (pinned.current) { pinned.current = false; setTip(null); }
    };
    const hide = () => { pinned.current = false; setTip(null); };
    document.addEventListener('pointerover', over);
    document.addEventListener('click', tap);
    window.addEventListener('scroll', hide, true);
    const esc = (e) => { if (e.key === 'Escape') hide(); };
    document.addEventListener('keydown', esc);
    return () => {
      document.removeEventListener('pointerover', over); document.removeEventListener('click', tap);
      window.removeEventListener('scroll', hide, true); document.removeEventListener('keydown', esc);
    };
  }, []);
  if (!tip) return null;
  const x = Math.min(Math.max(tip.x, 140), window.innerWidth - 140);
  return <div className="tip" role="tooltip" style={{ left: x, top: tip.y }}>{tip.text}</div>;
}

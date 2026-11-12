import { useEffect, useMemo, useState } from 'react';
import { INTENTS } from '../../lib/insights';
import { Who, fmt } from '../regional/viz';
import { Icon, useKey } from '../../components/ui';

// The proof behind a number: the raw ads, videos or posts it was counted from, each with a link to
// the original (YouTube, Meta Ad Library, Instagram) so anyone can check it.
//
// `ev` describes the slice: { src: 'yt'|'meta'|'search'|'posts', title, slug?, hook?, lang?, len?, tier?,
// format?, offer?, landing?, intent?, city?, phrase?, sort? }.

const LEN = { '≤6s': [0, 6], '7–15s': [7, 15], '16–30s': [16, 30], '31s+': [31, Infinity] };
const CITY_ALIAS = { Bengaluru: 'Bengaluru|Bangalore', Visakhapatnam: 'Visakhapatnam|Vizag' };
const words = (t) => t.toLowerCase().replace(/[^a-z0-9%₹ ]/g, ' ').replace(/\s+/g, ' ');

export function pick(raw, ev) {
  let r = raw[ev.src] || [];
  if (ev.slug) r = r.filter((x) => x.slug === ev.slug);
  if (ev.hook) r = r.filter((x) => x.hook === ev.hook);
  if (ev.lang) r = r.filter((x) => x.lang === ev.lang);
  if (ev.len) { const [a, b] = LEN[ev.len]; r = r.filter((x) => x.secs != null && x.secs >= a && x.secs <= b); }
  if (ev.tier) r = r.filter((x) => x.tier === ev.tier);
  if (ev.format) r = r.filter((x) => (ev.format === 'Creator partnership' ? /creator/i.test(x.format) : x.format === ev.format));
  if (ev.offer) r = r.filter((x) => x.offer);
  if (ev.landing) r = r.filter((x) => (x.landingType || '').replace(/\s*\(.*\)/, '') === ev.landing);
  if (ev.intent) { const re = INTENTS.find(([k]) => k === ev.intent)?.[1]; if (re) r = r.filter((x) => re.test(x.text)); }
  if (ev.city) { const re = new RegExp(`\\b(${CITY_ALIAS[ev.city] || ev.city})\\b`, 'i'); r = r.filter((x) => re.test(x.text)); }
  if (ev.phrase) r = r.filter((x) => words(x.head).includes(ev.phrase));
  const key = ev.sort || (ev.src === 'yt' || ev.src === 'posts' ? 'views' : 'days');
  return [...r].sort((a, b) => (b[key] ?? -1) - (a[key] ?? -1));
}

const COLS = {
  yt: [['Brand'], ['Opening line', (x) => x.full], ['Opening type', (x) => x.hook], ['Language', (x) => (/^[-—]/.test(x.lang) ? '' : x.lang)], ['Length', (x) => (x.secs ? `${x.secs}s` : '')], ['Views', (x) => x.views, 'n']],
  meta: [['Brand'], ['First line', (x) => x.full], ['Opening type', (x) => x.hook], ['Format', (x) => x.format], ['Days running', (x) => x.days, 'n'], ['Live', (x) => (x.live ? 'Yes' : 'No')], ['Offer', (x) => (x.offer ? `${x.offer}%` : ''), 'n']],
  search: [['Brand'], ['Headline', (x) => x.head], ['Description', (x) => x.desc], ['Paid by', (x) => x.paidBy], ['Days', (x) => x.days, 'n'], ['Seen', (x) => [x.first, x.last].filter(Boolean).join(' → ')]],
  posts: [['Brand'], ['Creator', (x) => x.creator], ['Size', (x) => x.tier], ['Followers', (x) => x.followers, 'n'], ['Views', (x) => x.views, 'n'], ['ER', (x) => (x.er != null ? `${x.er}%` : ''), 'n'], ['Boost verdict', (x) => x.verdict], ['Caption', (x) => x.full]],
};
const SOURCE = { yt: 'YouTube', meta: 'Meta Ad Library', search: 'Google Ads Transparency', posts: 'Instagram' };
const LINK = { yt: 'Watch', meta: 'Ad Library', search: 'Landing page', posts: 'Post' };

function csv(rows, cols, names) {
  const esc = (v) => { let s = v == null ? '' : String(v); if (/^[=+\-@]/.test(s)) s = `'${s}`; return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const head = [...cols.map(([h]) => h), 'Source link'];
  const body = rows.map((x) => [names[x.slug] || x.slug, ...cols.slice(1).map(([, f]) => f(x)), x.url || '']);
  return '﻿' + [head, ...body].map((r) => r.map(esc).join(',')).join('\n');
}

export default function Evidence({ ev, raw, names, onClose }) {
  const [q, setQ] = useState('');
  useKey('Escape', onClose);
  useEffect(() => { setQ(''); }, [ev]);
  const all = useMemo(() => pick(raw, ev), [raw, ev]);
  const rows = useMemo(() => {
    const t = q.trim().toLowerCase();
    return t ? all.filter((x) => JSON.stringify([x.full, x.head, x.desc, x.creator, names[x.slug]]).toLowerCase().includes(t)) : all;
  }, [all, q, names]);
  const cols = COLS[ev.src];
  const shown = rows.slice(0, 300);
  const brands = new Set(all.map((x) => x.slug)).size;
  function download() {
    const blob = new Blob([csv(rows, cols, names)], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${ev.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <>
      <div className="scrim" style={{ zIndex: 80 }} onClick={onClose} />
      <aside className="evd" role="dialog" aria-modal="true" aria-label={`Evidence: ${ev.title}`}>
        <header className="evd-h">
          <div>
            <small>Evidence · {SOURCE[ev.src]}</small>
            <h2>{ev.title}</h2>
            <p>{all.length.toLocaleString('en-IN')} rows from {brands} brand{brands === 1 ? '' : 's'}. {ev.src === 'search'
              ? 'Google gives no link per search ad, so rows link to the brand’s page on Google Ads Transparency to check them.'
              : 'Every row links to the original.'}</p>
          </div>
          <button className="iconbtn" onClick={onClose} aria-label="Close"><Icon n="x" /></button>
        </header>
        <div className="evd-bar">
          <label className="search"><Icon n="search" /><input className="input" type="search" placeholder="Search these rows" value={q} onChange={(e) => setQ(e.target.value)} autoFocus /></label>
          <button className="btn" onClick={download}><Icon n="dl" />CSV</button>
        </div>
        <div className="evd-t tbl">
          <table className="grid-t">
            <thead><tr>{cols.map(([h, , k]) => <th key={h} className={k === 'n' ? 'n' : ''}>{h}</th>)}<th>Source</th></tr></thead>
            <tbody>
              {shown.map((x, i) => (
                <tr key={i}>
                  <td><Who name={names[x.slug] || x.slug} link={false} /></td>
                  {cols.slice(1).map(([h, f, k]) => {
                    const v = f(x);
                    return <td key={h} className={k === 'n' ? 'n' : ''}>{k === 'n' && typeof v === 'number' ? fmt(v) : v && String(v).length > 60 ? <span className="cl" title={v}>{v}</span> : v || '–'}</td>;
                  })}
                  <td>{x.url ? <a className="lnk" href={x.url} target="_blank" rel="noopener noreferrer">{x.gat ? 'Ads Transparency' : LINK[ev.src]}<Icon n="ext" size={12} /></a> : '–'}</td>
                </tr>
              ))}
              {!shown.length && <tr><td colSpan={cols.length + 1} className="muted" style={{ textAlign: 'center', padding: 28 }}>No rows match.</td></tr>}
            </tbody>
          </table>
        </div>
        {rows.length > shown.length && <p className="muted small evd-more">Showing the first 300 of {rows.length.toLocaleString('en-IN')}. Download the CSV for all of them.</p>}
      </aside>
    </>
  );
}

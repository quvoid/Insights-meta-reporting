import { Fragment, useMemo, useState } from 'react';
import { Icon } from './ui';

// Some ads were scraped while Google was rate-limiting, so their "text" is Google's error page. Show it as missing.
const ERROR_PAGE = /^Error \d{3} \(|That’s an error|That's an error/;
export const clean = (v) => (typeof v === 'string' && ERROR_PAGE.test(v) ? null : v);
const nfmt = (v) => { v = clean(v); return typeof v === 'number' ? v.toLocaleString('en-IN') : v == null || v === '' ? '–' : v; };
const isUrl = (v) => /^https?:\/\//.test(String(v || ''));
// Big counts read better short (466.9M); the exact number stays in the tooltip.
const kv = (v) => { v = clean(v); return typeof v === 'number' && Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : nfmt(v); };
const NUMLIKE = /^[-+]?[\d,]+(\.\d+)?\s*(%|x)?$/;
const DATELIKE = /^\d{4}-\d\d(-\d\d)?$/;

/** 'n' (numbers, right-aligned), 'd' (dates, no wrap) or 't' (text), decided from the column's own values. */
function kindOf(rows, k) {
  let n = 0, d = 0, seen = 0;
  for (const r of rows.slice(0, 200)) {
    const v = clean(r[k]);
    if (v == null || v === '' || v === '–') continue;
    seen += 1;
    if (typeof v === 'number' || NUMLIKE.test(String(v))) n += 1;
    else if (DATELIKE.test(String(v))) d += 1;
  }
  if (!seen) return 't';
  return n / seen >= 0.8 ? 'n' : d / seen >= 0.8 ? 'd' : 't';
}

/** A text cell: one or two lines, the full value in a tooltip when it's cut. */
function Txt({ v }) {
  const s = String(v);
  return s.length > 48 ? <span className="cl" title={s}>{s}</span> : s;
}

/**
 * Generic research table over {cols, rows} data: search, sort, column filters, 50/page, and a
 * click-to-expand row showing every field. show = visible columns, num = right-aligned numbers,
 * clip = 2-line clamped text, link = column holding a URL, fmt = {col: (v,row) => node}.
 */
export default function DataTable({ cols, rows, show, num = [], clip = [], link, fmt = {}, filters = [], defaultSort, label = 'rows' }) {
  const [q, setQ] = useState('');
  const [sort, setSort] = useState(defaultSort || null);
  const [dir, setDir] = useState(-1);
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState(null);
  const [fv, setFv] = useState({});
  const ix = (c) => cols.indexOf(c);
  const shown = show || cols;

  const opts = useMemo(() => Object.fromEntries(filters.map((c) => {
    const m = {};
    rows.forEach((r) => String(r[ix(c)] ?? '').split(/,\s*/).forEach((v) => { if (v) m[v] = (m[v] || 0) + 1; }));
    return [c, Object.entries(m).sort((a, b) => b[1] - a[1]).slice(0, 60)];
  })), [rows, filters.join()]);

  const view = useMemo(() => {
    let r = rows.map((row, i) => ({ row, i }));
    const t = q.trim().toLowerCase();
    if (t) r = r.filter(({ row }) => row.some((v) => v != null && String(v).toLowerCase().includes(t)));
    Object.entries(fv).forEach(([c, v]) => { if (v) r = r.filter(({ row }) => String(row[ix(c)] ?? '') === v || String(row[ix(c)] ?? '').split(/,\s*/).includes(v)); });
    if (sort) {
      const k = ix(sort);
      r.sort((a, b) => {
        const x = a.row[k], y = b.row[k];
        if (x == null) return 1; if (y == null) return -1;
        return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y))) * dir;
      });
    }
    return r;
  }, [rows, q, fv, sort, dir]);

  const per = 50, pages = Math.max(1, Math.ceil(view.length / per)), pg = Math.min(page, pages - 1);
  const cell = (c, v, row) => {
    if (fmt[c]) return fmt[c](v, row);
    if (c === link) return v ? <a href={v} target="_blank" rel="noopener" onClick={(e) => e.stopPropagation()} className="lnk">Open<Icon n="ext" size={13} /></a> : '–';
    const out = nfmt(v);
    return typeof out === 'string' && !num.includes(c) && !clip.includes(c) ? <Txt v={out} /> : out;
  };
  const by = (c) => { if (sort === c) setDir(-dir); else { setSort(c); setDir(-1); } };

  return (
    <div className="dt">
      <div className="toolbar">
        <label className="search"><Icon n="search" /><input className="input" type="search" placeholder={`Search ${rows.length.toLocaleString('en-IN')} ${label}`} value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} /></label>
        {filters.map((c) => (
          <select key={c} className="input" value={fv[c] || ''} onChange={(e) => { setFv({ ...fv, [c]: e.target.value }); setPage(0); }} aria-label={c}>
            <option value="">{c}: all</option>{opts[c].map(([v, n]) => <option key={v} value={v}>{v} ({n})</option>)}
          </select>
        ))}
        <div className="sp" /><span className="muted" style={{ fontSize: 12.5 }}>{view.length.toLocaleString('en-IN')} shown · click a row for every field</span>
      </div>
      <div className="tbl">
        <table className="grid-t" style={{ minWidth: Math.max(700, shown.length * 120) }}>
          <thead><tr>{shown.map((c) => <th key={c} className={`sort${num.includes(c) ? ' n' : ''}`} onClick={() => by(c)}>{c}{sort === c ? (dir > 0 ? ' ↑' : ' ↓') : ''}</th>)}</tr></thead>
          <tbody>
            {view.slice(pg * per, pg * per + per).map(({ row, i }) => (
              <Fragment key={i}>
                <tr className="click" onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}>
                  {shown.map((c) => {
                    const v = row[ix(c)];
                    return <td key={c} className={num.includes(c) ? 'n' : DATELIKE.test(String(v ?? '')) ? 'd' : ''}>{clip.includes(c) ? <div className="clip">{cell(c, v, row)}</div> : cell(c, v, row)}</td>;
                  })}
                </tr>
                {open === i && (
                  <tr className="det"><td colSpan={shown.length}>
                    <dl>{cols.map((c, k) => (clean(row[k]) == null || row[k] === '' ? null : (
                      <Fragment key={c}><dt>{c}</dt><dd>{isUrl(row[k]) ? <a href={row[k]} target="_blank" rel="noopener">{row[k]}</a> : nfmt(row[k])}</dd></Fragment>
                    )))}</dl>
                  </td></tr>
                )}
              </Fragment>
            ))}
            {!view.length && <tr><td colSpan={shown.length} className="muted" style={{ textAlign: 'center', padding: 30 }}>No rows match.</td></tr>}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="pager">
          <span className="muted">Page {pg + 1} of {pages}</span>
          <button className="iconbtn" disabled={!pg} onClick={() => setPage(pg - 1)} aria-label="Previous page"><Icon n="left" /></button>
          <button className="iconbtn" disabled={pg >= pages - 1} onClick={() => setPage(pg + 1)} aria-label="Next page"><Icon n="right" /></button>
        </div>
      )}
    </div>
  );
}

/** Small static table for {cols, rows} summaries. heat=true shades cells by value.
 *  Each column's alignment comes from its values, and the header always matches its cells. */
export function PlainTable({ t, heat, limit }) {
  if (!t || !t.rows?.length) return <p className="muted">No data.</p>;
  const rows = limit ? t.rows.slice(0, limit) : t.rows;
  const cols = heat ? ['', ...t.cols] : t.cols;
  const kinds = cols.map((_, k) => (k === 0 ? 't' : kindOf(rows, k)));
  const mx = heat ? Math.max(1, ...rows.flatMap((r) => r.slice(1).filter((v) => typeof v === 'number'))) : 1;
  // One brand, many columns: a grid of labelled values reads better than a one-row table you scroll sideways.
  if (rows.length === 1 && !heat && t.cols.length > 5) {
    return (
      <dl className="kvgrid">
        {t.cols.map((c, k) => (k === 0 ? null : (
          <div key={c}><dt>{c}</dt><dd className={kinds[k] === 'n' ? 'n' : kinds[k] === 'd' ? 'd' : 't'} title={String(clean(rows[0][k]) ?? '')}>{kv(rows[0][k])}</dd></div>
        )))}
      </dl>
    );
  }
  return (
    <div className="tbl">
      <table className="grid-t">
        <thead><tr>{cols.map((c, i) => <th key={i} className={kinds[i] === 'n' ? 'n' : ''}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i}>{r.map((v, k) => {
            const cv = clean(v);
            return (
              <td key={k} className={kinds[k] === 'n' ? 'n' : kinds[k] === 'd' ? 'd' : ''}
                  title={cv === null && v != null ? "Google didn't return this ad's text" : undefined}
                  style={heat && k && typeof v === 'number' && v ? { background: `color-mix(in srgb, var(--boost) ${Math.round((v / mx) * 45)}%, transparent)` } : null}>
                {k === 0 ? <b className="first">{nfmt(v)}</b> : heat && !v ? '·' : kinds[k] === 't' ? <Txt v={nfmt(v)} /> : nfmt(v)}
              </td>
            );
          })}</tr>
        ))}</tbody>
      </table>
    </div>
  );
}

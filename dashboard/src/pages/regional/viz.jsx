import { useState } from 'react';
import { Link } from 'react-router-dom';
import { logoFor } from '../../lib/nav';
import { Avatar, Seg } from '../../components/ui';
import { PlainTable } from '../../components/DataTable';

// The source tables name brands several ways ("Thangamayil Jewellery Ltd", "Joy Alukkas India",
// "Bhima Gold"…). Resolve each to the app's brand slug so rows get the right logo and link.
const ALIAS = [['malabar', 'malabar'], ['grt', 'grt'], ['thangamayil', 'thangamayil'], ['kalyan', 'kalyan-jewellers'],
  ['joy', 'joy-alukkas'], ['jos', 'jos-alukkas'], ['khazana', 'khazana'], ['bhima', 'bhima'], ['lalith', 'lalitha']];
const SHORT = { 'Thangamayil Jewellery Ltd': 'Thangamayil', 'Joy Alukkas India': 'Joy Alukkas', 'Khazana Jewellery': 'Khazana', Lalithaa: 'Lalitha', 'Bhima (official)': 'Bhima', 'Bhima Jewels': 'Bhima Jewellers' };
export const brandOf = (name) => {
  const n = String(name || '').toLowerCase();
  const hit = ALIAS.find(([k]) => n.includes(k));
  return { slug: hit ? hit[1] : null, name: SHORT[name] || name };
};

export const fmt = (v) => (typeof v !== 'number' ? v ?? '–' : Math.abs(v) >= 1e9 ? `${(v / 1e9).toFixed(1)}B` : Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(v >= 1e7 ? 0 : 1)}M` : Math.abs(v) >= 1e4 ? `${Math.round(v / 1e3)}K` : v.toLocaleString('en-IN'));
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const monLabel = (p) => `${MON[+p.slice(5, 7) - 1]} ’${p.slice(2, 4)}`;

export function Who({ name, link = true }) {
  const b = brandOf(name);
  const inner = <><Avatar src={b.slug ? logoFor(b.slug) : null} name={b.name} size="xs" /><span>{b.name}</span></>;
  return link && b.slug ? <Link to={`/regional/${b.slug}/strategy`} className="who-s">{inner}</Link> : <span className="who-s">{inner}</span>;
}

/** Ranked horizontal bars. rows: [{name, value, note?}] */
export function RankBars({ rows, unit = '', max, hi = 1 }) {
  const r = rows.filter((x) => x.value != null).sort((a, b) => b.value - a.value);
  const mx = max ?? Math.max(1, ...r.map((x) => x.value));
  return (
    <div className="rank">
      {r.map((x, i) => (
        <div className={`rank-r${i < hi ? ' lead1' : ''}`} key={x.name}>
          <Who name={x.name} />
          <s><u style={{ width: `${Math.max(0.6, (100 * x.value) / mx)}%` }} /></s>
          <em>{fmt(x.value)}{unit}{x.note && <small>{x.note}</small>}</em>
        </div>
      ))}
    </div>
  );
}

const TONES = ['t0', 't1', 't2', 't3', 't4', 't5'];
// Validated categorical order (orange, blue, pink, amber, violet, green; grey = Other). Same as the Insights page.
export const CAT = ['#E8590C', '#1971C2', '#D6336C', '#B35C00', '#7048E8', '#2F9E44'];
const OTHER = '#ADB5BD';
const ink = (c) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16) / 255); return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 ? '#111113' : '#fff'; };

/** Shares per brand across categories.
 *  Up to 4 categories (+ Other): a 100% stacked bar. More than that is too many slivers to read, so it becomes
 *  a brand × category grid of shares instead (unless `bars` forces bars, e.g. for an ordered scale).
 *  rows: [{name, parts:{cat:value}}]; colors: {cat: hex} (default: the categorical palette in order). */
export function StackBars({ rows, top = 5, order, colors, icons, bars = false }) {
  const tot = {};
  rows.forEach((r) => Object.entries(r.parts).forEach(([k, v]) => { tot[k] = (tot[k] || 0) + (v || 0); }));
  const keys = (order || Object.keys(tot).sort((a, b) => tot[b] - tot[a])).filter((k) => tot[k] > 0).slice(0, top);
  const hasOther = Object.keys(tot).some((k) => !keys.includes(k) && tot[k] > 0);
  const colorOf = (k) => (k === 'Other' ? OTHER : colors?.[k] || CAT[keys.indexOf(k)] || OTHER);
  const sumOf = (r) => Object.values(r.parts).reduce((s, v) => s + (v || 0), 0) || 1;
  const share = (r, k) => (100 * (k === 'Other' ? sumOf(r) - keys.reduce((s, x) => s + (r.parts[x] || 0), 0) : r.parts[k] || 0)) / sumOf(r);

  if (!bars && keys.length + (hasOther ? 1 : 0) > 5) {
    const cats = [...keys, ...(hasOther ? ['Other'] : [])];
    return <HeatGrid brands={rows.map((r) => r.name)} cats={cats} value={(b, c) => share(rows.find((r) => r.name === b), c)} hueOf={colorOf} icons={icons}
      note={`Share of each brand’s total. Totals: ${rows.map((r) => `${r.name} ${sumOf(r).toLocaleString('en-IN')}`).join(' · ')}.`} />;
  }
  return (
    <div className="stack">
      <div className="stack-lg">{keys.map((k) => <span key={k}><i style={{ background: colorOf(k) }} />{icons?.[k] && <b className={`logo ${icons[k]}`} aria-hidden="true" />}{k}</span>)}{hasOther && <span><i style={{ background: OTHER }} />Other</span>}</div>
      {rows.map((r) => {
        const sum = sumOf(r);
        const segs = keys.map((k) => [k, r.parts[k] || 0]);
        const other = sum - segs.reduce((s, x) => s + x[1], 0);
        if (other > 0) segs.push(['Other', other]);
        return (
          <div className="stack-r" key={r.name}>
            <Who name={r.name} />
            <s>{segs.filter((x) => x[1] > 0).map(([k, v]) => {
              const p = (100 * v) / sum;
              return <u key={k} style={{ width: `${p}%`, background: colorOf(k), color: ink(colorOf(k)) }} title={`${k}: ${Math.round(p)}% (${v.toLocaleString('en-IN')})`}>{p >= 12 ? `${Math.round(p)}%` : ''}</u>;
            })}</s>
            <em>{sum.toLocaleString('en-IN')}</em>
          </div>
        );
      })}
    </div>
  );
}

/** Brand × category heat grid. Values are shown as given (pass percentages for share views). */
export function HeatGrid({ brands, cats, value, unit = '%', note, hue = '#E8590C', hueOf, icons, onCell }) {
  const colOf = (c) => (hueOf ? hueOf(c) : hue);
  const all = brands.flatMap((b) => cats.map((c) => value(b, c) || 0));
  const mx = Math.max(1, ...all);
  return (
    <div className="scroll-x">
      <div className="heat" style={{ '--n': cats.length }}>
        <div className="heat-r heat-h"><span />{cats.map((c) => <span key={c} title={c}>{icons?.[c] && <b className={`logo ${icons[c]}`} aria-hidden="true" />}{c}{hueOf && <i className="hk" style={{ background: colOf(c) }} />}</span>)}</div>
        {brands.map((b) => {
          const vals = cats.map((c) => value(b, c) || 0); const rowMax = Math.max(...vals);
          return (
            <div className="heat-r" key={b}>
              <Who name={b} />
              {vals.map((v, i) => (
                <span key={i} className={`${v && v === rowMax ? 'mx' : ''}${onCell && v ? ' clk' : ''}`} title={`${brandOf(b).name} · ${cats[i]}: ${Math.round(v)}${unit}${onCell && v ? ' · click for the rows' : ''}`}
                  {...(onCell && v ? { role: 'button', tabIndex: 0, onClick: () => onCell(b, cats[i]), onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onCell(b, cats[i]); } } } : {})}
                  style={{ background: v ? `color-mix(in srgb, ${colOf(cats[i])} ${Math.round(5 + 80 * (v / mx) ** 0.85)}%, var(--sunk))` : 'var(--sunk)', color: v / mx > 0.45 ? '#fff' : 'var(--ink-2)' }}>
                  {v ? `${Math.round(v)}${unit}` : '·'}
                </span>
              ))}
            </div>
          );
        })}
      </div>
      {note && <p className="viz-note">{note}</p>}
    </div>
  );
}

/** Small-multiple sparklines (one per brand) over a shared month axis, each scaled to its own max. */
export function Sparks({ months, rows }) {
  const W = 220, H = 46;
  return (
    <div className="sparks">
      {rows.map((r) => {
        const mx = Math.max(1, ...r.values); const n = r.values.length;
        const pts = r.values.map((v, i) => [(i / (n - 1)) * W, H - 3 - (v / mx) * (H - 8)]);
        const pk = r.values.indexOf(mx);
        const total = r.values.reduce((s, v) => s + v, 0);
        return (
          <div className="spark" key={r.name}>
            <div className="spark-h"><Who name={r.name} /><em>{fmt(total)}</em></div>
            <div className="spark-plot">
              <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">
                <path d={`M0 ${H} L${pts.map((p) => p.join(' ')).join(' L')} L${W} ${H} Z`} className="area" />
                <path d={`M${pts.map((p) => p.join(' ')).join(' L')}`} className="line" />
              </svg>
              {/* The peak dot is HTML, positioned in %, so it stays round however wide the line stretches. */}
              <i className="pk" style={{ left: `${(pts[pk][0] / W) * 100}%`, top: `${(pts[pk][1] / H) * 100}%` }}
                data-tip={`${r.name} peaked in ${monLabel(months[pk])}: ${fmt(mx)}`} aria-label={`${r.name} peaked in ${monLabel(months[pk])}: ${fmt(mx)}`} role="img" />
            </div>
            <div className="spark-f"><span>{monLabel(months[0])}</span><span>Peak {monLabel(months[pk])}</span><span>{monLabel(months[n - 1])}</span></div>
          </div>
        );
      })}
    </div>
  );
}

/** Median offer (dark) inside the max offer (light), per brand. */
export function OfferRange({ depth }) {
  const rows = Object.entries(depth).sort((a, b) => b[1].median - a[1].median);
  return (
    <div className="offer">
      <div className="offer-ax"><span /><span><i>0%</i><i>25%</i><i>50%</i></span><span /></div>
      {rows.map(([name, d]) => (
        <div className="offer-r" key={name}>
          <Who name={name} />
          <s><u className="max" style={{ width: `${2 * d.max}%` }} /><u className="med" style={{ width: `${2 * d.median}%` }} /></s>
          <em><b>{d.median}%</b> median · up to {d.max}%<small>{d.n} ads state an offer</small></em>
        </div>
      ))}
    </div>
  );
}

/** A visual block with an optional "Chart / Table" switch to the raw numbers. */
export function Block({ title, lead, table, heat, children, aside }) {
  const [v, setV] = useState('chart');
  return (
    <section className="vblock card">
      <div className="vblock-h">
        <div><h3>{title}</h3>{lead && <p>{lead}</p>}</div>
        <div className="vblock-a">{aside}{table && <Seg value={v} onChange={setV} options={[['chart', 'Chart'], ['table', 'Table']]} />}</div>
      </div>
      {v === 'chart' ? children : <PlainTable t={table} heat={heat} />}
    </section>
  );
}

// ── shape helpers over the {cols, rows} tables ───────────────────────────
export const col = (t, c) => t.cols.indexOf(c);
/** Brand-rows table → [{name, parts:{col:value}}] for the given columns. */
export const partsOf = (t, cols) => t.rows.map((r) => ({ name: r[0], parts: Object.fromEntries(cols.map((c) => [c, r[col(t, c)] || 0])) }));
/** meta_matrix (rows = categories, cols = brands) → [{name: brand, parts:{category:value}}]. */
export const pivot = (m) => m.cols.map((b, j) => ({ name: b, parts: Object.fromEntries(m.rows.map((r) => [r[0], r[j + 1] || 0])) }));

// One chart vocabulary for the brief. Every value is printed on the chart (no hover-only tooltips),
// the client's row is marked, and each chart has a text equivalent for screen readers.
import { Logo } from './parts.jsx';

const SHADES = ['var(--ink)', 'var(--ink-60)', 'var(--ink-35)', 'var(--ink-15)', 'var(--line-2)'];

function Who({ slug, brands, client }) {
  const b = brands[slug] || { name: slug };
  return (
    <span className={`who${slug === client ? ' is-client' : ''}`}>
      <Logo src={b.logo_url} name={b.name} size={22} /><span className="who-n">{b.name}</span>
      {slug === client && <span className="sr"> (your brand)</span>}
    </span>
  );
}

export function Bars({ c, brands }) {
  const max = Math.max(...c.rows.map((r) => r.value), 1);
  return (
    <div className="ch-bars" role="table" aria-label="Bar chart">
      {c.rows.map((r) => (
        <div key={r.slug} role="row" className={`chr${r.slug === c.client ? ' me' : ''}`}>
          <span role="rowheader"><Who slug={r.slug} brands={brands} client={c.client} /></span>
          <span role="cell" className="chr-v">
            <span className="bar"><span style={{ width: `${(100 * r.value) / max}%` }} /></span>
            <b className="num">{r.label}</b>{r.sub && <small>{r.sub}</small>}
          </span>
        </div>
      ))}
    </div>
  );
}

export function Pair({ c, brands }) {
  return (
    <div className="ch-bars">
      <p className="legend" aria-hidden="true"><i className="sw sw-a" />{c.a_label}<i className="sw sw-b" />{c.b_label}</p>
      <div role="table" aria-label={`${c.a_label} and ${c.b_label} by brand`}>
        {c.rows.map((r) => (
          <div key={r.slug} role="row" className={`chr${r.slug === c.client ? ' me' : ''}`}>
            <span role="rowheader"><Who slug={r.slug} brands={brands} client={c.client} /></span>
            <span role="cell" className="chr-v pair">
              <span className="pr"><span className="bar a"><span style={{ width: `${r.a}%` }} /></span><b className="num">{r.a}%</b><span className="sr"> {c.a_label}</span></span>
              <span className="pr"><span className="bar"><span style={{ width: `${r.b}%` }} /></span><b className="num">{r.b}%</b><span className="sr"> {c.b_label}</span></span>
              {r.sub && <small>{r.sub}</small>}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function Stack({ c, brands }) {
  return (
    <div className="ch-bars">
      <p className="legend" aria-hidden="true">{c.keys.map((k, i) => <span key={k}><i className="sw" style={{ background: SHADES[i] }} />{k}</span>)}</p>
      <div role="table" aria-label="Mix by brand">
        {c.rows.map((r) => {
          const tot = c.count ? Object.values(r.parts).reduce((a, b) => a + b, 0) || 1 : 100;
          return (
            <div key={r.slug} role="row" className={`chr${r.slug === c.client ? ' me' : ''}`}>
              <span role="rowheader"><Who slug={r.slug} brands={brands} client={c.client} /></span>
              <span role="cell" className="chr-v">
                <span className="stack">
                  {c.keys.map((k, i) => r.parts[k] ? (
                    <span key={k} style={{ flexGrow: r.parts[k], background: SHADES[i], color: i < 2 ? 'var(--panel)' : 'var(--ink)' }}>
                      {(c.count ? r.parts[k] : r.parts[k] >= 12) ? <em>{r.parts[k]}{c.count ? '' : '%'}</em> : null}
                    </span>) : null)}
                </span>
                <span className="sr">{c.keys.map((k) => `${k} ${r.parts[k] || 0}${c.count ? '' : '%'}`).join(', ')}</span>
                {c.count && <small className="num">{r.total}</small>}
              </span>
            </div>
          );
        })}
      </div>
      {!c.count && <p className="ch-note">Segments under 12% are unlabelled; the screen-reader text lists every value.</p>}
    </div>
  );
}

export function Heat({ c, brands }) {
  const max = Math.max(...c.rows.flatMap((r) => r.values), 1);
  const wk = c.weeks.map((w) => new Date(w));
  const markAt = (m) => wk.findIndex((w) => new Date(m.date) >= w && new Date(m.date) < new Date(+w + 7 * 864e5));
  const marks = c.marks.map((m) => ({ ...m, i: markAt(m) })).filter((m) => m.i >= 0);
  return (
    <div className="scroll-x">
      <table className="heat">
        <caption className="sr">Google creatives live per week, by brand</caption>
        <thead>
          <tr><th scope="col"><span className="sr">Brand</span></th>
            {wk.map((w, i) => <th key={i} scope="col" className="hw">{w.getDate() <= 7 ? w.toLocaleDateString('en-IN', { month: 'short' }) : ''}<span className="sr">Week of {w.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</span></th>)}
          </tr>
          {marks.length > 0 && (
            <tr className="hm"><th scope="row"><small>Calendar</small></th>
              {wk.map((_, i) => { const m = marks.filter((x) => x.i === i); return <td key={i}>{m.length ? <span className="mk" title={m.map((x) => x.name).join(', ')}>▼<span className="sr">{m.map((x) => x.name).join(', ')}</span></span> : null}</td>; })}
            </tr>)}
        </thead>
        <tbody>
          {c.rows.map((r) => (
            <tr key={r.slug} className={r.slug === c.client ? 'me' : ''}>
              <th scope="row"><Who slug={r.slug} brands={brands} client={c.client} /></th>
              {r.values.map((v, i) => (
                <td key={i} style={{ '--a': v ? 0.12 + 0.88 * (v / max) : 0 }} className={v / max > 0.55 ? 'hot' : ''}>
                  <span>{v || ''}</span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {marks.length > 0 && <p className="ch-note">▼ {marks.map((m) => m.name).join(' · ')}</p>}
    </div>
  );
}

export function Table({ c, brands }) {
  return (
    <div className="scroll-x">
      <table className="tbl ch-tbl">
        <thead><tr>{c.cols.map((h, i) => <th key={i} scope="col" className={i && typeof c.rows[0]?.[i] === 'number' ? 'n' : ''}>{h}</th>)}</tr></thead>
        <tbody>
          {c.rows.map((r, i) => {
            const link = r[c.cols.length];
            return (
              <tr key={i}>
                {r.slice(0, c.cols.length).map((v, j) => (
                  <td key={j} className={typeof v === 'number' ? 'n num' : j === c.cols.length - 1 ? 'wrap' : ''}>
                    {j === 0 && brands[v] ? <Who slug={v} brands={brands} /> : j === 0 && link ? <a href={link} target="_blank" rel="noopener noreferrer">{v}</a> : v}
                    {j === c.cols.length - 1 && link && j !== 0 && <> <a className="src-link" href={link} target="_blank" rel="noopener noreferrer">Open<span className="sr"> source</span></a></>}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function Chart({ c, brands }) {
  if (!c) return null;
  const C = { bars: Bars, pair: Pair, stack: Stack, heat: Heat, table: Table }[c.type];
  return C ? <div className="chart"><C c={c} brands={brands} /></div> : null;
}

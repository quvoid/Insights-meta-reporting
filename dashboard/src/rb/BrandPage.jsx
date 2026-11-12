import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from './api.js';
import { AppBar, Logo, useWorkspace } from './parts.jsx';

const TABS = [['strategy', 'Strategy'], ['meta', 'Meta ads'], ['google', 'Google & YouTube'], ['instagram', 'Creators']];
const nf = (n) => (n == null ? '—' : Number(n).toLocaleString('en-IN'));
const compact = (n) => (n == null ? '—' : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e4 ? `${Math.round(n / 1e3)}K` : nf(n));
const day = (s) => (s ? new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '');

function Tabs({ tab, base, counts }) {
  const nav = useNavigate();
  const refs = useRef([]);
  const i = TABS.findIndex(([k]) => k === tab);
  function key(e) {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (e.key === 'Home' || e.key === 'End' || d) {
      e.preventDefault();
      const n = e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : (i + d + TABS.length) % TABS.length;
      nav(`${base}/${TABS[n][0]}`);
      refs.current[n]?.focus();
    }
  }
  return (
    <div className="tabs" role="tablist" aria-label="Brand views" onKeyDown={key}>
      {TABS.map(([k, l], j) => (
        <Link key={k} ref={(el) => { refs.current[j] = el; }} role="tab" aria-selected={k === tab} tabIndex={k === tab ? 0 : -1}
              to={`${base}/${k}`} className={k === tab ? 'on' : ''}>
          {l}{k !== 'strategy' && counts[k] ? <span className="num">{compact(counts[k])}</span> : null}
        </Link>
      ))}
    </div>
  );
}

function ListEditor({ title, items, auto, canEdit, onSave, empty }) {
  const [edit, setEdit] = useState(false);
  const [txt, setTxt] = useState('');
  const shown = items?.length ? items : auto;
  const fromData = !items?.length && auto?.length > 0;
  async function save() { await onSave(txt.split('\n')); setEdit(false); }
  return (
    <div className="card pane">
      <div className="pane-h">
        <h3>{title}</h3>
        {canEdit && !edit && <button className="lnk" onClick={() => { setTxt((shown || []).join('\n')); setEdit(true); }}>Edit<span className="sr"> {title}</span></button>}
      </div>
      {edit ? (
        <>
          <label className="sr" htmlFor={title}>{title}, one point per line</label>
          <textarea id={title} rows={5} value={txt} onChange={(e) => setTxt(e.target.value)} />
          <div className="fd-row"><button className="btn btn-ink" onClick={save}>Save</button><button className="btn" onClick={() => setEdit(false)}>Cancel</button>
            <span className="muted small">One point per line.</span></div>
        </>
      ) : shown?.length ? (
        <><ul className="pts">{shown.map((x) => <li key={x}>{x}</li>)}</ul>{fromData && <p className="muted small">From the data. Edit to replace with your own reading.</p>}</>
      ) : <p className="muted">{empty}</p>}
    </div>
  );
}

function MonthHeat({ months, values, calendar }) {
  const max = Math.max(...values, 1);
  const peak = values.indexOf(Math.max(...values));
  const fest = (m) => calendar.filter((c) => c.date.slice(0, 7) === m.slice(0, 7));
  return (
    <div className="scroll-x">
      <table className="mheat">
        <caption className="sr">Live Google creatives per month</caption>
        <thead><tr>{months.map((m) => <th key={m} scope="col">{new Date(m).toLocaleDateString('en-IN', { month: 'short' })}{fest(m).length > 0 && <span className="dot" aria-hidden="true" />}</th>)}</tr></thead>
        <tbody><tr>{values.map((v, i) => (
          <td key={i} className={`${i === peak ? 'peak' : ''}${v / max > 0.55 ? ' hot' : ''}`} style={{ '--a': v ? 0.1 + 0.9 * (v / max) : 0 }}>
            <span className="num">{nf(v)}</span>
            {fest(months[i]).length > 0 && <span className="sr">, {fest(months[i]).map((c) => c.name).join(', ')}</span>}
          </td>))}</tr></tbody>
      </table>
    </div>
  );
}

function Strategy({ d, ws, slug, brand, reload }) {
  const p = d.profile || {};
  const k = p.kpis || {};
  const prof = d.brand.profile || {};
  const canEdit = ws.my_role !== 'viewer';
  const [line, setLine] = useState(null);
  const save = (body) => api(`/workspaces/${slug}/brands/${brand}/profile`, { method: 'PATCH', body }).then(reload);
  const fests = d.calendar.filter((c) => d.months.some((m) => c.date.slice(0, 7) === m.slice(0, 7)));
  const tiles = [
    k.google && [nf(k.google.total), 'Google creatives', `${k.google.search}% search · ${k.google.video}% video · ${k.google.maps ? `${k.google.maps}% Maps` : `${k.google.display}% display`}`],
    k.meta && [nf(k.meta.live), 'Live Meta ads', `${k.meta.recent_pct}% launched in the last 30 days`],
    k.youtube?.length > 0 && [k.youtube.map((y) => `${y.share}%`).join(' / '), `Share of ${k.youtube.map((y) => y.lang).join(' / ')} ad views`, k.youtube.map((y) => `${y.videos} ${y.lang}`).join(', ') + ' videos'],
    k.creators && [nf(k.creators.n), 'Creators', `${k.creators.boosted_pct}% of collabs look boosted · ${k.creators.posts} posts`],
  ].filter(Boolean);
  return (
    <>
      <section className="takeaway brand-take" aria-label="Strategy in one line">
        <span className="tk-l">{prof.archetype || 'Their strategy in one line'}</span>
        {line === null ? (
          <div className="tk-row">
            <p className="big">{prof.line || p.auto_line || 'Not enough data yet.'}</p>
            {canEdit && <button className="lnk" onClick={() => setLine(prof.line || p.auto_line || '')}>Edit<span className="sr"> strategy line</span></button>}
          </div>
        ) : (
          <div className="ed">
            <label className="sr" htmlFor="line">Strategy line</label>
            <textarea id="line" className="big" rows={2} value={line} onChange={(e) => setLine(e.target.value)} />
            <div className="fd-row"><button className="btn btn-ink" onClick={async () => { await save({ line }); setLine(null); }}>Save</button>
              <button className="btn" onClick={() => setLine(null)}>Cancel</button></div>
          </div>
        )}
        {!prof.line && p.auto_line && line === null && <p className="muted small">From the data.</p>}
      </section>

      {tiles.length > 0 && <div className="kpis">{tiles.map(([v, l, sub]) => <div key={l} className="kpi"><small>{l}</small><b className="num">{v}</b><span className="muted small">{sub}</span></div>)}</div>}

      <div className="g2">
        <ListEditor title="Where they're weak" items={prof.weak} auto={p.auto_weak} canEdit={canEdit}
                    empty="Nothing stands out in the data yet." onSave={(weak) => save({ weak })} />
        <ListEditor title="How to beat them" items={prof.beat} canEdit={canEdit}
                    empty={canEdit ? 'Your recommendation. We don’t generate this part.' : 'No recommendation yet.'} onSave={(beat) => save({ beat })} />
      </div>

      {p.monthly && (
        <section className="sect">
          <h2 className="sec-h">When they spend</h2>
          <p className="lead">Live Google creatives by month, up to {day(d.as_of)}. The busiest month is outlined.{fests.length > 0 && ' Dots mark months with a date on your calendar.'}</p>
          <div className="card pad"><MonthHeat months={d.months} values={p.monthly} calendar={d.calendar} />
            {fests.length > 0 && <p className="ch-note">{fests.map((c) => `${c.name} (${day(c.date)})`).join(' · ')}</p>}</div>
        </section>
      )}

      {p.shifts?.length > 0 && (
        <section className="sect">
          <h2 className="sec-h">What changed in the last 30 days</h2>
          <p className="lead">Share of Meta ads launched in the last 30 days against their older live ads. Changes of 20 points or more.</p>
          <div className="card pad scroll-x"><table className="tbl shifts"><thead><tr><th scope="col">What</th><th scope="col" className="n">Before</th><th scope="col" className="n">Last 30 days</th><th scope="col" className="n">Change</th></tr></thead>
            <tbody>{p.shifts.map((x) => <tr key={x.dim + x.what}><td><span className="muted">{x.dim}:</span> {x.what}</td><td className="n num">{x.before}%</td><td className="n num">{x.after}%</td><td className="n num"><b>{x.delta > 0 ? '+' : ''}{x.delta}</b></td></tr>)}</tbody></table></div>
        </section>
      )}

      <div className="g2 sect">
        {p.campaigns?.length > 0 && (
          <div className="card pane"><h3>Campaigns we can see</h3><p className="muted small">From the UTM tags on their live Meta ads.</p>
            <ul className="kv">{p.campaigns.map((c) => <li key={c.name}><code>{c.name}</code><span className="num">{c.ads} ads{c.first ? ` · from ${day(c.first)}` : ''}</span></li>)}</ul></div>
        )}
        {p.evergreen?.length > 0 && (
          <div className="card pane"><h3>Proven creatives</h3><p className="muted small">The live Meta ads they have paid for longest.</p>
            <ul className="kv">{p.evergreen.map((e, i) => <li key={`${e.link}-${i}`}><span>{e.hook || 'No text'}</span><span className="num">{e.days} days{e.link && <> · <a href={e.link} target="_blank" rel="noopener noreferrer">Ad Library</a></>}</span></li>)}</ul>
            {p.recent_hooks?.length > 0 && <><h4 className="h4">Opening lines of the newest ads</h4><ul className="pts">{p.recent_hooks.map((h) => <li key={h}>{h}</li>)}</ul></>}
          </div>
        )}
      </div>

      {p.top_creators?.length > 0 && (
        <section className="sect">
          <h2 className="sec-h">Creator programme</h2>
          <p className="lead">{k.creators.n} creators across {k.creators.posts} collab posts, {compact(k.creators.views)} views. {Object.entries(k.creators.tiers).filter(([, n]) => n).map(([t, n]) => `${n} ${t}`).join(', ')}.</p>
          <div className="g3">{p.top_creators.map((c) => (
            <a key={c.handle} className="card creator" href={`https://www.instagram.com/${c.handle}/`} target="_blank" rel="noopener noreferrer">
              <b>@{c.handle}</b><small className="muted">{c.tier || 'Unknown size'} · {compact(c.followers)} followers</small>
              <span className="num">{compact(c.views)} views{c.verdict ? ` · ${c.verdict.toLowerCase()}` : ''}</span>
            </a>))}</div>
        </section>
      )}

      {d.moves.length > 0 && (
        <section className="sect">
          <h2 className="sec-h">Recent moves</h2>
          <ol className="feed card">{d.moves.map((m) => (
            <li key={`${m.date}-${m.text}`} className="nob"><time className="num" dateTime={m.date}>{day(m.date)}</time><span className="mv-c">{m.ch}</span><p>{m.text}</p>
              {m.url ? <a href={m.url} className="src-link" target="_blank" rel="noopener noreferrer">Open<span className="sr"> source</span></a> : <span />}</li>))}</ol>
        </section>
      )}
    </>
  );
}

const DATES = new Set(['start_date', 'first_shown', 'last_shown', 'date']);

function Rows({ slug, brand, source }) {
  const [q, setQ] = useState('');
  const [live, setLive] = useState(false);
  const [page, setPage] = useState(0);
  const [d, setD] = useState(null);
  const [err, setErr] = useState('');
  useEffect(() => { setPage(0); }, [q, live, source]);
  useEffect(() => {
    const t = setTimeout(() => {
      setErr('');
      api(`/workspaces/${slug}/brands/${brand}/rows?source=${source}&q=${encodeURIComponent(q)}&live=${live}&page=${page}`)
        .then(setD).catch((x) => setErr(x.message));
    }, q ? 250 : 0);
    return () => clearTimeout(t);
  }, [slug, brand, source, q, live, page]);
  const cell = (c, v) => {
    if (v == null || v === '') return <span className="faint">—</span>;
    if (c === 'is_active') return v ? 'Live' : 'Ended';
    if (['views', 'likes', 'days_running'].includes(c)) return nf(v);
    if (['start_date', 'first_shown', 'last_shown', 'date'].includes(c)) return day(v);
    if (c === 'creator') return `@${v}`;
    return v;
  };
  const num = (c) => ['views', 'likes', 'days_running'].includes(c);
  return (
    <section className="sect" aria-label="Data">
      <div className="tbar">
        <label className="search"><span className="sr">Search</span><input type="search" placeholder="Search text, creators, advertisers" value={q} onChange={(e) => setQ(e.target.value)} /></label>
        {source === 'meta' && <label className="chk sm"><input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} /><span>Live only</span></label>}
        <span className="muted small" aria-live="polite">{d ? `${nf(d.total)} rows` : ''}</span>
        {d?.total > 0 && <a className="btn" style={{ marginLeft: 'auto' }} download
          href={`/api/workspaces/${slug}/brands/${brand}/rows.csv?source=${source}&q=${encodeURIComponent(q)}&live=${live}`}>Download CSV</a>}
      </div>
      {err && <p className="err" role="alert">{err}</p>}
      {!d && !err && <div className="skel" style={{ height: 300 }} aria-busy="true" />}
      {d && d.total === 0 && <div className="empty card"><h2>No rows</h2><p>{q ? 'Nothing matches that search.' : 'Nothing was collected from this source for this brand.'}</p></div>}
      {d && d.total > 0 && (
        <div className="card scroll-x tbl-wrap">
          <table className="data grid-t">
            <thead><tr>{d.cols.map((c) => <th key={c.key} scope="col" className={num(c.key) ? 'n' : ''}>{c.label}</th>)}<th scope="col"><span className="sr">Source</span></th></tr></thead>
            <tbody>{d.rows.map((r, i) => (
              <tr key={`${r.link}-${i}`}>{d.cols.map((c) => <td key={c.key} className={num(c.key) ? 'n num' : DATES.has(c.key) ? 'd' : ''}>
                {c.key === 'text' && r[c.key] ? <span className="cl" title={r[c.key]}>{cell(c.key, r[c.key])}</span> : cell(c.key, r[c.key])}</td>)}
                <td>{r.link ? <a className="src-link" href={r.link} target="_blank" rel="noopener noreferrer">Open<span className="sr"> source</span></a> : null}</td></tr>))}</tbody>
          </table>
        </div>
      )}
      {d && d.total > 50 && (
        <nav className="pager" aria-label="Pages">
          <button className="btn" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="muted small num">{page * 50 + 1}–{Math.min((page + 1) * 50, d.total)} of {nf(d.total)}</span>
          <button className="btn" disabled={(page + 1) * 50 >= d.total} onClick={() => setPage(page + 1)}>Next</button>
        </nav>
      )}
    </section>
  );
}

export default function BrandPage() {
  const { slug, brand, tab = 'strategy' } = useParams();
  const [ws] = useWorkspace(slug);
  const [d, setD] = useState(null);
  const [err, setErr] = useState('');
  const load = () => api(`/workspaces/${slug}/brands/${brand}`).then(setD).catch((x) => setErr(x.message));
  useEffect(() => { setD(null); load(); }, [slug, brand]); // eslint-disable-line react-hooks/exhaustive-deps

  if (err) return <div className="app"><AppBar /><main className="wrap"><div className="empty card"><h2>Can’t open this brand</h2><p>{err}</p><Link className="btn" to={`/w/${slug}`}>Back to the brief</Link></div></main></div>;
  if (!ws || !d) return <div className="app"><AppBar /><main className="wrap"><div className="skel" style={{ height: 420 }} aria-busy="true" /></main></div>;
  const b = d.brand;
  const base = `/w/${slug}/b/${brand}`;
  return (
    <div className="app">
      <AppBar><nav className="crumbs" aria-label="Breadcrumb"><Link to={`/w/${slug}`}>{ws.name}</Link><span aria-hidden="true">›</span><span aria-current="page">{b.name}</span></nav></AppBar>
      <main className="wrap">
        <nav className="brand-strip" aria-label="Brands in this workspace">
          {ws.brands.map((x) => <Link key={x.slug} to={`/w/${slug}/b/${x.slug}/${tab}`} aria-current={x.slug === brand ? 'page' : undefined}><Logo src={x.logo_url} name={x.name} size={22} /><span>{x.name}</span></Link>)}
        </nav>
        <header className="bhead">
          <Logo src={b.logo_url} name={b.name} size={56} />
          <div><h1 className="pg-h">{b.name}{b.role === 'client' && <span className="you">Your brand</span>}</h1>
            <p className="muted">{b.website && <a href={b.website} target="_blank" rel="noopener noreferrer">{b.website.replace(/^https?:\/\/(www\.)?/, '')}</a>}{b.instagram && <> · <a href={`https://www.instagram.com/${b.instagram}/`} target="_blank" rel="noopener noreferrer">@{b.instagram}</a></>}{d.as_of && <> · data to {day(d.as_of)}</>}</p></div>
        </header>
        <Tabs tab={tab} base={base} counts={d.counts} />
        <div role="tabpanel" aria-label={TABS.find(([k]) => k === tab)?.[1]}>
          {tab === 'strategy' ? <Strategy d={d} ws={ws} slug={slug} brand={brand} reload={load} /> : <Rows slug={slug} brand={brand} source={tab} />}
        </div>
      </main>
    </div>
  );
}

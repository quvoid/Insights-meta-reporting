import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from './api.js';
import { AppBar, Logo, useWorkspace } from './parts.jsx';
import { Chart } from './charts.jsx';

const SRC = { meta: 'Meta ads', google: 'Google ads', instagram: 'Creator posts' };
const CH = { meta: 'Meta', google: 'Google', youtube: 'YouTube', creator: 'Creator' };
const day = (s) => new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });

function Editable({ value, placeholder, onSave, canEdit, big, label }) {
  const [txt, setTxt] = useState(value || '');
  const [state, setState] = useState('');
  useEffect(() => setTxt(value || ''), [value]);
  if (!canEdit) return value ? <p className={big ? 'big' : ''}>{value}</p> : null;
  async function save() {
    setState('saving');
    try { await onSave(txt.trim()); setState('saved'); } catch (x) { setState(x.message); }
  }
  return (
    <div className="ed">
      <label className="sr" htmlFor={label}>{label}</label>
      <textarea id={label} className={big ? 'big' : ''} value={txt} placeholder={placeholder}
                rows={Math.max(big ? 3 : 2, Math.ceil(txt.length / (big ? 85 : 110)) + 1)}
                onChange={(e) => { setTxt(e.target.value); setState(''); }} />
      {(txt !== (value || '') || state) && (
        <div className="fd-row">
          <button className="btn" onClick={save} disabled={state === 'saving' || txt === (value || '')}>Save</button>
          {state && <span className="muted" role="status">{state === 'saved' ? 'Saved. Approve the brief again to show viewers.' : state === 'saving' ? 'Saving' : state}</span>}
        </div>
      )}
    </div>
  );
}

function Finding({ f, i, brands, slug, canEdit, reload }) {
  return (
    <article className="fd card" id={f.id} aria-labelledby={`${f.id}-h`}>
      <header>
        <span className="fd-n num" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
        <div><small>{f.kicker}</small><h2 id={`${f.id}-h`}>{f.title}</h2></div>
      </header>
      {f.client_line && <p className="fd-me">{f.client_line}</p>}
      <Chart c={f.chart} brands={brands} />
      <div className="fd-act">
        <span className="fd-act-l">What we’d do</span>
        <Editable value={f.action} canEdit={canEdit} label={`Recommendation for finding ${i + 1}`}
                  placeholder="The recommendation for the client. Findings without one stay hidden from viewers."
                  onSave={(action) => api(`/workspaces/${slug}/brief/findings/${f.id}`, { method: 'PATCH', body: { action } }).then(reload)} />
      </div>
      <footer className="fd-foot">
        <span className={`conf conf-${f.confidence}`}>{f.confidence[0].toUpperCase() + f.confidence.slice(1)} confidence · {f.sample.toLocaleString('en-IN')} data points</span>
        <span>{f.evidence} {f.note}</span>
        <span>Source: {f.source}{f.links?.length > 0 && <> · {f.links.map((l, j) => <a key={l} href={l} target="_blank" rel="noopener noreferrer">example {j + 1}</a>).reduce((a, b) => [a, ', ', b])}</>}</span>
      </footer>
    </article>
  );
}

function Share({ slug }) {
  const [list, setList] = useState(null);
  const [f, setF] = useState({ email: '', role: 'viewer' });
  const [err, setErr] = useState('');
  useEffect(() => { api(`/workspaces/${slug}/members`).then(setList); }, [slug]);
  async function add(e) {
    e.preventDefault(); setErr('');
    try { setList(await api(`/workspaces/${slug}/members`, { method: 'POST', body: f })); setF({ ...f, email: '' }); }
    catch (x) { setErr(x.message); }
  }
  async function remove(email) { setList(await api(`/workspaces/${slug}/members/${encodeURIComponent(email)}`, { method: 'DELETE' })); }
  return (
    <details className="share card">
      <summary>Share</summary>
      <form onSubmit={add} className="share-f">
        <label className="fld grow"><span>Email of a teammate with an account</span>
          <input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required /></label>
        <label className="fld"><span>Access</span>
          <select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
            <option value="viewer">Can view approved brief</option><option value="editor">Can edit</option>
          </select></label>
        <button className="btn btn-ink">Add</button>
      </form>
      {err && <p className="err" role="alert">{err}</p>}
      <ul className="share-l">
        {(list || []).map((m) => (
          <li key={m.email}><span><b>{m.name}</b> <span className="muted">{m.email}</span></span><span className="muted">{m.role}</span>
            {m.role !== 'owner' && <button className="lnk" onClick={() => remove(m.email)}>Remove<span className="sr"> {m.name}</span></button>}</li>
        ))}
      </ul>
    </details>
  );
}

export default function Brief() {
  const { slug } = useParams();
  const nav = useNavigate();
  const [ws] = useWorkspace(slug);
  const [b, setB] = useState(undefined);
  const [err, setErr] = useState('');
  const load = () => api(`/workspaces/${slug}/brief`).then(setB)
    .catch((e) => { if (e.status === 404) setB(null); else setErr(e.message); });
  useEffect(() => { load(); }, [slug]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!ws || b === undefined) return <div className="app"><AppBar /><main className="wrap"><div className="skel" style={{ height: 400 }} /></main></div>;
  const canEdit = ws.my_role !== 'viewer';
  const client = ws.brands.find((x) => x.role === 'client');
  const brands = Object.fromEntries((b?.data.brands || ws.brands).map((x) => [x.slug, x]));
  const D = b?.data;
  const visible = D ? D.findings.filter((f) => canEdit || f.action) : [];

  async function approve() { await api(`/workspaces/${slug}/brief/approve`, { method: 'POST' }); load(); }
  async function refresh() {
    setErr('');
    try { await api(`/workspaces/${slug}/build`, { method: 'POST' }); nav(`/w/${slug}/building`); } catch (x) { setErr(x.message); }
  }

  return (
    <div className="app">
      <AppBar><span className="crumb">{ws.name}</span></AppBar>
      <main className="wrap brief">
        <div className="brief-h">
          <Logo src={client?.logo_url} name={client?.name} size={52} />
          <div className="grow">
            <p className="eyebrow">Competitive brief</p>
            <h1 className="pg-h">{client?.name} and {ws.brands.length - 1} competitor{ws.brands.length === 2 ? '' : 's'}</h1>
            <p className="muted">{b ? `${b.status === 'approved' ? 'Approved' : 'Draft'} · data collected ${day(b.created_at)}` : 'No brief yet'}</p>
          </div>
          <div className="brief-act">
            {canEdit && <Link className="btn" to={`/w/${slug}/setup/brand`}>Edit setup</Link>}
            {canEdit && <button className="btn" onClick={refresh}>Refresh data</button>}
            {b && (
              <details className="dl">
                <summary className="btn">Download</summary>
                <div className="dl-menu">
                  <button onClick={(e) => { e.currentTarget.closest('details').open = false; window.print(); }}>PDF<small>Print or save this page</small></button>
                  <a href={`/api/workspaces/${slug}/brief.pptx`} download>Slides<small>PowerPoint, one slide per finding</small></a>
                  <a href={`/api/workspaces/${slug}/brief.csv`} download>CSV<small>Every finding in a spreadsheet</small></a>
                </div>
              </details>
            )}
            {b && ws.my_role === 'owner' && b.status !== 'approved' && D.findings.length > 0 && <button className="btn btn-ink" onClick={approve}>Approve</button>}
          </div>
        </div>
        {err && <p className="err" role="alert">{err}</p>}
        <nav className="brand-strip" aria-label="Brand pages">
          {ws.brands.map((x) => <Link key={x.slug} to={`/w/${slug}/b/${x.slug}`}><Logo src={x.logo_url} name={x.name} size={22} /><span>{x.name}</span></Link>)}
        </nav>
        {D?.origin && <p className="muted small origin">{D.origin}.</p>}
        {ws.my_role === 'owner' && <Share slug={slug} />}

        {!b && (canEdit
          ? <div className="empty card"><h2>No brief yet</h2><p>Finish setup and start collecting to build the first one.</p><Link className="btn btn-ink" to={`/w/${slug}/setup/review`}>Go to setup</Link></div>
          : <div className="empty card"><h2>Not shared yet</h2><p>The owner hasn’t approved this brief for viewers. It appears here once they do.</p></div>)}

        {D && <>
          <section className="takeaway" aria-label="Summary">
            <span className="tk-l">The answer</span>
            <Editable big value={D.bluf} canEdit={canEdit} label="Summary paragraph"
                      placeholder="One paragraph: what the competitors are doing and where the opening is."
                      onSave={(bluf) => api(`/workspaces/${slug}/brief/bluf`, { method: 'PATCH', body: { bluf } }).then(load)} />
            {canEdit && D.bluf_auto && D.bluf !== D.bluf_auto && <p className="muted small">Generated from the data: {D.bluf_auto}</p>}
          </section>

          <section className="cov" aria-label="Data behind this brief">
            {Object.entries(SRC).filter(([k]) => ws.sources.includes(k)).map(([k, l]) => {
              const n = Object.values(D.counts?.[k] || {}).reduce((a, x) => a + x, 0);
              const st = Object.values(D.coverage?.[k] || {});
              const off = st.length && st.every((x) => x.status === 'skipped');
              return <div key={k} className="kpi"><small>{l}</small><b className="num">{off ? '—' : n.toLocaleString('en-IN')}</b><span className="muted small">{off ? 'Source not connected' : `${Object.keys(D.counts?.[k] || {}).length} of ${ws.brands.length} brands`}</span></div>;
            })}
          </section>

          {visible.length > 1 && (
            <nav className="toc card" aria-label="Findings">
              <ol>{visible.map((f, i) => <li key={f.id}><a href={`#${f.id}`}><span className="num">{String(i + 1).padStart(2, '0')}</span>{f.title}</a></li>)}</ol>
            </nav>
          )}

          {visible.length === 0
            ? <div className="empty card"><h2>Not enough data for findings yet</h2><p>Comparisons need data for at least two brands from the same source. We don’t fill gaps with estimates.</p><Link className="btn" to={`/w/${slug}/building`}>See collection status</Link></div>
            : visible.map((f, i) => <Finding key={f.id} f={f} i={i} brands={brands} slug={slug} canEdit={canEdit} reload={load} />)}

          {D.moves?.length > 0 && (
            <section className="moves">
              <h2 className="sec-h">Recent moves</h2>
              <ol className="feed card">
                {D.moves.map((m) => (
                  <li key={`${m.date}-${m.brand}-${m.text}`}>
                    <time dateTime={m.date} className="num">{day(m.date)}</time>
                    <span className="mv-b"><Logo src={brands[m.brand]?.logo_url} name={brands[m.brand]?.name} size={20} />{brands[m.brand]?.name}</span>
                    <span className="mv-c">{CH[m.ch]}</span>
                    <p>{m.text}</p>
                    {m.url ? <a href={m.url} target="_blank" rel="noopener noreferrer" className="src-link">Open<span className="sr"> source</span></a> : <span />}
                  </li>
                ))}
              </ol>
            </section>
          )}
        </>}
      </main>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { AppBar, Logo, useWorkspace } from './parts.jsx';

const COLS = [['detect_brand', 'Details'], ['collect:meta', 'Meta'], ['collect:google', 'Google'], ['collect:instagram', 'Instagram']];
const LABEL = { queued: 'Waiting', running: 'Collecting', done: 'Done', failed: 'Failed', skipped: 'Not connected' };

function label(j) {
  if (!j) return 'Waiting';
  const r = j.result || {};
  if (j.status === 'queued' && j.error) return `Paused until ${new Date(j.run_after).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}`;
  if (j.status !== 'done') return LABEL[j.status];
  if (j.kind === 'detect_brand') return 'Done';
  if (r.note && !(r.ads || r.creatives || r.posts)) return 'Nothing found';
  if ('ads' in r) return `${r.ads.toLocaleString('en-IN')} ads`;
  if ('creatives' in r) return `${r.creatives.toLocaleString('en-IN')} creatives`;
  if ('posts' in r) return `${r.posts} collab posts`;
  return 'Done';
}

export default function Building() {
  const { slug } = useParams();
  const [ws] = useWorkspace(slug);
  const [p, setP] = useState(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    let t;
    const tick = () => api(`/workspaces/${slug}/progress`).then((d) => {
      setP(d); setErr('');
      if (d.status === 'building') t = setTimeout(tick, 3000);
    }).catch((e) => { setErr(e.message); t = setTimeout(tick, 6000); });
    tick();
    return () => clearTimeout(t);
  }, [slug]);

  if (!ws || !p) return <div className="app"><AppBar /><main className="wrap"><div className="skel" style={{ height: 300 }} /></main></div>;
  const cell = (brand, kind) => p.jobs.find((j) => j.brand === brand && j.kind === kind);
  const cols = COLS.filter(([k]) => k === 'detect_brand' || ws.sources.includes(k.split(':')[1]));
  const total = p.jobs.length;
  const finished = p.jobs.filter((j) => ['done', 'failed', 'skipped'].includes(j.status)).length;
  const skipped = [...new Set(p.jobs.filter((j) => j.status === 'skipped').map((j) => j.error))];

  return (
    <div className="app">
      <AppBar><span className="crumb">{ws.name}</span></AppBar>
      <main className="wrap">
        <h1 className="pg-h">{p.status === 'ready' ? 'Collection finished' : 'Collecting'}</h1>
        <div className="prog" role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={finished} aria-label="Collection progress">
          <span style={{ width: `${total ? (100 * finished) / total : 0}%` }} />
        </div>
        <p className="muted" aria-live="polite">{finished} of {total} steps finished</p>
        {err && <p className="err" role="alert">{err}. Retrying.</p>}

        <div className="card scroll-x">
          <table className="tbl">
            <thead><tr><th scope="col">Brand</th>{cols.map(([k, l]) => <th key={k} scope="col">{l}</th>)}</tr></thead>
            <tbody>
              {ws.brands.map((b) => (
                <tr key={b.slug}>
                  <th scope="row"><span className="rv-b"><Logo src={b.logo_url} name={b.name} size={24} />{b.name}{b.role === 'client' && <small className="muted"> your brand</small>}</span></th>
                  {cols.map(([k]) => { const j = cell(b.slug, k); const s = j?.status || 'queued';
                    const note = s === 'skipped' ? null : j?.error?.split('\n')[0] || j?.result?.note;
                    return <td key={k}><span className={`js js-${s}`}>{label(j)}</span>{note && <small className="js-note">{note}</small>}</td>; })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {skipped.length > 0 && (
          <div className="note">
            <b>Some sources aren’t connected on this server yet</b>
            <ul>{skipped.map((s) => <li key={s}>{s}</li>)}</ul>
            <p>The brief only uses sources that returned data. Nothing is estimated to fill the gap.</p>
          </div>
        )}
        {p.status === 'ready' && <Link className="btn btn-ink btn-lg" to={`/w/${slug}`}>Open the brief</Link>}
      </main>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from './api.js';
import { AppBar } from './parts.jsx';
import { useSession } from './session.jsx';

const STATUS = { draft: 'Setup not finished', building: 'Collecting data', ready: 'Brief ready' };

export default function Workspaces() {
  const { user, refresh } = useSession();
  useEffect(() => { refresh(); }, [refresh]); // statuses change while you're away
  const nav = useNavigate();
  const [name, setName] = useState('');
  const [err, setErr] = useState('');

  async function create(e) {
    e.preventDefault();
    try {
      const ws = await api('/workspaces', { method: 'POST', body: { name } });
      nav(`/w/${ws.slug}/setup/brand`);
    } catch (x) { setErr(x.message); }
  }

  const href = (w) => (w.status === 'draft' ? `/w/${w.slug}/setup/brand` : w.status === 'building' ? `/w/${w.slug}/building` : `/w/${w.slug}`);

  return (
    <div className="app">
      <AppBar />
      <main className="wrap narrow">
        <h1 className="pg-h">Workspaces</h1>
        <p className="muted">One workspace per client: their brand and the competitors you compare it with.</p>
        <form className="card new-ws" onSubmit={create}>
          <label className="fld grow"><span>New workspace</span>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Client name, e.g. GRT Jewellers" required maxLength={80} />
          </label>
          <button className="btn btn-ink" disabled={!name.trim()}>Create</button>
          {err && <p className="err" role="alert">{err}</p>}
        </form>
        {user?.workspaces?.length ? (
          <ul className="ws-list card">
            {user.workspaces.map((w) => (
              <li key={w.slug}><Link to={href(w)}><b>{w.name}</b><span className={`st st-${w.status}`}>{STATUS[w.status]}</span></Link></li>
            ))}
          </ul>
        ) : <p className="empty">No workspaces yet. Create the first one above.</p>}
      </main>
    </div>
  );
}

import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Avatar, Icon } from '../components/ui';
import { useSession } from '../rb/session.jsx';
import { api } from '../rb/api.js';
import { clientsFor } from '../lib/clients';

// The client picker: where /app, "Start free" and "Go to dashboard" land. Pick a client, then work inside it.
const STATUS = { ready: 'Brief ready', building: 'Collecting data', draft: 'Setup not finished', research: 'Research' };

function useBrandsFor(clients) {
  const [byKey, setByKey] = useState({});
  useEffect(() => {
    clients.filter((c) => !c.brands && c.ws).forEach((c) => api(`/workspaces/${c.key}`)
      .then((d) => setByKey((m) => ({ ...m, [c.key]: (d.brands || []).map((b) => ({ name: b.name, slug: b.slug, logo: b.logo_url })) })))
      .catch((e) => console.warn('brands for', c.key, e.message)));
  }, [clients]);
  return byKey;
}

export default function Home() {
  const { user, refresh } = useSession();
  useEffect(() => { refresh(); }, [refresh]); // statuses change while you're away
  const clients = useMemo(() => clientsFor(user), [user]);
  const loaded = useBrandsFor(clients);
  return (
    <>
      <div className="phead"><div><h1>Pick a client</h1><p>Each client has its own brief, brands and research.</p></div></div>
      <div className="picker">
        {clients.map((c) => {
          const brands = c.brands || loaded[c.key] || [];
          return (
            <Link key={c.key} to={c.home} className="pick">
              <div className="pick-h">
                <Avatar src={c.logo} name={c.name} size="sm" />
                <h2>{c.name}</h2>
                <span className={`pick-st ${c.status}`}>{STATUS[c.status]}</span>
              </div>
              {c.blurb && <p>{c.blurb}</p>}
              {brands.length > 0 && (
                <div className="pick-logos">
                  {brands.slice(0, 7).map((b) => <Avatar key={b.slug} src={b.logo} name={b.name} size="sm" />)}
                  <small>{brands.length} brands</small>
                </div>
              )}
            </Link>
          );
        })}
        <Link to="/new" className="pick new"><Icon n="plus" /><b>New client</b><span>Brand, competitors, regions. About five minutes.</span></Link>
      </div>
    </>
  );
}

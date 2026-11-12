import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { ADS_VIEWS, REG_VIEWS } from '../lib/nav';
import { clientsFor, clientKeyFor } from '../lib/clients';
import { useJSON, slug } from '../lib/data';
import { Icon, Avatar, useKey } from './ui';
import Tips from './Tips';
import { useSession } from '../rb/session.jsx';
import { api } from '../rb/api.js';

function useTheme() {
  const [t, setT] = useState(() => { try { return localStorage.getItem('theme') || 'light'; } catch { return 'light'; } });
  useEffect(() => { document.documentElement.dataset.theme = t; try { localStorage.setItem('theme', t); } catch { /* private mode */ } }, [t]);
  return [t, () => setT((x) => (x === 'dark' ? 'light' : 'dark'))];
}

function BrandLink({ to, name, logo, n, end, plain = false }) {
  return (
    <li><NavLink to={to} end={end} className={({ isActive }) => (isActive ? 'on' : '')}>
      {plain ? <span className="ph dot" aria-hidden="true" /> : logo ? <img src={logo} alt="" /> : <span className="ph" aria-hidden="true">{(name || '?').replace(/[^\p{L}\p{N} ]/gu, '').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase()}</span>}<span>{name}</span>{n != null && <span className="n">{n}</span>}
    </NavLink></li>
  );
}

function useClientBrands(client) {
  // Workspaces without a research set list their brands from the API.
  const [brands, setBrands] = useState(null);
  const key = client?.key; const need = client && !client.brands && client.ws?.status === 'ready';
  useEffect(() => {
    setBrands(null);
    if (!need) return;
    let live = true;
    api(`/workspaces/${key}`).then((d) => live && setBrands((d.brands || []).map((b) => ({ name: b.name, slug: b.slug, logo: b.logo_url, to: `/w/${key}/b/${b.slug}` }))))
      .catch((e) => console.warn('brands for', key, e.message));
    return () => { live = false; };
  }, [key, need]);
  return client?.brands || brands || [];
}

function ClientSwitcher({ clients, current }) {
  const [open, setOpen] = useState(false);
  const box = useRef();
  useEffect(() => {
    if (!open) return undefined;
    const off = (e) => { if (!box.current?.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', off);
    return () => document.removeEventListener('mousedown', off);
  }, [open]);
  useKey('Escape', useCallback(() => setOpen(false), []));
  return (
    <div className="csw" ref={box}>
      <button className="csw-btn" onClick={() => setOpen((x) => !x)} aria-expanded={open} aria-haspopup="menu">
        {current ? <Avatar src={current.logo} name={current.name} size="xs" /> : <Icon n="grid" size={16} />}
        <span>{current ? current.name : 'Pick a client'}</span><Icon n="chev" size={14} />
      </button>
      {open && (
        <div className="csw-menu" role="menu">
          {clients.map((c) => (
            <Link key={c.key} role="menuitem" to={c.home} className={c.key === current?.key ? 'on' : ''} onClick={() => setOpen(false)}>
              <Avatar src={c.logo} name={c.name} size="xs" /><span>{c.name}</span>
            </Link>
          ))}
          <hr />
          <Link role="menuitem" to="/app" onClick={() => setOpen(false)}><Icon n="grid" size={16} /><span>All clients</span></Link>
          <Link role="menuitem" to="/new" onClick={() => setOpen(false)}><Icon n="plus" size={16} /><span>New client</span></Link>
        </div>
      )}
    </div>
  );
}

function PageLink({ to, label, icon, end = true }) {
  return <NavLink to={to} end={end} className={({ isActive }) => `navhead${isActive ? ' on' : ''}`}><Icon n={icon} />{label}</NavLink>;
}

export default function Shell() {
  const loc = useLocation();
  const [theme, toggle] = useTheme();
  const [menu, setMenu] = useState(false);
  const [cmd, setCmd] = useState(false);
  const { data: saved } = useJSON('lookups/index.json');
  const lookups = (saved || []).map((i) => ({ name: i.brand, slug: slug(i.brand), logo: i.logo ? `/lookups/${i.logo}` : null, n: i.creators }));
  const { user, setUser } = useSession();
  const navTo = useNavigate();
  const clients = useMemo(() => clientsFor(user), [user]);
  const fromPath = clientKeyFor(loc.pathname);
  const [lastKey, setLastKey] = useState(() => { try { return localStorage.getItem('client'); } catch { return null; } });
  useEffect(() => { if (fromPath) { setLastKey(fromPath); try { localStorage.setItem('client', fromPath); } catch { /* private mode */ } } }, [fromPath]);
  const onPicker = loc.pathname === '/app' || loc.pathname === '/new';
  const current = onPicker ? null : clients.find((c) => c.key === (fromPath || lastKey)) || null;
  const brands = useClientBrands(current);
  // Creator lookups saved for this client's brands (lookup names vary: "Bhima Gold", "Lalithaa"…), matched on the first word.
  const first = (n) => slug(n).split('-')[0].replace(/a+$/, '');
  const mine = lookups.filter((l) => brands.some((b) => first(b.name) === first(l.name)));
  async function signOut() { try { await api('/auth/logout', { method: 'POST' }); } finally { setUser(null); navTo('/login'); } }
  useEffect(() => { setMenu(false); window.scrollTo(0, 0); }, [loc.pathname]);
  useKey('k', useCallback((e) => { if (e.metaKey || e.ctrlKey) { e.preventDefault(); setCmd(true); } }, []));
  useKey('/', useCallback((e) => { if (!/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName)) { e.preventDefault(); setCmd(true); } }, []));

  return (
    <div className="shell">
      {menu && <div className="scrim" onClick={() => setMenu(false)} />}
      <aside className={`side${menu ? ' open' : ''}`} aria-label="Main navigation">
        <a href="/" className="brandmark" title="Back to the home page"><b>Schbang<i>×</i>Creator Ads</b><span /></a>
        <ClientSwitcher clients={clients} current={current} />
        {current ? (
          <>
            <div className="navsec">{current.pages.map(([to, l, ic]) => <PageLink key={to} to={to} label={l} icon={ic} />)}</div>
            {brands.length > 0 && (
              <div className="navsec">
                <div className="navlabel">Brands <span>{brands.length}</span></div>
                <ul className="navlist">{brands.map((b) => <BrandLink key={b.slug} to={b.to} name={b.name} logo={b.logo} />)}</ul>
              </div>
            )}
            {mine.length > 0 && (
              <div className="navsec">
                <div className="navlabel">Creators <span>{mine.length}</span></div>
                <ul className="navlist">{mine.map((b) => <BrandLink key={b.slug} to={`/lookup/${b.slug}`} name={b.name} logo={b.logo} n={b.n} />)}</ul>
              </div>
            )}
          </>
        ) : (
          <div className="navsec"><PageLink to="/app" label="All clients" icon="grid" /></div>
        )}
        <div className="navsec">
          <div className="navlabel">Tools</div>
          <PageLink to="/lookup" label="Creator lookup" icon="users" end={false} />
          <PageLink to="/new" label="New client" icon="plus" />
        </div>
        <div className="grow" />
        <div className="sidefoot">
          <button className="iconbtn" onClick={toggle} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}><Icon n={theme === 'dark' ? 'sun' : 'moon'} /></button>
          <button className="signout" onClick={signOut} title={user?.email}>Sign out</button>
        </div>
      </aside>
      <div className="main">
        <header className="top">
          <button className="iconbtn menu-btn" onClick={() => setMenu(true)} aria-label="Open navigation"><Icon n="menu" /></button>
          <Crumbs path={loc.pathname} current={current} brands={brands} lookups={lookups} />
          <div className="sp" />
          <button className="kbtn" onClick={() => setCmd(true)}><Icon n="search" /><span>Jump to a brand…</span><kbd>⌘K</kbd></button>
        </header>
        <main className="page"><Outlet /></main>
      </div>
      {cmd && <CommandK onClose={() => setCmd(false)} lookups={lookups} clients={clients} />}
      <Tips />
    </div>
  );
}

function Crumbs({ path, current, brands, lookups }) {
  const [, s, b, v] = path.split('/');
  let parts = [['/app', 'All clients']];
  if (s === 'lookup') parts.push(['/lookup', 'Creator lookup'], b && [null, lookups.find((x) => x.slug === b)?.name || b]);
  else if (s === 'new') parts.push([null, 'New client']);
  else if (current) {
    parts.push([current.home, current.name]);
    const page = current.pages.find(([to]) => to === path)?.[1];
    const brand = brands.find((x) => path.startsWith(x.to))
      || (s === 'w' && v === 'b' && { name: decodeURIComponent(path.split('/')[4] || '') });
    const view = (s === 'ads' ? ADS_VIEWS : s === 'regional' ? REG_VIEWS : []).find(([k]) => k === (s === 'w' ? null : v))?.[1];
    if (page && path !== current.home) parts.push([null, page]);
    if (brand) parts.push([view ? brand.to : null, brand.name]);
    if (view) parts.push([null, view]);
  }
  parts = parts.filter(Boolean);
  return (
    <nav className="crumbs" aria-label="Breadcrumb">
      {parts.map(([to, l], i) => (
        <span key={i} style={{ display: 'contents' }}>
          {i > 0 && <Icon n="chev" />}
          {i === parts.length - 1 || !to ? <b>{l}</b> : <Link to={to}>{l}</Link>}
        </span>
      ))}
    </nav>
  );
}

function CommandK({ onClose, lookups, clients = [] }) {
  const nav = useNavigate();
  const [q, setQ] = useState('');
  const [i, setI] = useState(0);
  const inp = useRef();
  useEffect(() => inp.current?.focus(), []);
  const items = useMemo(() => {
    const all = [
      ...clients.map((c) => ({ grp: 'Clients', label: c.name, to: c.home, logo: c.logo, name: c.name })),
      ...clients.flatMap((c) => c.pages.map(([to, l]) => ({ grp: c.name, label: l, to }))),
      ...clients.flatMap((c) => (c.brands || []).flatMap((b) => (b.to.startsWith('/ads/') ? ADS_VIEWS.map(([k, l]) => ({ grp: c.name, label: `${b.name} · ${l}`, to: `${b.to}/${k}`, logo: b.logo, name: b.name }))
        : [{ grp: c.name, label: `${b.name} · Strategy`, to: `${b.to}/strategy`, logo: b.logo, name: b.name }]))),
      ...lookups.map((b) => ({ grp: 'Creator lookup', label: b.name, to: `/lookup/${b.slug}`, logo: b.logo, name: b.name, hint: `${b.n} creators` })),
      { grp: 'Creator lookup', label: 'Look up a new brand', to: '/lookup' },
      { grp: 'Clients', label: 'New client', to: '/new' },
    ];
    const t = q.trim().toLowerCase();
    return t ? all.filter((x) => `${x.label} ${x.grp}`.toLowerCase().includes(t)) : all;
  }, [q, lookups, clients]);
  const go = (x) => { if (x) { nav(x.to); onClose(); } };
  useKey('Escape', onClose);
  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setI((n) => Math.min(items.length - 1, n + 1)); }
    if (e.key === 'ArrowUp') { e.preventDefault(); setI((n) => Math.max(0, n - 1)); }
    if (e.key === 'Enter') go(items[i]);
  };
  let last = null;
  return (
    <>
      <div className="scrim" style={{ zIndex: 70 }} onClick={onClose} />
      <div className="cmdk" role="dialog" aria-label="Jump to a brand">
        <input ref={inp} value={q} onChange={(e) => { setQ(e.target.value); setI(0); }} onKeyDown={onKey} placeholder="Search brands, views and tools…" />
        <ul>
          {items.length ? items.map((x, k) => {
            const head = x.grp !== last ? <li key={`g${k}`} className="grp" aria-hidden>{(last = x.grp)}</li> : null;
            return [head, (
              <li key={x.to} className={k === i ? 'on' : ''} onMouseEnter={() => setI(k)} onClick={() => go(x)}>
                {x.name ? <Avatar src={x.logo} name={x.name} size="xs" /> : <Icon n="search" size={16} />}{x.label}{x.hint && <small>{x.hint}</small>}
              </li>
            )];
          }) : <li className="grp">No matches</li>}
        </ul>
      </div>
    </>
  );
}

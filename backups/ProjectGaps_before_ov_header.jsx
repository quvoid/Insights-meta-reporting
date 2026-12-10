import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import { createPortal } from 'react-dom';
import { getJSON, dlong } from '../../lib/data';
import { PROJECTS, topicVal } from '../../lib/projects';
import { Avatar } from '../../components/ui';
import './project.css';
import './pink.css';

// "<Client> vs competitors" for a research project (/p/<slug>/gaps). Same rules as GRT's /gaps: one period (1 April to the
// scan) on every tab, the six topics everywhere, every number opens the exact ads or posts in the library (and they add up),
// competitors compared as the average of the brands (each counted once, 5+ items), never "<Client> doesn't do X".

const F = (n) => (n || 0).toLocaleString('en-IN');
const per = (n, t) => (t ? Math.round((100 * n) / t) : 0);
const MONTHS = ['2026-04', '2026-05', '2026-06', '2026-07', '2026-08', '2026-09', '2026-10', '2026-11'];
const mname = (m) => new Date(`${m}-01`).toLocaleString('en-IN', { month: 'short' });
const FEST = [['Diwali', /\b(diwali|deepavali|dhanteras)\b/i], ['Navratri', /\bnavratri|garba\b/i], ['Karwa Chauth', /\bkarwa ?chauth\b/i], ['Wedding / bridal', /\b(wedding|bridal|bride|trousseau|honeymoon)\b/i], ['Festive (general)', /\bfestive|festival\b/i], ['Party / date night', /\b(party|date night)\b/i]];
let BASE = ''; // the project's media folder, set when the page renders
const words = (x) => `${x.head || ''} ${x.cap || ''} ${x.said || ''} ${x.printed || ''}`;
// The three ways to read a tab. bp = each brand's own Instagram (GRT's "Instagram posts"); ig = creator posts made with the brand.
export const MODES = {
  meta: { l: 'Meta ads', logo: 'meta', u: 'ads', noun: 'Meta ads', note: 'Every Meta ad live at the scan, started since 1 April or still running.' },
  bp: { l: 'Brand Instagram', logo: 'ig', u: 'posts', noun: 'Instagram posts', note: 'Every post on the brands’ own Instagram accounts since 1 April, with views, likes and comments, and whether a reel’s views were far above the brand’s usual.' },
  ig: { l: 'Creator posts', logo: 'ig', u: 'posts', noun: 'creator posts', note: 'Every creator post made with the brand since 1 April (co-authored or paid partnership).' },
};

export const hasAsset = (x) => !!x.media?.img;
// Creator List data (creator_list.json): the same rule, branded posts without a saved picture are left out; a creator left with
// none drops out, and the "why" line is dropped where it may have read a hidden post.
export const keepShown = (cl) => cl && { ...cl, creators: cl.creators.map((c) => {
  const b = c.branded.filter((p) => p.m);
  return b.length === c.branded.length ? c : { ...c, branded: b, brands: [...new Set(b.map((p) => p.brand))].sort(), why: undefined };
}).filter((c) => c.branded.length) };

export function useProject() {
  const { slug } = useParams();
  const P = PROJECTS[slug];
  const [d, setD] = useState(null), [err, setErr] = useState('');
  useEffect(() => { if (P) Promise.all([getJSON(P.file), getJSON(P.file.replace('gaps.json', 'dupes.json')).catch(() => ({}))]).then(([g, dp]) => { DUP = dp; setD(g); }).catch((e) => setErr(e.message)); }, [P]);
  // the project's own accent (Enamor = pink); pink.css holds the overrides, scoped to this body class
  useEffect(() => { if (P?.theme !== 'pink') return undefined; document.body.classList.add('pj-pink'); return () => document.body.classList.remove('pj-pink'); }, [P]);
  const out = useMemo(() => {
    if (!d) return null;
    const names = Object.fromEntries(d.brands.map((b) => [b.slug, b.name]));
    const logo = (s) => { const b = d.brands.find((o) => o.slug === s); return b ? `${P.base}/${b.logo}` : null; };
    // Only items we hold a picture or video for are shown or counted anywhere (the user's call, 1 Dec 2026). The rest stay in
    // gaps.json (and the backend) untouched; they are just left out of the UI and of every number.
    // One creative counts once everywhere (the user's call, 1 Dec 2026): Meta versions of one ad, and a script posted again with the
    // same words, fold into one row. The one kept is the longest live / most played; x.rep = how many copies, x.repIds = all of them.
    const groups = new Map();
    d.items.filter(hasAsset).forEach((x) => { const k = `${x.src}|${ckey(x)}`; groups.set(k, [...(groups.get(k) || []), x]); });
    const rank = (x) => (x.live ? 1e9 : 0) + (x.days || 0) * 1e3 + (x.views || 0) / 1e3 + (x.likes || 0) / 1e5;
    const items = [...groups.values()].map((g) => { const b = g.reduce((p, q) => (rank(q) > rank(p) ? q : p)); return { ...b, brand: names[b.s], rep: g.length, repIds: g.map((o) => o.id) }; });
    return { ...d, names, logo, meta: items.filter((x) => x.src === 'meta' && (x.d >= d.from || x.live)), ig: items.filter((x) => x.src === 'ig' && x.d >= d.from), bp: items.filter((x) => x.src === 'bp' && x.d >= d.from) };
  }, [d, P]);
  return { P, D: out, err };
}

export default function ProjectGaps({ only }) {
  const { P, D, err } = useProject();
  const [tab, setTab] = useState(() => only || new URLSearchParams(location.search).get('c') || 'overview');
  const [mode, setMode] = useState('meta');
  const [lib, setLib] = useState(only ? { srcs: Object.keys(MODES) } : { src: 'meta' });
  const [open, setOpen] = useState(null);
  if (!P) return <div className="empty"><b>No such project</b></div>;
  if (err) return <div className="empty"><b>Couldn’t load the research data</b>{err}</div>;
  if (!D) return <div className="skel" style={{ height: 480 }} aria-busy="true" />;
  BASE = P.base;
  const pick = (id) => { setTab(id); const u = new URL(location.href); u.searchParams.set('c', id); history.replaceState(null, '', u); };
  const openLib = (f) => { setLib({ src: mode, ...f }); pick('library'); scrollTo(0, 0); };
  const ctx = { P, D, C: P.name, client: P.client, names: D.names, logo: D.logo, onOpen: setOpen, openLib, mode, setMode };
  const TABS = [['overview', 'Overview'], ...P.sections.map((s) => [s.id, s.title]), ['festive', 'Festive and occasions'], ['new', 'New opportunities'], ['hooks', 'Ads by hook'], ['stages', 'Hook by stage'], ['scripts', 'Scripts by cohort'], ['library', 'Asset library']];
  return (
    <div className="gp pj">
      {only ? <header className="gp-hero"><small className="eyebrow"><Avatar src={D.logo(P.client)} name={P.name} size="xs" />{P.name} · 1 April 2026 to {dlong(D.scan)}</small><h1>Asset library</h1><p>Every Meta ad, brand Instagram post and creator post in the {P.name} study, with its words. Filter by brand, theme, hook or stage.</p></header> : <header className="gp-hero">
        <small className="eyebrow"><Avatar src={D.logo(P.client)} name={P.name} size="xs" />{P.name} · 1 April 2026 to {dlong(D.scan)} · Meta ads, the brands’ own Instagram and creator posts</small>
        <h1>What {P.name} does, against each set of competitors</h1>
        <p>This financial year so far (April to the latest scan). The same topics on every tab: the main message, the call to action, the faces, brand ad or store ad, the language, and creators. Every number opens the ads behind it.</p>
        <nav className="gp-toc" role="tablist" aria-label="Tabs">{TABS.map(([id, t], i) => <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'on' : ''} onClick={() => pick(id)}><b>{i}</b>{t}</button>)}</nav>
      </header>}
      {tab === 'overview' && <Overview {...ctx} />}
      {P.sections.filter((s) => s.id === tab).map((sec, i) => <Section key={sec.id} n={i + 1} sec={sec} {...ctx} />)}
      {tab === 'festive' && <Festive n={P.sections.length + 1} {...ctx} />}
      {tab === 'new' && <Opportunities n={P.sections.length + 2} {...ctx} />}
      {tab === 'hooks' && <HookReading n={P.sections.length + 3} {...ctx} />}
      {tab === 'stages' && <HookStages n={P.sections.length + 4} {...ctx} />}
      {tab === 'scripts' && <ScriptCohorts n={P.sections.length + 5} {...ctx} />}
      {tab === 'library' && <Library n={P.sections.length + 6} bare={!!only} f={lib} setF={setLib} {...ctx} />}
      {open && <Panel x={open} P={P} logo={D.logo} onClose={() => setOpen(null)} />}
    </div>
  );
}

// ---------- the numbers ----------
function pools(D, mode) { return D[mode] || D.meta; }
function compare(D, P, mode, brands) {
  const pool = pools(D, mode), MS = P[mode];
  const of = (s) => pool.filter((x) => x.s === s);
  const used = brands.filter((s) => of(s).length >= 5), thin = brands.filter((s) => of(s).length < 5);
  const me = of(P.client);
  const KEYS = (P.keys && P.keys[mode]) || Object.keys(MS);
  const rows = KEYS.filter((k) => MS[k]).map((k) => [k, MS[k]]).map(([k, m]) => {
    const vals = used.map((s) => { const xs = of(s), n = xs.filter(m.f).length; return { s, n, t: xs.length, v: per(n, xs.length) }; });
    const avg = vals.length ? Math.round(vals.reduce((a, b) => a + b.v, 0) / vals.length) : 0;
    const mn = me.filter(m.f).length, mv = per(mn, me.length);
    return { k, ...m, vals, avg, me: { n: mn, t: me.length, v: mv }, d: mv - avg, lead: [...vals].sort((a, b) => b.v - a.v)[0] };
  }).filter((r) => r.avg >= 1 || r.me.v >= 1);
  return { used, thin, rows, me, gaps: rows.filter((r) => r.d <= -8 || (r.avg >= 10 && r.me.v <= 0.7 * r.avg)).sort((a, b) => a.d - b.d).slice(0, 4), wins: rows.filter((r) => r.d >= 8).sort((a, b) => b.d - a.d).slice(0, 3) };
}
const okMedia = (x) => x.media?.img;
function proofs(pool, brands, f, n = 3) {
  const out = [], seen = new Set();
  const xs = pool.filter((x) => brands.includes(x.s) && f(x) && okMedia(x)).sort((a, b) => (b.views || 0) - (a.views || 0) || (b.media.vid || 0) - (a.media.vid || 0) || (b.days || 0) - (a.days || 0));
  for (const x of xs) { if (seen.has(x.s) && out.length < brands.length) continue; if (out.some((o) => o.grp && o.grp === x.grp)) continue; out.push(x); seen.add(x.s); if (out.length >= n) break; }
  return out;
}
const mine = (pool, client, f, n = 3) => pool.filter((x) => x.s === client && f(x) && okMedia(x)).sort((a, b) => b.d.localeCompare(a.d)).filter((x, i, a) => !x.grp || a.findIndex((o) => o.grp === x.grp) === i).slice(0, n);

// ---------- Overview ----------
function Overview({ P, D, names, logo, openLib, client }) {
  const sets = [{ id: 'me', title: P.name, brands: [client] }, ...P.sections];
  const creators = (s) => new Set(D.ig.filter((x) => x.s === s).map((x) => x.creator)).size;
  const cols = [
    // every Meta ad here was live at the scan; formats as the Ad Library labels them, one column each (they add up to the first column)
    ['Live on Meta ads', 'meta', null], ['Videos', 'meta', null, (x) => x.k === 'Video'], ['Images', 'meta', null, (x) => x.k === 'Image'],
    ['Carousels', 'meta', null, (x) => x.k === 'Carousel'], ['Catalogue ads', 'meta', null, (x) => x.k === 'Catalogue'], ['Dynamic creative', 'meta', null, (x) => x.k === 'Dynamic creative'],
    ['Ads with creators', 'meta', 'creator'], ['With an offer', 'meta', 'offer'], ['Star named', 'meta', 'star'],
    ['Own Instagram posts', 'bp', null], ['Reels far above usual', 'bp', 'boost'],
    ['Creator posts', 'ig', null],
  ];
  const rowsOf = (s, src, m, fn) => D[src].filter((x) => x.s === s && (!m || P[src][m].f(x)) && (!fn || fn(x)));
  const cnt = (s, src, m, fn) => rowsOf(s, src, m, fn).length;
  const partners = (s) => new Set(D.meta.filter((x) => x.s === s && P.meta.creator.f(x)).map((x) => x.creator).filter(Boolean)).size;
  const top = (s) => { const c = {}; D.meta.filter((x) => x.s === s).forEach((x) => { c[x.T.msg] = (c[x.T.msg] || 0) + 1; }); return Object.entries(c).sort((a, b) => b[1] - a[1])[0]; };
  const tot = D.meta.length, totIg = D.ig.length, totBp = D.bp.length;
  return (
    <section className="gp-sec">
      <div className="gp-sec-h"><span className="gp-n">0</span><div><h2>The category at a glance</h2><p>{F(tot)} ads live on Meta, {F(totBp)} posts on the brands’ own Instagram and {F(totIg)} creator posts from {D.brands.length} brands since 1 April 2026. Counts of ads and posts, never spend: nobody’s spend is public. Tap any number for the ads behind it.</p></div></div>
      <div className="scroll-x"><table className="pj-ov">
        <thead><tr><th>Brand</th>{cols.map(([l]) => <th key={l}>{l}</th>)}<th>Creators worked with</th><th>Main message</th></tr></thead>
        {sets.map((set) => (
          <tbody key={set.id}>
            <tr className="pj-ov-g"><th colSpan={cols.length + 3}>{set.id === 'me' ? 'The client' : set.title}</th></tr>
            {set.brands.map((s) => { const t = top(s); return (
              <tr key={s} className={s === client ? 'me' : ''}>
                <th><span className="ov-b"><Avatar src={logo(s)} name={names[s]} size="xs" />{names[s]}</span></th>
                {cols.map(([l, src, m, fn]) => { const n = cnt(s, src, m, fn), k = m === 'creator' ? partners(s) : 0; return <td key={l}>{n ? <><button type="button" className="pj-num" onClick={() => openLib(fn ? { src, s, ids: rowsOf(s, src, m, fn).map((x) => x.id), label: `${l.toLowerCase()} of ${names[s]}` } : { src, s, m: m || '' })}>{F(n)}</button>{k > 0 && <small className="pj-sub">{F(k)} {k === 1 ? 'creator' : 'creators'}</small>}</> : <span className="z">–</span>}</td>; })}
                <td>{creators(s) || <span className="z">–</span>}</td>
                <td>{t ? <button type="button" className="pj-num sub" onClick={() => openLib({ src: 'meta', s, tk: 'msg', tv: t[0] })}>{t[0]} · {F(t[1])}</button> : '–'}</td>
              </tr>); })}
          </tbody>
        ))}
      </table></div>
      <p className="gp-fine">Formats are the Ad Library’s own labels, one per ad, so Videos + Images + Carousels + Catalogue ads + Dynamic creative = Live on Meta ads. “Ads with creators” = paid creator partnership ads in the Ad Library (run with a creator’s account), with the number of different creators under it. Each creative is counted once. Amante had no live Meta ads at the scan (23 Nov 2026), so it shows on Instagram only. The Meta Ad Library lists ads live at the scan, so every ad here was running on that day. “Own Instagram posts” are every post on the brand’s account; “far above usual” = a reel with 3× the brand’s typical views (brands with 10+ reels), a sign of paid reach, never proof. “Creator posts” are posts creators made with the brand (co-authored or paid partnership).</p>
    </section>
  );
}

// ---------- a competitor set ----------
function Section({ n, sec, P, D, C, client, names, logo, onOpen, openLib, mode, setMode }) {
  const A = compare(D, P, mode, sec.brands);
  const pool = pools(D, mode), unit = MODES[mode].u, bs = [client, ...sec.brands];
  return (
    <section className="gp-sec">
      <div className="gp-sec-h">
        <span className="gp-n">{n}</span>
        <div><h2>{C} vs {sec.title.replace(/^\w+/, (w) => (w === w.toUpperCase() ? w : w.toLowerCase()))}</h2><p>{sec.lead}</p></div>
        <div className="gp-logos">{sec.brands.map((s) => <span key={s} title={names[s]}><Avatar src={logo(s)} name={names[s]} size="sm" /></span>)}</div>
      </div>
      <div className="gp-mode" role="tablist" aria-label="Read this tab from">
        <span>Read this tab from</span>
        {Object.entries(MODES).map(([k, o]) => <button key={k} type="button" role="tab" aria-selected={mode === k} className={mode === k ? 'on' : ''} onClick={() => setMode(k)}><i className={`logo ${o.logo}`} />{o.l}</button>)}
        <small>{MODES[mode].note}</small>
      </div>
      <Kpis brands={A.used} client={client} names={names} logo={logo} D={D} C={C} />
      {A.me.length < 5 ? <p className="gp-none">We found fewer than 5 {C} {unit} since April here, too few to compare.</p> : <>
        <Verdict A={A} C={C} names={names} />
        <CompareTable A={A} C={C} names={names} logo={logo} client={client} unit={unit} open={(s0, k) => openLib({ src: mode, s: s0, m: k })} />
        <ShortCards brands={bs} D={D} mode={mode} names={names} logo={logo} client={client} C={C} />
      </>}
      <TopicTables brands={bs} pool={pool} P={P} names={names} logo={logo} client={client} unit={unit} mode={mode} openLib={openLib} />
      {A.me.length >= 5 && A.gaps.map((g) => (
        <article key={g.k} className="gp-gap">
          <div className="gp-gap-t"><span className="gp-tag">Gap</span><h3>{g.q}: these brands do it more</h3>
            <GapStat g={g} C={C} names={names} unit={unit} say={P.say?.[g.k]} open={(s0) => openLib({ src: mode, s: s0, m: g.k })} client={client} /></div>
          <div className="gp-sides">
            <Proof items={proofs(pool, A.used, g.f)} label="Them · since April" onOpen={onOpen} logo={logo} />
            {mine(pool, client, g.f).length ? <Proof items={mine(pool, client, g.f)} label={`${C} · its newest ${unit} that do this`} onOpen={onOpen} logo={logo} me />
              : <div className="gp-proof empty me"><b>{C}</b>: we didn’t find an example in its {MODES[mode].noun} since 1 April.</div>}
          </div>
        </article>
      ))}
      {A.me.length >= 5 && !A.gaps.length && <p className="gp-none">No clear gap against this set: {C} is level or ahead on every measure above.</p>}
      {sec.id === P.sections[P.sections.length - 1].id && P.sections.length > 1 && <SetVsSet P={P} D={D} C={C} client={client} names={names} mode={mode} openLib={openLib} />}
      {A.thin.length > 0 && <p className="gp-fine">{A.thin.map((s) => names[s]).join(', ')}: fewer than 5 {MODES[mode].noun} since April, so left out of the typical brand.</p>}
    </section>
  );
}

// ---------- GRT's tab blocks, same markup and classes (Gaps.jsx: Kpis, Verdict, CompareTable, GapStat; Topics.jsx: ShortByTopic) ----------
const big = (n) => (n >= 1e7 ? `${(n / 1e7).toFixed(1)} cr` : n >= 1e5 ? `${(n / 1e5).toFixed(1)} L` : F(n));
function Kpis({ brands, client, names, D }) {
  const all = [client, ...brands.filter((s) => s !== client)];
  const T = [
    ['Meta ads', (s) => D.meta.filter((x) => x.s === s).length],
    ['Instagram posts', (s) => D.bp.filter((x) => x.s === s).length],
    ['Reel views', (s) => D.bp.filter((x) => x.s === s && x.k === 'Reel' && !x.paid).reduce((a, x) => a + (x.views || 0), 0)],
  ];
  return (
    <div className="kp">{T.map(([t, fn]) => {
      const v = all.map((s) => ({ s, n: fn(s) })).sort((a, b) => b.n - a.n), me = v.find((x) => x.s === client), rk = v.indexOf(me) + 1, lead = v.find((x) => x.s !== client);
      return (
        <div key={t} className="kp-t">
          <span>{t}</span>
          <b>{big(me.n)}</b>
          <small><em className={rk === 1 ? 'up' : ''}>#{rk} of {v.length}</em>{lead && rk !== 1 ? ` · ${names[lead.s]} ${big(lead.n)}` : rk === 1 ? ' · the most in this set' : ''}</small>
        </div>
      );
    })}</div>
  );
}
const behind = (r) => r.d <= -8 || (r.avg >= 10 && r.me.v <= 0.7 * r.avg);
function Verdict({ A, C, names }) {
  const g = A.gaps.length, w = A.wins[0], n = A.rows.filter(behind).length;
  return (
    <p className="gp-verdict">
      {g ? <>{C} trails on <b>{n} of {A.rows.length}</b> things these brands do{A.gaps[0] && <>, most of all <b>{A.gaps[0].q.toLowerCase()}</b></>}.</> : <>{C} holds its own against this set.</>}
      {w && <> It leads on <b>{w.q.toLowerCase()}</b> ({w.me.n} of its {w.me.t}).</>}
      <small> Compared with {A.used.map((s) => names[s]).join(', ')}.</small>
    </p>
  );
}
function CompareTable({ A, C, names, logo, client, unit, open }) {
  const brands = [{ s: client, t: A.me.length }, ...(A.rows[0]?.vals || []).map((v) => ({ s: v.s, t: v.t })).sort((a, b) => b.t - a.t)];
  const val = (r, s) => (s === client ? r.me.n : r.vals.find((v) => v.s === s)?.n || 0);
  const tot = (s) => brands.find((b) => b.s === s).t || 1;
  return (
    <div className="ct">
      <div className="scroll-x"><table>
        <thead><tr>
          <th className="ct-b">Brand<small>{unit} since April</small></th>
          {A.rows.map((r) => { const ord = brands.map((b) => ({ s: b.s, n: val(r, b.s) / tot(b.s) })).sort((a, b) => b.n - a.n); const rk = ord.findIndex((o) => o.s === client) + 1; const tone = behind(r) ? 'behind' : r.d >= 8 ? 'ahead' : '';
            return <th key={r.k} title={r.unit}><span>{r.q}</span><em className={tone}>{C} #{rk} of {ord.length}</em></th>; })}
        </tr></thead>
        <tbody>{brands.map((b) => (
          <tr key={b.s} className={b.s === client ? 'me' : ''}>
            <th className="ct-b"><span className="ov-b"><Avatar src={logo(b.s)} name={names[b.s]} size="xs" />{names[b.s]}</span><small>{F(b.t)}</small></th>
            {A.rows.map((r) => { const n = val(r, b.s), mx = Math.max(...brands.map((x) => val(r, x.s) / tot(x.s))); return (
              <td key={r.k} style={{ '--a': n ? 0.06 + (0.55 * n) / tot(b.s) : 0 }} className={n && n / tot(b.s) === mx ? 'ct-lead' : ''}>
                {n ? <button type="button" onClick={() => open(b.s, r.k)} title={`${names[b.s]}: ${n} of ${b.t} ${unit} · ${r.q.toLowerCase()} · tap to see them`}>{F(n)}</button> : <span className="z">0</span>}
              </td>); })}
          </tr>
        ))}</tbody>
      </table></div>
      <dl className="ct-def">{A.rows.map((r) => <div key={r.k}><dt>{r.q}</dt><dd>{r.unit}</dd></div>)}</dl>
      <p className="gp-fine">Read across a row to see one brand; read down a column to compare. Bold = the brand that does it most for its size. Darker = a bigger part of that brand’s own {unit}. Tap a number to see those {unit}.</p>
    </div>
  );
}
function GapStat({ g, C, names, unit, say, open, client }) {
  const phrase = say?.[0] || g.q.toLowerCase(), L = g.lead;
  return (
    <div className="gs">
      <p className="gs-line">{g.me.n ? 'Only ' : ''}<b>{F(g.me.n)}</b> of {C}’s {F(g.me.t)} {unit} {phrase}.{L ? <> {names[L.s]}: <b>{F(L.n)}</b> of {F(L.t)}.</> : null}</p>
      <div className="gs-vs">
        <button type="button" className="me" onClick={() => open(client)}><small>{C}</small><b>{F(g.me.n)}</b><span>of {F(g.me.t)} {unit} · see them</span></button>
        {L && <button type="button" onClick={() => open(L.s)}><small>{names[L.s]}</small><b>{F(L.n)}</b><span>of {F(L.t)} {unit} · see them</span></button>}
      </div>
      {say?.[1] && <div className="gs-do"><h4>What to do</h4><ol>{say[1].map((t) => <li key={t}>{t}</li>)}</ol></div>}
    </div>
  );
}
// "In short" cards (GRT's ShortByTopic), the lingerie versions of its questions.
function ShortCards({ brands, D, mode, names, logo, client, C }) {
  const pool = pools(D, mode), u = MODES[mode].u;
  const per = (f) => brands.map((s) => { const xs = pool.filter((x) => x.s === s); return { s, n: xs.filter(f).length, t: xs.length }; }).filter((r) => r.t);
  const lead = (rs) => rs.filter((r) => r.s !== client && r.t >= 5).sort((a, b) => b.n / b.t - a.n / a.t)[0];
  const card = (k, f, txt) => { const rs = per(f), l = lead(rs); return { k, head: l && l.n ? `${names[l.s]} does it most: ${F(l.n)} of its ${F(l.t)} ${u}${txt || ''}.` : 'Rare in this set.', rows: rs }; };
  const msg = brands.map((s) => { const c = {}; const xs = pool.filter((x) => x.s === s); xs.forEach((x) => { c[x.T.msg] = (c[x.T.msg] || 0) + 1; }); const [v, n] = Object.entries(c).sort((a, b) => b[1] - a[1])[0] || ['', 0]; return { s, label: v, n, t: xs.length }; }).filter((r) => r.t);
  const stars = [...new Set(pool.filter((x) => brands.includes(x.s) && x.T.star).map((x) => `${x.T.star.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())} (${names[x.s]})`))].slice(0, 8);
  const cre = brands.map((s) => { const xs = D.bp.filter((x) => x.s === s); return { s, n: xs.filter((x) => x.T.collab).length, t: xs.length }; }).filter((r) => r.t), lc = lead(cre);
  const cards = [
    { k: 'Main message', head: 'What each brand talks about most', rows: msg },
    card('Send people to a marketplace', (x) => x.T.cta === 'Shop on a marketplace'),
    card('Ask for a comment or a DM', (x) => x.T.cta === 'Comment / DM'),
    card('Name a store or a mall', (x) => x.T.store),
    card('Speak or write Hindi', (x) => x.T.lang === 'Hindi', ' in Hindi or Hinglish'),
    { k: 'Instagram posts made with a creator', head: `${lc && lc.n ? `${names[lc.s]} the most: ${F(lc.n)} of ${F(lc.t)} posts.` : ''} ${stars.length ? `Stars named: ${stars.join(', ')}.` : ''}`, rows: cre },
  ];
  return (
    <div className="is tp-short">
      <h3>In short <small>real counts since 1 April 2026: how many of each brand’s {MODES[mode].noun} do this</small></h3>
      <div className="tp-short-g">{cards.map((c) => { const max = Math.max(...c.rows.map((r) => r.n), 1); return (
        <article key={c.k} className="sc">
          <h4>{c.k}</h4>
          {c.head && <p className="sc-h">{c.head}</p>}
          <ul>{c.rows.map((r) => (
            <li key={r.s} className={r.s === client ? 'me' : ''}>
              <span className="sc-b"><Avatar src={logo(r.s)} name={names[r.s]} size="xs" />{names[r.s]}</span>
              {r.label !== undefined ? <span className="sc-l">{r.label || '–'}</span> : <span className="sc-bar"><i style={{ width: `${(100 * r.n) / max}%` }} /></span>}
              <span className="sc-n"><b>{F(r.n)}</b> of {F(r.t)}</span>
            </li>
          ))}</ul>
        </article>); })}</div>
      <p className="gp-fine">Where we show {C}, it is what we found in its ads and posts since 1 April 2026; it may have run other things before April or offline.</p>
    </div>
  );
}

function Scorecard({ A, C, client, names, logo, unit, mode, openLib, pool, onOpen }) {
  const groups = [...new Set(A.rows.map((r) => r.g))];
  const [open, setOpen] = useState(null);
  return (
    <div className="cplay">
      <h3>Habit by habit</h3>
      <p className="cplay-sub">“In every 100 {unit}”: {C} against the typical brand in this set (the average of {A.used.map((s) => names[s]).join(', ')}, each counted once). Click a row for each brand; every count opens those {unit}.</p>
      {groups.map((g) => { const rs = A.rows.filter((r) => r.g === g); return (
        <section key={g} className="cplay-g"><h4>{g}</h4>
          <div className="hsc-wrap"><table className="hsc pj-hsc"><colgroup><col className="c1" /><col className="c2" /><col className="c2" /><col className="c3" /></colgroup>
            <thead><tr><th>What they do</th><th className="hsc-n">{C}</th><th className="hsc-n">Typical brand here</th><th>Does it most</th></tr></thead>
            <tbody>{rs.map((r) => { const on = open === r.k; return (<Fragment key={r.k}>
              <tr className={`hsc-r${on ? ' on' : ''}`} onClick={() => setOpen(on ? null : r.k)} tabIndex={0} onKeyDown={(e) => { if (e.key === 'Enter') setOpen(on ? null : r.k); }} aria-expanded={on}>
                <th scope="row"><span className="hsc-q">{r.q}</span><small>{r.unit}</small></th>
                <td className="hsc-n"><div className="hsc-bar me"><i style={{ width: `${r.me.v}%` }} /></div><b>{r.me.v}</b><small><button type="button" className="hsc-num sub" onClick={(e) => { e.stopPropagation(); openLib({ src: mode, s: client, m: r.k }); }}>{F(r.me.n)}</button> of {F(r.me.t)}</small></td>
                <td className="hsc-n"><div className="hsc-bar"><i style={{ width: `${r.avg}%` }} /></div><b>{r.avg}</b><small>{F(r.vals.reduce((a, v) => a + v.n, 0))} of {F(r.vals.reduce((a, v) => a + v.t, 0))} across {r.vals.length}</small></td>
                <td>{r.lead && r.lead.n ? <span className="hsc-who"><Avatar src={logo(r.lead.s)} name={names[r.lead.s]} size="xs" />{names[r.lead.s]}<small><button type="button" className="hsc-num sub" onClick={(e) => { e.stopPropagation(); openLib({ src: mode, s: r.lead.s, m: r.k }); }}>{F(r.lead.n)}</button> of {F(r.lead.t)} · {r.lead.v} in 100</small></span> : '–'}</td>
              </tr>
              {on && <tr className="hsc-x"><td colSpan={4}><ul className="cf-l hsc-l pj-hl">{[{ s: client, ...r.me }, ...r.vals].map((v) => <li key={v.s}><Avatar src={logo(v.s)} name={names[v.s]} size="xs" />{names[v.s]}
                <button type="button" className="hsc-num" onClick={() => openLib({ src: mode, s: v.s, m: r.k })}>{F(v.n)}</button>
                <em>of <button type="button" className="hsc-num sub" onClick={() => openLib({ src: mode, s: v.s })}>{F(v.t)}</button> · {v.v} in 100{v.t > v.n ? <> · <button type="button" className="hsc-num sub" onClick={() => openLib({ src: mode, s: v.s, m: r.k, not: 1 })}>the other {F(v.t - v.n)}</button></> : null}</em></li>)}</ul>
                <div className="gp-sides pj-ex">
                  <Proof items={proofs(pool, A.used, r.f, 4)} label={`Them · ${r.q.toLowerCase()} · since April`} onOpen={onOpen} logo={logo} />
                  {mine(pool, client, r.f).length ? <Proof items={mine(pool, client, r.f)} label={`${C} · its newest ${unit} that do this`} onOpen={onOpen} logo={logo} me />
                    : <div className="gp-proof empty me"><b>{C}</b>: we didn’t find an example in its {MODES[mode].noun} since 1 April.</div>}
                </div></td></tr>}
            </Fragment>); })}</tbody>
          </table></div>
        </section>); })}
    </div>
  );
}

// The two competitor sets side by side (GRT's "Regional players vs major players"): each side = the average of its brands
// (5+ items each, each counted once), with the client beside them. Every count opens those items.
function SetVsSet({ P, D, C, client, names, mode, openLib }) {
  const [a, b] = P.sections, pool = pools(D, mode), MS = P[mode], u = MODES[mode].u;
  const side = (bs) => bs.filter((s) => pool.filter((x) => x.s === s).length >= 5);
  const A = side(a.brands), B = side(b.brands.filter((s) => !a.brands.includes(s)));
  const avg = (bs, f) => (bs.length ? Math.round(bs.reduce((t, s) => { const xs = pool.filter((x) => x.s === s); return t + per(xs.filter(f).length, xs.length); }, 0) / bs.length) : 0);
  const cnt = (bs, f) => pool.filter((x) => bs.includes(x.s) && f(x)).length;
  const me = pool.filter((x) => x.s === client);
  const rows = Object.entries(MS).map(([k, m]) => ({ k, m, a: avg(A, m.f), b: avg(B, m.f), na: cnt(A, m.f), nb: cnt(B, m.f), me: per(me.filter(m.f).length, me.length), nm: me.filter(m.f).length })).filter((r) => r.a || r.b || r.me).sort((x, y) => Math.abs(y.a - y.b) - Math.abs(x.a - x.b));
  if (!A.length || !B.length) return null;
  return (
    <div className="cplay">
      <h3>{a.title} vs {b.title.toLowerCase()}</h3>
      <p className="cplay-sub">In every 100 {MODES[mode].noun}: the typical {a.title} brand ({A.map((s) => names[s]).join(', ')}) against the typical {b.title.toLowerCase()} brand ({B.map((s) => names[s]).join(', ')}), biggest difference first, with {C} beside them.</p>
      <div className="hsc-wrap"><table className="hsc pj-hsc"><colgroup><col className="c1" /><col className="c2" /><col className="c2" /><col className="c2" /></colgroup>
        <thead><tr><th>What they do</th><th className="hsc-n">{a.title}</th><th className="hsc-n">{b.title}</th><th className="hsc-n">{C}</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.k} className="hsc-r">
            <th scope="row"><span className="hsc-q">{r.m.q}</span><small>{r.m.unit}</small></th>
            <td className="hsc-n"><div className="hsc-bar"><i style={{ width: `${r.a}%` }} /></div><b>{r.a}</b><small><button type="button" className="hsc-num sub" onClick={() => openLib({ src: mode, m: r.k, set: A })}>{F(r.na)}</button> {u}</small></td>
            <td className="hsc-n"><div className="hsc-bar"><i style={{ width: `${r.b}%` }} /></div><b>{r.b}</b><small><button type="button" className="hsc-num sub" onClick={() => openLib({ src: mode, m: r.k, set: B })}>{F(r.nb)}</button> {u}</small></td>
            <td className="hsc-n"><div className="hsc-bar me"><i style={{ width: `${r.me}%` }} /></div><b>{r.me}</b><small><button type="button" className="hsc-num sub" onClick={() => openLib({ src: mode, s: client, m: r.k })}>{F(r.nm)}</button> {u}</small></td>
          </tr>))}</tbody>
      </table></div>
    </div>
  );
}

function TopicTables({ brands, pool, P, names, logo, client, unit, mode, openLib }) {
  return (
    <div className="tp">
      <div className="tp-h"><h3>Every topic, in real counts <small>how many of each brand’s {MODES[mode].noun} since 1 April 2026 · the brand’s biggest value is bold · tap a number for those {unit}</small></h3></div>
      <div className="tp-grid">{P.topics.filter((t) => !t.hide).map((t) => {
        const rows = brands.map((s) => { const m = {}; let n = 0; pool.filter((x) => x.s === s).forEach((x) => { const v = topicVal(t, x.T); if (v) { m[v] = (m[v] || 0) + 1; n += 1; } }); return { s, m, n }; }).filter((r) => r.n);
        const vals = t.vals.filter((v) => rows.some((r) => r.m[v]));
        if (!rows.length || !vals.length) return null;
        return (
          <article key={t.k} className="tt"><h4>{t.t}<small>{t.q}</small></h4>
            <div className="scroll-x"><table>
              <thead><tr><th>Brand</th>{vals.map((v) => <th key={v}>{v}</th>)}<th>All {unit}</th></tr></thead>
              <tbody>{rows.map((r) => { const top = Math.max(...vals.map((v) => r.m[v] || 0)); return (
                <tr key={r.s} className={r.s === client ? 'me' : ''}>
                  <th><span className="ov-b"><Avatar src={logo(r.s)} name={names[r.s]} size="xs" />{names[r.s]}</span></th>
                  {vals.map((v) => { const n = r.m[v] || 0; return <td key={v} style={{ '--a': n ? 0.08 + (0.5 * n) / r.n : 0 }} className={n === top && n ? 'tt-lead' : ''}>{n ? <button type="button" onClick={() => openLib({ src: mode, s: r.s, tk: t.k, tv: v })}>{F(n)}</button> : <span className="z">–</span>}</td>; })}
                  <td className="tot">{F(r.n)}</td>
                </tr>); })}</tbody>
            </table></div>
          </article>);
      })}</div>
    </div>
  );
}

// ---------- Festive ----------
function Festive({ n, P, D, C, client, names, logo, onOpen, openLib }) {
  const [src, setSrc] = useState('meta');
  const fm = P[src].festive, POOL = D[src];
  const brands = D.brands.map((b) => b.slug).filter((s) => POOL.some((x) => x.s === s));
  const cell = (s, m) => POOL.filter((x) => x.s === s && fm.f(x) && x.d.slice(0, 7) === m).length;
  const max = Math.max(1, ...brands.flatMap((s) => MONTHS.map((m) => cell(s, m))));
  const named = FEST.map(([l, re]) => ({ l, re, by: brands.map((s) => ({ s, n: POOL.filter((x) => x.s === s && re.test(words(x))).length })) }));
  return (
    <section className="gp-sec">
      <div className="gp-sec-h"><span className="gp-n">{n}</span><div><h2>Festive and occasion ads</h2><p>{src === 'meta' ? 'Ads' : 'Posts on the brands’ own Instagram'} tied to a festival, a wedding or a night out, by the month they started. The Ad Library lists ads live at the scan (23 Nov), so earlier months show only the festive ads still running then: read the early months as “still running”, not “all that ran”.</p></div></div>
      <div className="gp-mode" role="tablist" aria-label="Read from"><span>Read from</span>{['meta', 'bp'].map((k) => <button key={k} type="button" role="tab" aria-selected={src === k} className={src === k ? 'on' : ''} onClick={() => setSrc(k)}><i className={`logo ${MODES[k].logo}`} />{MODES[k].l}</button>)}</div>
      <div className="scroll-x"><table className="pj-heat">
        <thead><tr><th>Brand</th>{MONTHS.map((m) => <th key={m}>{mname(m)}</th>)}<th>All</th></tr></thead>
        <tbody>{brands.map((s) => { const t = POOL.filter((x) => x.s === s && fm.f(x)).length; return (
          <tr key={s} className={s === client ? 'me' : ''}><th><span className="ov-b"><Avatar src={logo(s)} name={names[s]} size="xs" />{names[s]}</span></th>
            {MONTHS.map((m) => { const c = cell(s, m); return <td key={m} style={{ '--a': c ? 0.1 + (0.7 * c) / max : 0 }}>{c ? <button type="button" onClick={() => openLib({ src, s, m: 'festive', mon: m })}>{c}</button> : <span className="z">–</span>}</td>; })}
            <td className="tot">{t ? <button type="button" className="pj-num" onClick={() => openLib({ src, s, m: 'festive' })}>{t}</button> : '–'}</td></tr>); })}</tbody>
      </table></div>
      <h3 className="cplay-h2">Which occasions each brand names</h3>
      <div className="scroll-x"><table className="pj-heat">
        <thead><tr><th>Occasion</th>{brands.map((s) => <th key={s}><Avatar src={logo(s)} name={names[s]} size="xs" /><small>{names[s]}</small></th>)}</tr></thead>
        <tbody>{named.map((r) => { const mx = Math.max(1, ...r.by.map((b) => b.n)); return (
          <tr key={r.l}><th>{r.l}</th>{r.by.map((b) => <td key={b.s} className={b.s === client ? 'me' : ''} style={{ '--a': b.n ? 0.1 + (0.7 * b.n) / mx : 0 }}>{b.n ? <button type="button" onClick={() => openLib({ src, s: b.s, q: r.l })}>{b.n}</button> : <span className="z">–</span>}</td>)}</tr>); })}</tbody>
      </table></div>
      <p className="gp-fine">An occasion counts when the ad’s own words (title, caption, voice) name it. {C}’s column shows what we found in its {MODES[src].noun} since 1 April.</p>
      <div className="gp-sides">
        <Proof items={proofs(POOL, brands.filter((s) => s !== client), fm.f, 4)} label="Competitors’ festive ads" onOpen={onOpen} logo={logo} />
        {mine(POOL, client, fm.f).length ? <Proof items={mine(POOL, client, fm.f)} label={`${C}’s newest festive ads`} onOpen={onOpen} logo={logo} me /> : <div className="gp-proof empty me">We didn’t find a festive example in {C}’s {MODES[src].noun} since 1 April.</div>}
      </div>
    </section>
  );
}

// ---------- New opportunities: habits most competitors share and we found little or nothing of in the client's ads ----------
function Opportunities({ n, P, D, C, client, names, logo, onOpen, openLib }) {
  const rivals = D.brands.map((b) => b.slug).filter((s) => s !== client);
  const pick = (mode) => compare(D, P, mode, rivals).rows.filter((r) => r.avg >= 10 && r.me.v <= r.avg / 2 && r.vals.filter((v) => v.v >= 10).length >= 2).sort((a, b) => (b.avg - b.me.v) - (a.avg - a.me.v));
  const list = ['meta', 'bp', 'ig'].flatMap((m) => pick(m).map((r) => ({ ...r, mode: m })));
  return (
    <section className="gp-sec">
      <div className="gp-sec-h"><span className="gp-n">{n}</span><div><h2>New opportunities</h2><p>Habits that at least two competitors use in 10 or more of every 100 {`ads or posts`}, where {C}’s count since 1 April is half the typical brand’s or less. Typical = the average of all {rivals.length} competitors with 5+ items, each counted once.</p></div></div>
      {!list.length && <p className="gp-none">No habit is shared by most competitors and rare in {C}’s ads.</p>}
      {list.map((r) => { const pool = pools(D, r.mode), u = MODES[r.mode].noun, who = r.vals.filter((v) => v.v >= 10).sort((a, b) => b.v - a.v); return (
        <article key={r.mode + r.k} className="gp-gap">
          <div className="gp-gap-t"><span className="gp-tag"><i className={`logo ${MODES[r.mode].logo}`} /> {MODES[r.mode].l}</span><h3>{r.q}</h3>
            <p className="pj-gap-s">{r.unit}. Typical competitor: <b>{r.avg} in every 100</b> {u}. {who.map((v, i) => <Fragment key={v.s}>{i ? ', ' : ''}{names[v.s]} <button type="button" className="pj-num" onClick={() => openLib({ src: r.mode, s: v.s, m: r.k })}>{F(v.n)}</button> of {F(v.t)}</Fragment>)}. In {C}’s {u} since 1 April we found {r.me.n ? <button type="button" className="pj-num" onClick={() => openLib({ src: r.mode, s: client, m: r.k })}>{F(r.me.n)}</button> : 'no example'}{r.me.n ? ` of ${F(r.me.t)}` : ''}.</p></div>
          <Proof items={proofs(pool, who.map((v) => v.s), r.f, 4)} label="What they run" onOpen={onOpen} logo={logo} />
        </article>); })}
    </section>
  );
}

// ---------- Transcripts: hooks, stages and cohorts (Claude Haiku's read of every transcript, tools/enamor/tx_labels.py) ----------
const STAGES = ['Awareness', 'Consideration', 'Conversion'];
// Final hook labels (tools/enamor/hook_final.py, Sonnet, checked then frozen): a primary hook plus up to 2 "also" hooks, each with
// quoted evidence. Celebrity is not a hook: it is a named star in the ad's words (T.star). Comment-for-link is an "ask", not a hook.
const ARCH = ['Relatable moment or humour', 'Named frustration', 'Product test or demo', 'Occasion and outfit mapping', 'Size and body talk', 'Offer first', 'Brand film or mood piece', 'Other'];
const hasArch = (x, a) => x.tx?.arch === a || (x.tx?.arch_also || []).includes(a);
const celeb = (x) => (x.T?.star ? 'Yes' : 'No');
const setOf = (P, s) => (s === P.client ? P.name : P.sections.find((c) => c.brands.includes(s))?.title || 'Other');
const reach = (x) => (x.src === 'meta' ? `${x.days ?? '–'} days live` : x.views ? `${big(x.views)} views` : `${F(x.likes || 0)} likes`);
const score = (x) => (x.src === 'meta' ? (x.days || 0) * 1e3 : x.views || (x.likes || 0) * 20);
const txAll = (D) => [...D.meta, ...D.bp, ...D.ig].filter((x) => x.tx);
// one creative = same brand + same spoken words (a reel also run as an ad, or ad versions), else its Meta creative group
// DUP = tools/enamor/dupes.py: the same video or picture across Meta, brand Instagram and creator posts (frame match), same words or caption
let DUP = {};
export const ckey = (x) => { if (DUP[x.id]) return DUP[x.id]; const w = (x.said || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim(); return w.split(' ').length >= 8 ? `${x.s}|${w.slice(0, 200)}` : x.grp || x.id; };
const U = (xs) => new Set(xs.map(ckey)).size;
const byU = (xs) => Object.entries(xs.reduce((m, x) => { (m[x.s] = m[x.s] || new Set()).add(ckey(x)); return m; }, {})).map(([s, v]) => [s, v.size]).sort((p, q) => q[1] - p[1]).slice(0, 2);
const reachEv = (x) => reach(x).replace(' views', '');
const shortK = (x) => (x.src === 'meta' ? 'Meta ad' : x.src === 'bp' ? (x.k === 'Reel' ? 'reel' : x.k.toLowerCase()) : 'creator post');

const mon = (d) => new Date(d).toLocaleString('en-IN', { month: 'short', year: 'numeric' });
const kfmt = (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : v >= 1e3 ? `${(v / 1e3).toFixed(1)}K` : `${v}`);
const creativeOf = (x, names) => `${names[x.s]} · ${x.creator ? `@${x.creator}` : x.src === 'meta' ? 'Meta ad' : 'brand reel'}, ${mon(x.d)}${x.src === 'meta' ? (x.days != null ? ` (${x.days} days live)` : '') : x.views ? ` (${kfmt(x.views)} views)` : ''}`;
const asks = (x) => (x.tx.ask || []).filter((a) => a !== 'None').join(', ');
const hookRows = (xs, names) => xs.map((x) => [creativeOf(x, names), `“${x.tx.hook_line}”`, x.tx.arch, (x.tx.arch_also || []).join(', '), celeb(x), Object.entries(x.tx.evidence || {}).map(([k, v]) => `${k}: “${v}”`).join(' · '), x.tx.stage || '', x.tx.why || '', x.src === 'meta' ? x.url : x.code ? `https://www.instagram.com/p/${x.code}/` : x.url || '']);
const HOOK_COLS = ['Creative', 'Hook as seen', 'Hook type', 'Also', 'Celebrity named', 'Evidence', 'Stage (inferred)', 'Why', 'Link'];
function copyTable(rows, setMsg) {
  const tsv = [HOOK_COLS, ...rows].map((r) => r.map((c) => String(c).replace(/[\t\n]+/g, ' ')).join('\t')).join('\n');
  navigator.clipboard?.writeText(tsv).then(() => setMsg(`Copied ${rows.length} rows: paste into Sheets`), () => setMsg('Copy blocked by the browser: use Download CSV'));
}
function downloadCsv(rows, name) {
  const csv = [HOOK_COLS, ...rows].map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n');
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['\ufeff' + csv], { type: 'text/csv' })); a.download = name; a.click(); URL.revokeObjectURL(a.href);
}

function HookReading({ n, P, D, names, logo, onOpen, client }) {
  const [src, setSrc] = useState(''), [who, setWho] = useState(''), [st, setSt] = useState(''), [shown, setShown] = useState(30), [msg, setMsg] = useState('');
  const all = txAll(D);
  const xs = all.filter((x) => (!src || x.src === src) && (!who || (who === P.name ? x.s === client : (P.sections.find((c) => c.title === who)?.brands || []).includes(x.s))) && (!st || x.tx.stage === st)).sort((a, b) => score(b) - score(a))
    .filter((x, i, a) => a.findIndex((o) => o.s === x.s && o.tx.hook_line === x.tx.hook_line) === i);
  const sets = [P.name, ...P.sections.map((c) => c.title)];
  return (
    <section className="gp-sec">
      <div className="gp-sec-h"><span className="gp-n">{n}</span><div><h2>Reading the ads by hook</h2><p>Every script we could hear, since 1 April 2026: the hook as it is said, the stage it works for, and why. Most viewed or longest running first. Tap a row to watch it.</p></div></div>
      <div className="pjc-f">
        <select value={src} onChange={(e) => setSrc(e.target.value)} aria-label="Source"><option value="">All sources ({F(all.length)})</option>{Object.entries(MODES).map(([k, o]) => <option key={k} value={k}>{o.l} ({F(all.filter((x) => x.src === k).length)})</option>)}</select>
        <select value={who} onChange={(e) => setWho(e.target.value)} aria-label="Brands"><option value="">All brands</option>{sets.map((t) => <option key={t} value={t}>{t}</option>)}</select>
        <select value={st} onChange={(e) => setSt(e.target.value)} aria-label="Stage"><option value="">Any stage</option>{STAGES.map((t) => <option key={t} value={t}>{t}</option>)}</select>
      </div>
      <div className="pjk-bar"><p className="lb-n"><b>{F(xs.length)}</b> different scripts</p>
        <button type="button" className="btn" onClick={() => copyTable(hookRows(xs, names), setMsg)}>Copy table for Sheets</button>
        <button type="button" className="btn" onClick={() => downloadCsv(hookRows(xs, names), 'enamor-ads-by-hook.csv')}>Download CSV</button>
        {msg && <small role="status">{msg}</small>}</div>
      <div className="scroll-x"><table className="pj-hk pj-hk2">
        <thead><tr><th>Creative</th><th>Hook as seen</th><th>Stage (inferred)</th><th>Why</th></tr></thead>
        <tbody>{xs.slice(0, shown).map((x) => (
          <tr key={x.id} onClick={() => onOpen(x)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && onOpen(x)} className={x.s === client ? 'me' : ''}>
            <th>{creativeOf(x, names)}</th>
            <td>“{x.tx.hook_line}”<small>{x.tx.arch}{x.tx.arch_also?.length ? ` · also: ${x.tx.arch_also.join(', ')}` : ''}</small></td>
            <td><span className={`pj-st ${(x.tx.stage || '').toLowerCase()}`}>{x.tx.stage}</span></td>
            <td>{x.tx.why}</td>
          </tr>))}</tbody>
      </table></div>
      {shown < xs.length && <button type="button" className="btn lb-more" onClick={() => setShown(shown + 30)}>Show more ({F(xs.length - shown)} left)</button>}
      <p className="gp-fine">Hook, stage and why are Claude Sonnet’s read of each script (the words spoken, the caption and the picture), on fixed lists, checked by hand on 100 scripts and then frozen. Music-only videos have no script and are left out. Stage is inferred from the hook and the ask; objective and spend are not public. Plays are Instagram’s; for Meta ads we show days live (the Ad Library lists live ads, so long-running = kept).</p>
    </section>
  );
}

function HookStages({ n, P, D, names, logo, onOpen, openLib, client }) {
  const all = txAll(D), them = all.filter((x) => x.s !== client), me = all.filter((x) => x.s === client);
  const cell = (a, s) => them.filter((x) => hasArch(x, a) && x.tx.stage === s);
  const mark = (xs, tot) => { const k = U(xs), sh = tot ? k / tot : 0; return k >= 10 && sh >= 0.4 ? 'strong' : k >= 3 && sh >= 0.15 ? 'some' : 'none'; };
  const who = (xs) => [...new Set(xs.map((x) => x.s))];
  const open = (xs, o) => openLib({ srcs: SRCS, bs: who(xs), ...o });
  return (
    <section className="gp-sec">
      <div className="gp-sec-h"><span className="gp-n">{n}</span><div><h2>Which hook fits which stage</h2><p>Competitors’ scripts since 1 April 2026 (Meta ads, brand reels and creator posts), by hook archetype and the stage each one works for. Enamor’s own scripts are beside them. Tap a mark for the scripts behind it.</p></div></div>
      <div className="scroll-x"><table className="pj-hs">
        <thead><tr><th>Hook archetype</th>{STAGES.map((s) => <th key={s}>{s}</th>)}<th>Celebrity named</th><th>Evidence</th><th>{P.name}</th></tr></thead>
        <tbody>{ARCH.map((a) => {
          const xs = them.filter((x) => hasArch(x, a)), mine = me.filter((x) => hasArch(x, a));
          const by = byU(xs);
          const best = [...xs].sort((p, q) => score(q) - score(p))[0];
          return (
            <tr key={a}>
              <th>{a}<small>{F(U(xs))} scripts</small></th>
              {STAGES.map((s) => { const c = cell(a, s), m = mark(c, U(xs)); return <td key={s}>{c.length ? <button type="button" className={`pj-mk ${m}`} onClick={() => open(c, { arch: [a], stage: [s] })} title={`${U(c)} of ${U(xs)} scripts`}><i aria-hidden="true">{m === 'strong' ? '■' : m === 'some' ? '□' : '–'}</i>{F(U(c))}</button> : <span className="z">–</span>}</td>; })}
              <td>{(() => { const c = xs.filter((x) => x.T?.star); return c.length ? <button type="button" className="pj-num sub" onClick={() => open(c, { arch: [a], celeb: ['Yes'] })}>{F(U(c))}</button> : <span className="z">–</span>; })()}</td>
              <td className="pj-ev">{by.map(([s0, k]) => `${names[s0]} ${k}`).join(', ')}{best && <> · <button type="button" className="pj-num sub" onClick={() => onOpen(best)}>{names[best.s]} {reachEv(best)}</button></>}</td>
              <td>{mine.length ? <button type="button" className="pj-num" onClick={() => open(mine, { arch: [a] })}>{F(U(mine))}</button> : <span className="z">–</span>}<small className="pj-sub">{mine.length ? STAGES.map((s) => `${s.slice(0, 5)}. ${U(mine.filter((x) => x.tx.stage === s))}`).join(' · ') : 'none found since April'}</small></td>
            </tr>); })}</tbody>
      </table></div>
      <p className="gp-fine">■ strong evidence (10+ scripts and 40 or more in every 100 of that hook land in the stage) · □ some evidence (3+ scripts, 15 or more in 100) · – none found. Hook and stage are Claude Sonnet’s read of each script; stage is inferred, never a result. A script can count under two hooks, so the rows add up to more than the scripts. Celebrity named = the ad’s own words name a film star. Evidence = the brands that use the hook most and its most viewed (or longest running) script.</p>
    </section>
  );
}

function ScriptCohorts({ n, P, D, names, client, openLib, onOpen }) {
  const [src, setSrc] = useState('bp');
  const pool = D[src].filter((x) => x.tx), C0 = [{ t: P.name, b: [client] }, ...P.sections.map((c) => ({ t: c.title, b: c.brands }))];
  const fields = [['arch', 'Hook archetype'], ['hook', 'How the first line grabs'], ['stage', 'Stage (inferred)'], ['build', 'How the script is built'], ['themes', 'What it talks about'], ['tone', 'Tone']];
  const has = (x, f, v) => (f === 'themes' ? (x.tx.themes || []).includes(v) : f === 'arch' ? hasArch(x, v) : f === 'ask' ? (x.tx.ask || []).includes(v) : x.tx[f] === v);
  const avg = (c, f, v) => { const bs = c.b.filter((s) => pool.filter((x) => x.s === s).length >= 5); return bs.length ? Math.round(bs.reduce((t, s) => { const xs = pool.filter((x) => x.s === s); return t + per(U(xs.filter((x) => has(x, f, v))), U(xs)); }, 0) / bs.length) : null; };
  // performance: brand reels = plays vs the brand's typical reel; Meta = days live
  const med = (a) => { const b = [...a].sort((p, q) => p - q); return b.length ? b[Math.floor(b.length / 2)] : 0; };
  const perf = ARCH.map((a) => { const xs = pool.filter((x) => hasArch(x, a) && (src === 'meta' ? x.days != null : x.views && x.typ)); return { a, xs, v: med(xs.map((x) => (src === 'meta' ? x.days : x.views / x.typ))) }; }).filter((r) => r.xs.length >= 8).sort((p, q) => q.v - p.v);
  return (
    <section className="gp-sec">
      <div className="gp-sec-h"><span className="gp-n">{n}</span><div><h2>Scripts by cohort</h2><p>What each set of brands says, from every transcript since 1 April 2026: “in every 100 scripts”, the typical brand in each set (5+ scripts, each counted once). Tap a number for those scripts.</p></div></div>
      <div className="gp-mode" role="tablist" aria-label="Read from"><span>Read from</span>{Object.entries(MODES).map(([k, o]) => <button key={k} type="button" role="tab" aria-selected={src === k} className={src === k ? 'on' : ''} onClick={() => setSrc(k)}><i className={`logo ${o.logo}`} />{o.l}</button>)}<small>{F(U(pool))} scripts with speech</small></div>
      {perf.length > 0 && src !== 'ig' && <div className="cplay"><h3>{src === 'meta' ? 'Which hooks Meta kept running' : 'Which hooks beat the brand’s usual views'}</h3>
        <p className="cplay-sub">{src === 'meta' ? 'Typical days live per hook archetype, all brands. The Ad Library lists live ads, so long-running means the brand kept paying for it: a sign, never proof.' : 'Typical views of a reel with this hook against the same brand’s typical reel (1.0× = usual), all brands. Views = Instagram’s own view count on the reel. A sign of what travels, not proof.'}</p>
        <div className="hsc-wrap"><table className="hsc pj-hsc"><thead><tr><th>Hook archetype</th><th className="hsc-n">{src === 'meta' ? 'Typical days live' : 'Views vs usual'}</th><th className="hsc-n">Scripts</th></tr></thead>
          <tbody>{perf.map((r) => <tr key={r.a} className="hsc-r"><th scope="row"><span className="hsc-q">{r.a}</span></th><td className="hsc-n"><b>{src === 'meta' ? Math.round(r.v) : `${r.v.toFixed(1)}×`}</b></td><td className="hsc-n"><button type="button" className="hsc-num" onClick={() => openLib({ srcs: [src], arch: [r.a], ...(r.xs.length !== pool.filter((x) => x.tx.arch === r.a).length ? { ids: r.xs.map((x) => x.id), label: src === 'meta' ? 'with days live' : 'with views and a usual' } : {}) })}>{F(r.xs.length)}</button></td></tr>)}</tbody></table></div></div>}
      {fields.map(([f, t]) => {
        const vals = [...new Set(pool.flatMap((x) => (f === 'themes' ? x.tx.themes || [] : [x.tx[f]])))].filter((v) => v && v !== 'Other')
          .map((v) => ({ v, n: U(pool.filter((x) => x.s !== client && has(x, f, v))) })).sort((p, q) => q.n - p.n).slice(0, 10);
        const sets = C0.slice(1), mineAll = pool.filter((x) => x.s === client);
        // same marks as "Which hook fits which stage": ■ strong = 20+ in every 100 for the set's typical brand, □ some = 8+, – below
        const mk = (v) => (v == null ? null : v >= 20 ? 'strong' : v >= 8 ? 'some' : 'none');
        return (
          <article key={f} className="pj-coh"><h4>{t}</h4>
            <div className="scroll-x"><table className="pj-hs">
              <thead><tr><th>{t}</th>{sets.map((c) => <th key={c.t}>{c.t}<small className="pj-sub">in every 100 scripts</small></th>)}<th>Celebrity named</th><th>Evidence</th><th>{P.name}</th></tr></thead>
              <tbody>{vals.map(({ v, n: tot }) => {
                const xs = pool.filter((x) => x.s !== client && has(x, f, v)), mine = mineAll.filter((x) => has(x, f, v));
                const by = byU(xs);
                const best = [...xs].sort((p, q) => score(q) - score(p))[0];
                return (
                  <tr key={v}>
                    <th>{v}<small>{F(tot)} competitor scripts</small></th>
                    {sets.map((c) => { const a = avg(c, f, v), m = mk(a), ids = xs.filter((x) => c.b.includes(x.s)).map((x) => x.id), bs = [...new Set(xs.filter((x) => c.b.includes(x.s)).map((x) => x.s))]; return <td key={c.t}>{a == null ? <span className="z">too few</span> : ids.length ? <><button type="button" className={`pj-mk ${m}`} onClick={() => openLib({ srcs: [src], bs, [f]: [v] })} title={`${U(xs.filter((x) => c.b.includes(x.s)))} scripts`}><i aria-hidden="true">{m === 'strong' ? '■' : m === 'some' ? '□' : '–'}</i>{a}</button><small className="pj-sub">{F(U(xs.filter((x) => c.b.includes(x.s))))} scripts</small></> : <span className="z">– 0</span>}</td>; })}
                    <td>{(() => { const c = xs.filter((x) => x.T?.star); return c.length ? <button type="button" className="pj-num sub" onClick={() => openLib({ srcs: [src], bs: [...new Set(c.map((x) => x.s))], [f]: [v], celeb: ['Yes'] })}>{F(U(c))}</button> : <span className="z">–</span>; })()}</td>
                    <td className="pj-ev">{by.map(([s0, k]) => `${names[s0]} ${k}`).join(', ')}{best && <> · <button type="button" className="pj-num sub" onClick={() => onOpen(best)}>{names[best.s]} {reachEv(best)}</button></>}</td>
                    <td>{mine.length ? <button type="button" className="pj-num" onClick={() => openLib({ srcs: [src], bs: [client], [f]: [v] })}>{F(U(mine))}</button> : <span className="z">–</span>}<small className="pj-sub">{mine.length ? `${per(U(mine), U(mineAll))} in every 100 of ${P.name}’s scripts` : 'none found since April'}</small></td>
                  </tr>); })}</tbody>
            </table></div>
          </article>);
      })}
      <p className="gp-fine">Labels are Claude Haiku’s read of each transcript on fixed lists (tools/enamor/tx_labels.py). Videos with only music have no script and are left out. “Too few” = no brand in that set has 5+ scripts here. ■ strong = the set’s typical brand uses it in 20 or more of every 100 scripts · □ some = 8 or more · – less. Evidence = the brands that use it most and its most viewed (or longest running) script.</p>
    </section>
  );
}

// ---------- Asset library: the exact rows behind every number ----------
// A click elsewhere opens the library with its filters ticked (brands, sources, hook, stage, script label), never a hidden
// list of ids, so anyone can see why these ads are here and tick or untick to check the number. Every list is multi-select.
const SRCS = Object.keys(MODES);
const TXF = { main: 'Main message', th: 'Themes', product: 'Product', funnel: 'Stage', celeb: 'Celebrity named', arch: 'Hook archetype', stage: 'Script stage', hook: 'How the first line grabs', build: 'How the script is built', themes: 'What it talks about', cta: 'What it asks the viewer to do', tone: 'Tone' };
// Context fields (tools/enamor/themes_ctx.py: every creative, all its words and the picture) and transcript fields (tx_labels.py: spoken scripts only)
const CTXF = { main: 'Main message', th: 'Themes', product: 'Product', funnel: 'Stage', celeb: 'Celebrity named' };
const ctxVals = (x, k) => (k === 'celeb' ? [celeb(x)] : k === 'th' ? x.th || [] : x.ctx?.[k] ? [x.ctx[k]] : []);
const txHas = (x, f, vs) => (f in CTXF ? ctxVals(x, f).some((t) => vs.includes(t)) : !!x.tx && (f === 'themes' ? (x.tx.themes || []).some((t) => vs.includes(t)) : f === 'arch' ? vs.some((v) => hasArch(x, v)) : f === 'ask' ? (x.tx.ask || []).some((t) => vs.includes(t)) : vs.includes(x.tx[f])));
// the old single-value shapes (src, s, set) still work
export const norm = (f0) => { const f = f0.tk === 'main' ? { ...f0, main: [f0.tv], tk: '', tv: '' } : f0; return ({ ...f, srcs: f.srcs || (f.src === 'all' ? SRCS : [f.src || 'meta']), bs: f.bs || (f.s ? [f.s] : f.set || null) }) };
const tog = (a, v) => (a || []).includes(v) ? a.filter((o) => o !== v) : [...(a || []), v];
const arr = (v) => (v == null || v === '' ? null : Array.isArray(v) ? (v.length ? v : null) : [v]);
// One dropdown per filter: a closed box that says what is ticked, opening to a tick list with counts. Every one is multi-select.
function Multi({ label, opts, value, onChange, all = 'Any' }) {
  const [open, setOpen] = useState(false), [flip, setFlip] = useState(false), ref = useRef(null);
  // open leftwards when the list would run past the right edge (boxes in the last column)
  useEffect(() => { if (open && ref.current) setFlip(ref.current.getBoundingClientRect().left + 296 > document.documentElement.clientWidth); }, [open]);
  useEffect(() => {
    if (!open) return undefined;
    const out = (e) => { if (!ref.current?.contains(e.target)) setOpen(false); };
    const esc = (e) => e.key === 'Escape' && setOpen(false);
    addEventListener('pointerdown', out); addEventListener('keydown', esc);
    return () => { removeEventListener('pointerdown', out); removeEventListener('keydown', esc); };
  }, [open]);
  const on = value || [], pick = opts.filter((o) => on.includes(o.v));
  const say = !pick.length ? all : pick.length <= 2 ? pick.map((o) => o.t).join(', ') : `${pick[0].t} + ${pick.length - 1} more`;
  return (
    <div className="lb-row"><span>{label}</span>
      <div className={`lb-dd${open ? ' open' : ''}`} ref={ref}>
        <button type="button" className={`lb-dd-b${pick.length ? ' set' : ''}`} aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(!open)}>
          {pick.length === 1 && pick[0].icon}<span>{say}</span>{pick.length > 0 && <small>{pick.length} ticked</small>}<i aria-hidden="true">▾</i>
        </button>
        {open && <div className={`lb-dd-m${flip ? ' flip' : ''}`} role="listbox" aria-multiselectable="true" aria-label={label}>
          <button type="button" className="lb-dd-o" role="option" aria-selected={!pick.length} onClick={() => onChange(null)}><b className={!pick.length ? 'on' : ''}>{!pick.length ? '✓' : ''}</b>{all}</button>
          {opts.map((o) => { const t = on.includes(o.v); return (
            <button key={o.v} type="button" className="lb-dd-o" role="option" aria-selected={t} disabled={!o.n && !t} onClick={() => { const s = tog(on, o.v); onChange(s.length ? s : null); }}>
              <b className={t ? 'on' : ''}>{t ? '✓' : ''}</b>{o.icon}<span>{o.t}</span><small>{F(o.n)}</small></button>); })}
        </div>}
      </div>
    </div>
  );
}
function Library({ n, bare, f: f0, setF, P, D, names, logo, onOpen }) {
  const f0n = norm(f0), f = { ...f0n, type: arr(f0n.type), lang: arr(f0n.lang), m: arr(f0n.m) };
  const [shown, setShown] = useState(48);
  useEffect(() => setShown(48), [f0]);
  const pool = f.srcs.flatMap((k) => D[k] || []), MS = f.srcs.length === 1 ? P[f.srcs[0]] || P.meta : {};
  const ms = (f.m || []).filter((k) => MS[k]);
  const T = f.tk ? P.topics.find((t) => t.k === f.tk) : null, Q = f.q ? FEST.find(([l]) => l === f.q)?.[1] : null;
  const txs = Object.keys(TXF).filter((k) => f[k]?.length);
  const keep = (x, skip) => (skip === 'bs' || !f.bs || f.bs.includes(x.s)) && (skip === 'm' || !ms.length || (f.not ? !ms.some((k) => MS[k].f(x)) : ms.some((k) => MS[k].f(x)))) && (!T || topicVal(T, x.T) === f.tv)
    && (!f.mon || x.d.slice(0, 7) === f.mon) && (!Q || Q.test(words(x))) && (skip === 'type' || !f.type || f.type.includes(kind(x))) && (skip === 'lang' || !f.lang || f.lang.includes(x.T.lang))
    && txs.every((k) => skip === k || txHas(x, k, f[k])) && (!f.ids || f.ids.includes(x.id));
  const rows0 = pool.filter((x) => keep(x)).sort((a, b) => b.d.localeCompare(a.d));
  // across sources too: a brand reel also run as an ad or posted by a creator is one creative (one card, ×N)
  const rows = [...rows0.reduce((m, x) => { const k = ckey(x), o = m.get(k); m.set(k, o ? { ...o, rep: o.rep + x.rep, repIds: [...o.repIds, ...x.repIds] } : x); return m; }, new Map()).values()];
  const cnt = (skip, fn, from = pool) => U(from.filter((x) => keep(x, skip) && fn(x)));
  const put = (o) => setF({ ...f, ...o });
  const scr = pool.filter((x) => x.tx);
  const vals = (k) => [...new Set((k in CTXF ? pool : scr).flatMap((x) => (k in CTXF ? ctxVals(x, k) : k === 'themes' ? x.tx.themes || [] : k === 'arch' ? [x.tx.arch, ...(x.tx.arch_also || [])] : k === 'ask' ? x.tx.ask || [] : [x.tx[k]])))].filter(Boolean);
  const byN = (o) => o.sort((p, q) => q.n - p.n);
  const order = (list) => (a, b) => ((list.indexOf(a.v) + 1) || 99) - ((list.indexOf(b.v) + 1) || 99);
  const srcOpts = SRCS.map((v) => ({ v, t: MODES[v].l, n: D[v].length, icon: <i className={`logo ${MODES[v].logo}`} /> }));
  const brandOpts = byN(D.brands.map((b) => ({ v: b.slug, t: names[b.slug], n: cnt('bs', (x) => x.s === b.slug), icon: <Avatar src={logo(b.slug)} name={names[b.slug]} size="xs" /> })));
  const txOpts = (k) => { const o = vals(k).map((v) => ({ v, t: v, n: cnt(k, (x) => txHas(x, k, [v])) })); return k === 'arch' ? o.sort(order(ARCH)) : k === 'stage' || k === 'funnel' ? o.sort(order(STAGES)) : byN(o); };
  const typeOpts = ['Video', 'Image', 'Carousel'].map((t) => ({ v: t, t: `${t}s`, n: cnt('type', (x) => kind(x) === t) }));
  const langOpts = byN([...new Set(pool.map((x) => x.T.lang))].map((l) => ({ v: l, t: l, n: cnt('lang', (x) => x.T.lang === l) })));
  const mOpts = Object.entries(MS).map(([k, m]) => ({ v: k, t: m.q, n: cnt('m', (x) => m.f(x)) }));
  const BASE_ROWS = ['main', 'th', 'product', 'funnel', 'arch', 'stage', 'celeb'];
  const rowsTx = [...BASE_ROWS, ...Object.keys(TXF).filter((k) => !BASE_ROWS.includes(k) && f[k]?.length)];
  const desc = [f.label && f.ids ? f.label : null, f.not && ms.length === 1 && `not: ${MS[ms[0]].q.toLowerCase()}`, T && `${T.t.toLowerCase()}: ${f.tv}`, f.mon && mname(f.mon), f.q].filter(Boolean);
  const any = f.bs || ms.length || T || f.mon || f.q || f.type || f.lang || txs.length || f.ids;
  return (
    <section className="gp-sec lb">
      {!bare && <div className="gp-sec-h"><span className="gp-n">{n}</span><div><h2>Asset library</h2><p>Every ad and post behind the numbers, since 1 April 2026. A number you tapped opens here with its filters ticked: open any box to tick or untick and check it. Tap a creative to see it in full with its words.</p></div></div>}
      <div className="lb-f lb-f2">
        <Multi label="Source" all="All sources" opts={srcOpts} value={f.srcs.length === SRCS.length ? null : f.srcs} onChange={(v) => put({ srcs: v || SRCS, src: undefined, ...((v || SRCS).length > 1 ? { m: null, not: 0 } : {}) })} />
        <Multi label="Brand" all="All brands" opts={brandOpts} value={f.bs} onChange={(v) => put({ bs: v, s: undefined, set: undefined })} />
        {rowsTx.map((k) => { const o = txOpts(k); return o.length ? <Multi key={k} label={TXF[k]} opts={o} value={f[k]} onChange={(v) => put({ [k]: v })} /> : null; })}
        {f.srcs.length === 1 && <Multi label="What it does" all="Anything" opts={mOpts} value={ms.length ? ms : null} onChange={(v) => put({ m: v, not: 0 })} />}
        <Multi label="Type" all="All types" opts={typeOpts} value={f.type} onChange={(v) => put({ type: v })} />
        <Multi label="Language" all="All languages" opts={langOpts} value={f.lang} onChange={(v) => put({ lang: v })} />
        {f.ids && <Multi label="Also" all="Every ad" opts={[{ v: 'ids', t: f.label ? `Only the ${f.label.toLowerCase()} set` : 'Only the tapped set', n: f.ids.length }]} value={['ids']} onChange={() => put({ ids: null, label: undefined })} />}
      </div>
      <p className="lb-n"><b>{F(rows.length)}</b> {f.srcs.length === 1 ? MODES[f.srcs[0]].u : 'ads and posts'}{rows.some((x) => x.rep > 1) ? ` · each creative counted once; ×2 and up = it ran in several versions (${F(rows.reduce((t, x) => t + x.rep, 0))} with repeats)` : ''}{desc.length ? ` · ${desc.join(' · ')}` : ''} {any && <button type="button" className="lb-clear" onClick={() => setF({ srcs: f.srcs })}>Clear filters</button>}</p>
      <div className="lb-grid">{rows.slice(0, shown).map((x) => (okMedia(x) ? <div key={x.id} className="lb-card">{x.rep > 1 && <span className="lb-rep" title={`The same creative ran ${x.rep} times (versions of one ad or reposts); counted once`}>×{x.rep}</span>}<Asset x={x} onOpen={onOpen} logo={logo} /></div>
        : <button key={x.id} type="button" className="lb-text" onClick={() => onOpen(x)}><b>{x.brand}</b><span>{kind(x)} · {dlong(x.d)}</span><em>{(x.head || x.cap || x.said || '').slice(0, 140)}</em><small>Picture not saved · tap for the words</small></button>))}</div>
      {shown < rows.length && <button type="button" className="btn lb-more" onClick={() => setShown(shown + 48)}>Show more ({F(rows.length - shown)} left)</button>}
    </section>
  );
}
const kind = (x) => (x.k === 'Video' || x.k === 'Reel' ? 'Video' : x.k === 'Carousel' || x.k === 'Dynamic creative' ? 'Carousel' : 'Image');

// ---------- creatives ----------
const line = (x) => (x.head || x.cap || x.said || '').split(/(?<=[.!?])\s+|\n/).find((s) => s.trim().length > 3)?.slice(0, 140) || '';
function Proof({ items, label, onOpen, logo, me }) {
  if (!items.length) return <div className="gp-proof empty">No saved creative shows this since April.</div>;
  return <div className={`gp-proof small${me ? ' me' : ''}`}><span className="gp-proof-l">{label}</span><div className="gp-proof-row">{items.map((x) => <Asset key={x.id} x={x} onOpen={onOpen} logo={logo} />)}</div></div>;
}
function Asset({ x, onOpen, logo }) {
  const ref = useRef(null);
  const m = `${BASE}/${x.media.p}`;
  return (
    <figure className="gp-asset">
      <div className="gp-asset-m">
        {x.media.vid ? <video ref={ref} src={`${m}.mp4`} poster={`${m}.jpg`} muted loop playsInline preload="none" onClick={() => onOpen(x)} onMouseEnter={() => ref.current?.play().catch(() => {})} onMouseLeave={() => ref.current?.pause()} />
          : <img src={`${m}.jpg`} alt={`${x.brand}: ${line(x) || 'ad'}`} loading="lazy" onClick={() => onOpen(x)} />}
        <span className="gp-kind">{x.k}</span>
      </div>
      <figcaption>
        <button type="button" onClick={() => onOpen(x)}><Avatar src={logo(x.s)} name={x.brand} size="xs" /><b>{x.brand}</b>{x.creator ? <small className="pj-with">with @{x.creator}</small> : null}</button>
        <span>{x.src !== 'meta' ? `Instagram ${x.k.toLowerCase()} · ${dlong(x.d)}${x.views ? ` · ${F(x.views)} views` : ''}` : `Live at the scan · started ${dlong(x.d)} · ${x.days ?? '–'} days`}</span>
        {line(x) && <em>{line(x)}</em>}
        <a href={x.url} target="_blank" rel="noreferrer">{x.src !== 'meta' ? 'Open on Instagram' : 'See it in the Ad Library'}</a>
      </figcaption>
    </figure>
  );
}
// Side panel: the same layout and classes as GRT's AdPanel (pages/insights/AdReport.jsx), with this project's fields.
const Row = ({ k, children }) => (children == null || children === '' || children === false ? null : <div className="ar-dl"><dt>{k}</dt><dd>{children}</dd></div>);
function PanelCards({ m, n, brand }) {
  const [i, setI] = useState(0);
  const go = (e, d) => { const t = e.currentTarget.parentElement.querySelector('.ar-cards-track'); t.scrollBy({ left: d * t.clientWidth, behavior: 'smooth' }); };
  return (
    <div className="ar-cards big">
      <div className="ar-cards-track" onScroll={(e) => setI(Math.round(e.currentTarget.scrollLeft / e.currentTarget.clientWidth))}>
        {Array.from({ length: n }, (_, k) => <img key={k} src={`${m}_c${k}.jpg`} alt={`${brand}, card ${k + 1} of ${n}`} />)}
      </div>
      <span className="ar-cards-n">{i + 1} / {n}</span>
      <button type="button" className="ar-cards-a l" aria-label="Previous card" onClick={(e) => go(e, -1)}>‹</button>
      <button type="button" className="ar-cards-a r" aria-label="Next card" onClick={(e) => go(e, 1)}>›</button>
    </div>
  );
}
export function Panel({ x, P, logo, onClose }) {
  const m = `${P.base}/${x.media?.p}`, isIg = x.src !== 'meta';
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose(); addEventListener('keydown', k);
    const prev = document.body.style.overflow; document.body.style.overflow = 'hidden';
    return () => { removeEventListener('keydown', k); document.body.style.overflow = prev; };
  }, [onClose]);
  const first = (x.head || x.cap || '').split(/(?<=[.!?])\s+|\n/)[0];
  return createPortal(
    <div className="ar-scrim" onClick={onClose}>
      <aside className="ar-panel" role="dialog" aria-modal="true" aria-label={`${x.brand} ${isIg ? 'post' : 'ad'} details`} onClick={(e) => e.stopPropagation()}>
        <header className="ar-panel-h">
          <Avatar src={logo(x.s)} name={x.brand} size="sm" />
          <div><b>{x.brand}{x.creator ? ` with @${x.creator}` : ''}</b><small>{isIg ? `Instagram ${String(x.k).toLowerCase()} · posted ${dlong(x.d)}${x.views ? ` · ${F(x.views)} views` : ''}${x.likes != null ? ` · ${F(x.likes)} likes` : ''}${x.comments != null ? ` · ${F(x.comments)} comments` : ''}` : `Live at the scan · started ${dlong(x.d)} · ${x.days ?? '–'} days`}</small></div>
          <button type="button" className="ar-x" onClick={onClose} aria-label="Close">×</button>
        </header>
        <div className="ar-panel-body"><div className="ar-panel-left">
          {x.media?.cards > 1 ? <PanelCards m={m} n={x.media.cards} brand={x.brand} /> : x.media ? (x.media.vid
            ? <video className="ar-panel-m" src={`${m}.mp4`} poster={`${m}.jpg`} controls autoPlay playsInline />
            : <img className="ar-panel-m" src={`${m}.jpg`} alt={first || `${x.brand} ad`} />)
            : <div className="ar-panel-none">The picture wasn’t saved for this one. Everything it said is on the right.</div>}
          <a className="btn ar-open" href={x.url} target="_blank" rel="noreferrer">{isIg ? 'Open on Instagram' : 'Open in the Meta Ad Library'}</a>
        </div><div className="ar-panel-right">
          <section><h5>{isIg ? 'The post' : 'The ad'}</h5><dl>
            <Row k={isIg ? 'Caption, first line' : 'Caption, first line (the text above the picture)'}>{first}</Row>
            <Row k="Topics">{[x.T.msg, x.T.cta !== 'None' ? `CTA: ${x.T.cta}` : 'No CTA', x.T.star ? `Star: ${x.T.star}` : x.T.face, x.T.store ? 'Store ad' : 'Brand ad', x.T.lang, x.T.collab ? 'With a creator' : ''].filter(Boolean).join(' · ')}</Row>
            <Row k="Headline">{x.head}</Row>
            <Row k="Picture from">{x.media_how}</Row>
            <Row k="Words on the picture">{x.printed || (x.k !== 'Video' && x.k !== 'Reel' ? <span className="ar-muted">{x.shows ? 'No words printed on it.' : 'Not read yet.'}</span> : null)}</Row>
            <Row k="What the picture shows">{x.shows}</Row>
            <Row k="Main message">{x.ctx?.main}</Row>
            <Row k="Themes">{x.th?.length ? x.th.join(', ') : null}</Row>
            <Row k="Also touches on">{x.ctx?.minor?.length ? x.ctx.minor.join(', ') : null}</Row>
            <Row k="The insight it plays on">{x.ctx?.insight}</Row>
            <Row k="How it persuades">{x.ctx?.angle}</Row>
            <Row k="Product · stage">{x.ctx?.product ? `${x.ctx.product}${x.ctx.funnel ? ` · ${x.ctx.funnel}` : ''}` : null}</Row>
          </dl></section>
          {x.said && <section><h5>Transcript</h5><dl>
            <Row k="Spoken language">{x.T.lang}</Row>
            <Row k="What is said">{x.said ? (x.ctx?.noise ? <><span className="ar-muted">Music or noise, not speech: </span>{x.said}</> : x.said) : null}</Row>
          </dl></section>}
          {isIg && <section><h5>Reach</h5><dl>
            <Row k="Views">{x.views ? F(x.views) : null}</Row>
            <Row k="Likes">{x.likes == null ? 'Hidden' : F(x.likes)}</Row>
            <Row k="Comments">{x.comments != null ? F(x.comments) : null}</Row>
            <Row k="Brand’s typical reel">{x.typ ? `${F(x.typ)} views${x.boost ? ' · this one is 3× or more (a sign of paid reach)' : ''}` : null}</Row>
            <Row k="Creator’s followers">{x.fol ? F(x.fol) : null}</Row>
            <Row k="Paid partnership label">{x.paid ? 'Yes' : null}</Row>
          </dl></section>}
          {!isIg && <section><h5>Setup</h5><dl>
            <Row k="Format">{x.k}</Row><Row k="Button">{x.btn}</Row>
            <Row k="Lands on">{x.link ? <a href={x.link} target="_blank" rel="noreferrer">{x.link.replace(/^https?:\/\/(www\.)?/, '').slice(0, 60)}</a> : x.lp}</Row>
            <Row k="Landing type">{x.lp}</Row><Row k="Creator">{x.creator ? `@${x.creator}` : null}</Row>
            <Row k="Opens on">{x.hook}</Row><Row k="Length">{x.secs ? `${Math.round(x.secs)} seconds` : null}</Row>
            <Row k="Ads using this creative">{x.ver > 1 ? x.ver : null}</Row>
          </dl></section>}
          {x.cap && <section><h5>Full caption</h5><p className="ar-cap">{x.cap}</p></section>}
        </div></div>
      </aside>
    </div>,
    document.body,
  );
}

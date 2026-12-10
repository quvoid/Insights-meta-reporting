import { Fragment, useEffect, useMemo, useState } from 'react';
import { logoFor } from '../../lib/nav';
import { dlong, getJSON } from '../../lib/data';
import { Avatar } from '../../components/ui';

// Creator List (/gaps?c=creators): every creator who posted with any brand we track, from transcripts/creator_list.json
// (tools/creator_list.py). Branded = posts made with a brand (co-authored, paid partnership, sponsor, #ad); organic = the
// creator's own other posts. ER = (likes + comments) / followers for that one post. "Usual" = the creator's typical (median)
// organic ER, so each branded video reads against the creator's normal. Counts and Instagram's own numbers; never spend.
const F = (n) => (n == null ? '–' : n.toLocaleString('en-IN'));
const big = (n) => (n == null ? '–' : n >= 1e7 ? `${(n / 1e7).toFixed(1)} cr` : n >= 1e5 ? `${(n / 1e5).toFixed(1)} L` : n >= 1e3 ? `${Math.round(n / 1e3)}K` : String(n));
const pctS = (v) => (v == null ? '–' : `${v.toFixed(v < 1 ? 2 : 1)}%`);
const times = (a, b) => (a == null || !b ? null : a / b);
// Engagement for one post. Above 100% is not a real rate (a tiny account with a pushed post), so it reads "100%+" instead of a blank.
const rawEr = (p, fol) => (fol && (p.likes != null || p.comments != null) ? (((p.likes || 0) + (p.comments || 0)) / fol) * 100 : null);
const erS = (p, fol) => (!p ? '–' : p.er != null ? pctS(p.er) : rawEr(p, fol) > 100 ? '100%+' : '–');

// Reused by research projects (/p/<slug>/creator-list): pass `data` (same shape), `logo` (slug → logo url) and `media` (post code → media
// path without extension). Projects with no organic reading (no org_er) compare the best post's VIEWS with the creator's usual views.
export default function CreatorList({ names, client, data, logo = logoFor, media = (code) => `media/ig/${code}`, sub, scope = false, links = null, onPost = null }) {
  // onPost(code): a post link opens the page's own side panel instead of Instagram (projects pass it).
  // scope: with a brand picked, a creator's posts, best post and engagement are that brand's only (projects pass it; GRT does not).
  // links: a brand slug; adds a column of clickable links to the creator's posts with that brand.
  const [d, setD] = useState(data || null);
  const [q, setQ] = useState(''); const [b, setB] = useState(() => new URLSearchParams(window.location.search).get('b') || ''); const [multi, setMulti] = useState(false); const [sort, setSort] = useState(links ? 'cposts' : 'posts'); const [acc, setAcc] = useState(false);
  const [fmin, setFmin] = useState(0); const [pmin, setPmin] = useState(1); const [lf, setLf] = useState('');
  const [open, setOpen] = useState(null), [ob, setOb] = useState(''); const [n, setN] = useState(40);   // ob: open the panel on one brand's posts (projects)
  useEffect(() => { if (data) { setD(data); return; } getJSON('transcripts/creator_list.json').then(setD).catch(() => setD({ creators: [] })); }, [data]);
  const all = useMemo(() => (d?.creators || []).filter((c) => c.branded.length).map((c0) => {
    const c = scope && b && c0.brands.includes(b) ? { ...c0, branded: c0.branded.filter((p) => p.brand === b), allBranded: c0.branded } : { ...c0, allBranded: c0.branded };
    const best = [...c.branded].filter((p) => p.er != null).sort((x, y) => y.er - x.er)[0]
      || [...c.branded].sort((x, y) => (rawEr(y, c.followers) ?? -1) - (rawEr(x, c.followers) ?? -1) || (y.views || 0) - (x.views || 0))[0];
    return { ...c, best, lift: best ? best.vs ?? null : null };
  }), [d, scope && b]);
  const hidden = all.filter((c) => c.acct && c.acct !== 'creator');
  const rows = acc ? all : all.filter((c) => !c.acct || c.acct === 'creator');
  if (!d) return <div className="skel" style={{ height: 420 }} aria-busy="true" />;
  const byViews = !all.some((c) => c.org_er != null);   // no organic engagement reading: lift = views vs usual views
  const brands = [...new Set(rows.flatMap((c) => c.brands))].sort((x, y) => (names[x] || x).localeCompare(names[y] || y));
  const list = rows.filter((c) => (!b || c.brands.includes(b)) && (!multi || c.brands.length >= 2) && (!q || `${c.handle} ${c.name}`.toLowerCase().includes(q.toLowerCase()))
      && (c.followers || 0) >= fmin && c.branded.length >= pmin
      && (!lf || (lf === 'up' ? c.lift >= 1.5 : lf === 'level' ? c.lift >= 0.67 && c.lift < 1.5 : c.lift != null && c.lift < 0.67)))
    .sort((x, y) => (sort === 'followers' ? (y.followers || 0) - (x.followers || 0) : sort === 'lift' ? (y.lift || 0) - (x.lift || 0) : sort === 'views' ? (y.best?.views || 0) - (x.best?.views || 0) : sort === 'eng' ? (y.org_er || 0) - (x.org_er || 0) : sort === 'cposts' ? y.allBranded.filter((p) => p.brand === links).length - x.allBranded.filter((p) => p.brand === links).length || (y.followers || 0) - (x.followers || 0) : (y.branded.length - x.branded.length) || ((y.followers || 0) - (x.followers || 0))));
  const multiN = rows.filter((c) => c.brands.length >= 2).length;
  const base = rows.filter((c) => c.org_er != null).length;
  const filt = q || b || multi || fmin || pmin > 1 || lf;
  const clear = () => { setQ(''); setB(''); setMulti(false); setFmin(0); setPmin(1); setLf(''); };
  const Sel = ({ v, set, label, opts }) => (
    <label className="cl-sel"><span>{label}</span><select value={v} onChange={(e) => set(typeof opts[0][0] === 'number' ? Number(e.target.value) : e.target.value)}>{opts.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
  );
  const Th = ({ k, children, sub, num }) => <th className={num ? 'num' : undefined} aria-sort={sort === k ? 'descending' : undefined}>{k ? <button type="button" className={sort === k ? 'on' : ''} onClick={() => setSort(k)}>{children}{sort === k ? ' ↓' : ''}</button> : children}{sub && <small>{sub}</small>}</th>;
  return (
    <section className="gp-sec cl">
      <div className="gp-sec-h"><div><h2>Creator List</h2><p>Every creator who posted with one of the brands we track, since 1 April 2026: {F(rows.length)} creators, {F(multiN)} of them with two or more brands. Tap a creator to see each branded {byViews ? 'post' : 'reel next to their own organic posts'}.</p>{sub}</div></div>
      <div className="cl-f">
        <label className="cl-sel cl-q"><span>Creator</span><input type="search" placeholder="Search a name or @handle" value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <Sel v={b} set={setB} label="Brand" opts={[['', `All brands (${rows.length})`], ...brands.map((s) => [s, `${names[s] || s} (${rows.filter((c) => c.brands.includes(s)).length})`])]} />
        <Sel v={fmin} set={setFmin} label="Followers" opts={[[0, 'Any size'], [10000, '10K or more'], [100000, '1 lakh or more'], [1000000, '10 lakh or more'], [10000000, '1 crore or more']]} />
        <Sel v={pmin} set={setPmin} label="Posts with our brands" opts={[[1, 'Any'], [2, '2 or more'], [3, '3 or more'], [5, '5 or more']]} />
        <Sel v={lf} set={setLf} label="Best branded post vs their usual" opts={[['', 'Any'], ['up', 'Well above (1.5× or more)'], ['level', 'About the same'], ['down', 'Well below']]} />
        <Sel v={sort} set={setSort} label="Sort by" opts={[['posts', 'Most posts with our brands'], ['views', 'Most viewed branded post'], ['lift', 'Branded post most above their usual'], ...(byViews ? [] : [['eng', 'Highest usual engagement']]), ['followers', 'Most followers']]} />
        <div className="cl-checks">
          <label><input type="checkbox" checked={multi} onChange={(e) => setMulti(e.target.checked)} /> Worked with 2+ of our brands ({multiN})</label>
          {hidden.length > 0 && <label title="The brands' own sub-accounts (city pages, silver, digigold, Minmini) and companies, magazines or channels"><input type="checkbox" checked={acc} onChange={(e) => setAcc(e.target.checked)} /> Show brand and company accounts ({hidden.length})</label>}
          {filt && <button type="button" className="lb-clear" onClick={clear}>Clear filters</button>}
        </div>
      </div>
      <p className="cl-count"><b>{F(list.length)}</b> creators{filt ? ' match' : ''}. {byViews ? <span>“Usual views” = the typical views of the creator’s own recent reels, read when the data was collected; “× usual” = the best branded post’s views over that. Engagement = likes and comments for every 100 followers, for one post. Lifts above 10× usually mean a small account whose branded reel was pushed. “100%+” = more likes and comments than followers, so not a real rate.</span> : <span>“Usual” = what their own posts (not made with a brand) typically get. Engagement = likes and comments for every 100 followers, for one post. Usual views count reels only, as Instagram shows views only on reels; “–” means Instagram shows no reel views on their recent own posts. “100%+” = more likes and comments than followers (a small account with a pushed post), so not a real rate.</span>}</p>
      <div className="scroll-x cl-wrap"><table className={`cl-t${links ? ' cl-al' : ''}`}>
        <thead><tr>
          <Th>Creator</Th><Th k="followers" num>Followers</Th><Th sub={links ? 'tap a logo' : undefined}>Brands</Th>{links ? <Th k="cposts" sub="tap to open" num>{names[links] || links} posts</Th> : <Th k="posts" sub="with our brands">Posts</Th>}
          <Th k="views">Best branded post</Th><Th k="lift" num sub={byViews ? 'views vs their usual' : 'vs their usual'}>Its engagement</Th>{!byViews && <Th k="eng" sub="own posts" num>Usual engagement</Th>}<Th sub="own posts" num>Usual views</Th>
        </tr></thead>
        <tbody>{list.slice(0, n).map((c) => (<Fragment key={c.handle}>
          <tr className={open === c.handle ? 'on' : ''} onClick={() => { setOb(''); setOpen(open === c.handle ? null : c.handle); }}>
            <th><button type="button" className="cl-who" aria-expanded={open === c.handle}><Avatar src={c.pic || null} name={c.name || c.handle} /><span><b>@{c.handle}</b><small>{c.name}{c.acct === 'brand' ? ' · brand account' : c.acct === 'company' ? ' · company' : ''}</small></span></button></th>
            <td className="num">{big(c.followers)}</td>
            <td><div className="cl-logos">{c.brands.map((s) => <span key={s} title={links ? `${names[s] || s}: open these posts` : names[s] || s} className={links ? 'cl-lg' : undefined} onClick={links ? (e) => { e.stopPropagation(); setOb(s); setOpen(c.handle); } : undefined}><Avatar src={logo(s)} name={names[s] || s} size="xs" /></span>)}</div></td>
            {links ? <td className="num">{c.allBranded.some((p) => p.brand === links) ? <button type="button" className="cl-cnt" onClick={(e) => { e.stopPropagation(); setOb(links); setOpen(c.handle); }}>{c.allBranded.filter((p) => p.brand === links).length}</button> : <span className="muted">–</span>}</td> : <td className="num">{c.branded.length}</td>}
            <td>{c.best ? <><b className="cl-bb">{names[c.best.brand] || c.best.brand}</b> <span className="cl-dim">{c.best.kind?.toLowerCase()}{c.best.views ? ` · ${big(c.best.views)} views` : ''}</span></> : <span className="cl-dim">–</span>}</td>
            <td className="num">{erS(c.best, c.followers)}{c.best?.ec ? <small className="muted"> comments</small> : null}{c.lift ? <em className={c.lift >= 1.5 ? 'up' : c.lift < 0.67 ? 'down' : ''}>{c.lift >= 10 ? '10×+' : `${c.lift.toFixed(1)}×`} usual</em> : null}</td>
            {!byViews && <td className="num">{pctS(c.org_er)}{c.org_how === 'comments' ? <small className="muted"> comments</small> : c.org_how === 'branded' ? <small className="muted"> branded posts</small> : null}</td>}
            <td className="num">{c.org_views ? big(c.org_views) : <span className="muted">–</span>}</td>
          </tr>
          {open === c.handle && <tr className="cl-open"><td colSpan={byViews ? 7 : 8}><CreatorPanel c={ob ? { ...c, branded: c.allBranded.filter((p) => p.brand === ob), only: ob } : c} names={names} logo={logo} media={media} byViews={byViews} onClose={() => setOpen(null)} /></td></tr>}
        </Fragment>))}</tbody>
      </table></div>
      {n < list.length && <button type="button" className="btn lb-more" onClick={() => setN(n + 40)}>Show more ({F(list.length - n)} left)</button>}
    </section>
  );
}

function Post({ p, c, names, brand, logo, media, byViews }) {
  const x = p.vs ?? times(p.er, c.org_er);
  return (
    <li className={`cl-p${p.m ? ' has-m' : ''}${p.read ? ' has-read' : ''}`}>
      {p.m && <div className="cl-m">{p.m === 'v'
        ? <video src={`${media(p.code)}.mp4`} poster={`${media(p.code)}.jpg`} controls playsInline preload="none" />
        : <img src={`${media(p.code)}.jpg`} alt={`${names[p.brand] || 'Post'} ${p.kind || ''} by @${c.handle}`} loading="lazy" />}</div>}
      <div className="cl-p-b">
      <div className="cl-p-h">
        {brand && <Avatar src={logo(p.brand)} name={names[p.brand] || p.brand} size="xs" />}
        <b>{brand ? names[p.brand] || p.brand : p.with?.length ? `with @${p.with.join(', @')}` : 'Own post'}</b>
        <span>{p.kind} · {p.date ? dlong(p.date) : ''}</span>
        {p.url && <a href={p.url} target="_blank" rel="noreferrer">Open</a>}
      </div>
      <dl>
        <div><dt>Views</dt><dd>{big(p.views)}</dd></div><div><dt>Likes</dt><dd>{p.likes == null && p.ec ? <small>Hidden by the account</small> : big(p.likes)}</dd></div><div><dt>Comments</dt><dd>{big(p.comments)}</dd></div>
        <div><dt>Engagement{p.ec ? ' (comments)' : ''}</dt><dd>{erS(p, c.followers)}</dd></div><div><dt>Views ÷ followers</dt><dd>{p.vf == null ? '–' : `${p.vf}×`}</dd></div>
        <div><dt>{byViews ? 'Views vs their usual' : 'Vs their usual'}</dt><dd className={x >= 1.5 ? 'up' : x != null && x < 0.67 ? 'down' : ''}>{x == null ? '–' : x >= 10 ? '10×+' : `${x.toFixed(1)}×`}</dd></div>
      </dl>
      {(p.caption || p.said) && <p>{p.caption}{p.said ? <><br /><i>Says: {p.said.slice(0, 300)}</i></> : null}</p>}
      </div>
      {p.read && <aside className="cl-read"><small>Likely made for</small><b>{p.read.goal || '–'}</b><small>What it is</small><b>{p.read.format}</b><small>Our reading</small><p>{p.read.read}</p></aside>}
    </li>
  );
}

function PostTable({ ps, c, partner }) {
  return (
    <div className="scroll-x"><table className="cl-pt">
      <colgroup><col style={{ width: 120 }} /><col style={{ width: 90 }} />{partner && <col style={{ width: 200 }} />}<col style={{ width: 80 }} /><col style={{ width: 80 }} /><col style={{ width: 90 }} /><col style={{ width: 130 }} /><col style={{ width: 80 }} /><col /><col style={{ width: 60 }} /></colgroup>
      <thead><tr><th>Date</th><th>Type</th>{partner && <th>With</th>}<th className="num">Views</th><th className="num">Likes</th><th className="num">Comments</th><th className="num">Engagement</th><th className="num">Vs usual</th><th>Caption</th><th /></tr></thead>
      <tbody>{ps.map((p) => { const x = p.vs ?? times(p.er, c.org_er); return (
        <tr key={p.code}>
          <td className="nw">{p.date ? dlong(p.date) : '–'}</td><td>{p.kind || '–'}</td>
          {partner && <td>{p.with?.length ? `@${p.with.join(', @')}` : '–'}</td>}
          <td className="num">{p.kind && p.kind !== 'Reel' && p.kind !== 'Video' ? <span className="muted">NA</span> : big(p.views)}</td><td className="num">{big(p.likes)}</td><td className="num">{big(p.comments)}</td>
          <td className="num">{erS(p, c.followers)}{p.ec ? <small className="muted"> comments</small> : null}</td>
          <td className={`num ${x >= 1.5 ? 'up' : x != null && x < 0.67 ? 'down' : ''}`}>{x == null ? '–' : x >= 10 ? '10×+' : `${x.toFixed(1)}×`}</td>
          <td className="cap" title={p.caption || ''}><div>{p.caption || '–'}</div></td>
          <td>{p.url && <a href={p.url} target="_blank" rel="noreferrer">Open</a>}</td>
        </tr>); })}</tbody>
    </table></div>
  );
}

export function CreatorPanel({ c, names, onClose, logo, media, byViews }) {
  if (!c) return null;
  const br = [...c.branded].sort((a, b) => (b.er ?? -1) - (a.er ?? -1));
  const oth = c.other_branded || [];
  const top = br[0], low = br.length > 1 ? br[br.length - 1] : null;
  return (
    <div className="cl-panel" role="dialog" aria-label={`@${c.handle}`}>
      <div className="cl-panel-h">
        <div className="cl-who"><Avatar src={c.pic || null} name={c.name || c.handle} size="lg" /><div><h3>@{c.handle}</h3><p>{c.name}{c.category ? ` · ${c.category}` : ''} · {big(c.followers)} followers</p></div></div>
        <button type="button" className="btn" onClick={onClose}>Close</button>
      </div>
      <div className="cl-vs">
        <div><small>Branded posts with our brands</small><b>{br.length}</b><span>best engagement {erS(top, c.followers)}</span></div>
        {byViews ? <div><small>Their usual views</small><b>{big(c.org_views)}</b><span>typical of their own recent reels</span></div> : <div><small>Their usual (organic)</small><b>{pctS(c.org_er)}</b><span>{c.org_n ? `typical of ${c.org_n} own posts · ${big(c.org_views)} views` : '–'}</span></div>}
        {oth.length > 0 && <div><small>Other paid partnerships on their feed</small><b>{oth.length}</b><span>brands we don’t track</span></div>}
      </div>
      {c.why && <p className="cl-why"><b>Why the best one worked:</b> {c.why}</p>}
      {top && low && top.er != null && low.er != null && top.code !== low.code && <p className="cl-why">Best: {names[top.brand] || top.brand} {top.kind?.toLowerCase()} at {pctS(top.er)}{top.views ? ` and ${big(top.views)} views` : ''}. Lowest: {names[low.brand] || low.brand} {low.kind?.toLowerCase()} at {pctS(low.er)}. Read the two captions below to see what changed.</p>}
      <h4>{c.only ? `${names[c.only] || c.only} posts` : 'Branded with our brands'}, best engagement first ({br.length})</h4>
      <ul className="cl-ps">{br.map((p) => <Post key={p.code} p={p} c={c} names={names} brand logo={logo} media={media} byViews={byViews} />)}</ul>
      {oth.length > 0 && <><h4>Other brands on their own feed ({oth.length})</h4><PostTable ps={oth} c={c} partner /></>}
      {c.organic?.length > 0 && <><h4>Organic: their own latest posts ({c.organic.length})</h4><PostTable ps={c.organic} c={c} /></>}
      <p className="gp-fine">Numbers are Instagram’s own (views, likes, comments) at the time we read them. Branded views may include paid reach. Engagement = likes and comments for every 100 followers, for that post; “vs usual” = {byViews ? 'that post’s views over their usual reel views' : 'that engagement over their typical organic engagement'}.</p>
    </div>
  );
}

import { useMemo, useState } from 'react';
import { Avatar, Empty, Icon, Kpis, Logo } from '../../components/ui';
import { countBy, dshort, median, nf } from '../../lib/data';
import MediaDialog, { Media } from './MediaDialog';

const KIND = { video: 'Video', carousel: 'Carousel', image: 'Image' };
const TIERS = ['Nano', 'Micro', 'Mid-tier', 'Macro', 'Mega'];
const SORTS = [['views', 'Most views'], ['likes', 'Most likes'], ['comments', 'Most comments'], ['er', 'Highest engagement rate'], ['l2v', 'Highest like-to-view'], ['followers', 'Biggest creators'], ['new', 'Newest first']];

export default function AdsReels({ brand }) {
  const all = window.IG[brand];
  const [f, setF] = useState({ q: '', sort: 'views', tier: null, kind: null });
  const [open, setOpen] = useState(null);
  const set = (k) => (v) => setF((p) => ({ ...p, [k]: v }));
  const rows = useMemo(() => {
    let a = [...all];
    const q = f.q.toLowerCase();
    if (q) a = a.filter((x) => [x.creator, x.caption, x.transcript].join(' ').toLowerCase().includes(q));
    if (f.tier) a = a.filter((x) => x.tier === f.tier);
    if (f.kind) a = a.filter((x) => x.kind === f.kind);
    return a.sort(f.sort === 'new' ? (x, y) => y.date.localeCompare(x.date) : (x, y) => (y[f.sort] ?? -1) - (x[f.sort] ?? -1));
  }, [all, f]);
  const tiers = countBy(all, (x) => x.tier).sort((p, q) => TIERS.indexOf(p[0]) - TIERS.indexOf(q[0]));
  const kinds = countBy(all, (x) => (x.missing ? null : x.kind));

  return (
    <>
      <Kpis items={[[all.length, 'Creator posts, 1 Apr – 13 Oct', null, <Logo k="ig" />], [new Set(all.map((x) => x.creator)).size, 'Creators'],
        [nf(all.reduce((s, x) => s + (x.views || 0), 0)), 'Total views'], [`${median(all.map((x) => x.er)) ?? '–'}%`, 'Median engagement rate']]} />
      <div className="filterrow"><span>Creator size</span>
        <button className={`chip${!f.tier ? ' on' : ''}`} onClick={() => set('tier')(null)}>All <b>{all.length}</b></button>
        {tiers.map(([k, n]) => <button key={k} className={`chip${f.tier === k ? ' on' : ''}`} onClick={() => set('tier')(f.tier === k ? null : k)}>{k} <b>{n}</b></button>)}
      </div>
      <div className="filterrow"><span>Format</span>
        <button className={`chip${!f.kind ? ' on' : ''}`} onClick={() => set('kind')(null)}>All <b>{all.length}</b></button>
        {kinds.map(([k, n]) => <button key={k} className={`chip${f.kind === k ? ' on' : ''}`} onClick={() => set('kind')(f.kind === k ? null : k)}>{KIND[k] || k} <b>{n}</b></button>)}
      </div>
      <div className="toolbar" style={{ marginTop: 8 }}>
        <label className="search"><Icon n="search" /><input className="input" type="search" placeholder="Search creator, caption or transcript" value={f.q} onChange={(e) => set('q')(e.target.value)} aria-label="Search reels" /></label>
        <div className="sp" />
        <select className="input" value={f.sort} onChange={(e) => set('sort')(e.target.value)} aria-label="Sort">{SORTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      </div>
      {rows.length ? (
        <div className="mgrid">{rows.map((x, i) => (
          <article className="mcard" key={x.id}>
            <div className="row"><span className="meta">{dshort(x.date)} · {x.fmt}</span><div className="sp" /><span className="tag quiet">{x.tier}</span></div>
            <div className="person"><Avatar name={x.creator} size="sm" /><div><b>@{x.creator}</b><small>{nf(x.followers)} followers</small></div></div>
            <div className="stats4">
              <div><b>{nf(x.views)}</b><span>Views</span></div><div><b>{x.likesHidden ? '–' : nf(x.likes)}</b><span>Likes</span></div>
              <div><b>{nf(x.comments)}</b><span>Comments</span></div><div><b>{x.er == null ? '–' : `${x.er}%`}</b><span>ER</span></div>
            </div>
            <p className="copy">{x.caption || x.transcript}</p>
            <Media x={x} />
            <div className="foot">
              <a className="btn sm" href={x.link} target="_blank" rel="noopener">Instagram</a>
              <button className="btn sm primary" onClick={() => setOpen(i)}>Details</button>
            </div>
          </article>
        ))}</div>
      ) : <Empty title="No reels match">Try clearing a filter or the search.</Empty>}
      {open != null && <MediaDialog list={rows} index={open} kind="reel" onClose={() => setOpen(null)} />}
    </>
  );
}

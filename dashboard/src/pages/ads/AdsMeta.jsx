import { useMemo, useState } from 'react';
import { Avatar, Bars, Empty, Icon, Kpis, Logo } from '../../components/ui';
import { countBy, dshort } from '../../lib/data';
import MediaDialog, { Media } from './MediaDialog';

const KIND = { video: 'Video', carousel: 'Carousel', image: 'Image' };
const SORTS = [['new', 'Newest first'], ['long', 'Longest running'], ['copies', 'Most ads using the video'], ['spend', 'Highest est. spend'], ['length', 'Longest video'], ['az', 'Creator A–Z']];
const fmtGroup = (v = '') => { v = v.toLowerCase(); return /celebr/.test(v) ? 'Celebrity' : /skit|narrative/.test(v) ? 'Skit' : /store/.test(v) ? 'Store visit' : /ugc|selfie|vlog|haul|unbox|testimonial/.test(v) ? 'Creator UGC' : /model|lookbook/.test(v) ? 'Model lookbook' : /studio|product/.test(v) ? 'Product close-up' : /anim|motion/.test(v) ? 'Animation' : 'Cinematic / other'; };
const nm = (x) => x.creator.replace(/^[^A-Za-z0-9]+/, '').toLowerCase();

function Chips({ label, value, set, opts, total }) {
  return (
    <div className="filterrow"><span>{label}</span>
      <button className={`chip${!value ? ' on' : ''}`} onClick={() => set(null)}>All <b>{total}</b></button>
      {opts.map(([v, t, n]) => <button key={v} className={`chip${value === v ? ' on' : ''}`} onClick={() => set(value === v ? null : v)}>{t} <b>{n}</b></button>)}
    </div>
  );
}

export default function AdsMeta({ brand }) {
  const all = window.ADS[brand];
  const S = window.SUMMARY?.[brand];
  const mix = all.some((x) => x.kind);
  const [f, setF] = useState({ q: '', status: 'all', sort: 'new', hook: null, lang: null, kind: null, partner: null });
  const [open, setOpen] = useState(null);
  const set = (k) => (v) => setF((p) => ({ ...p, [k]: v }));

  const rows = useMemo(() => {
    let a = [...all];
    const q = f.q.toLowerCase();
    if (q) a = a.filter((x) => [x.creator, x.handle, x.hook, x.copy, x.headline, x.problem].join(' ').toLowerCase().includes(q));
    if (f.status !== 'all') a = a.filter((x) => (f.status === 'live' ? x.live : !x.live));
    if (f.hook) a = a.filter((x) => x.hookType === f.hook || (x.angles || []).includes(f.hook));
    if (f.kind) a = a.filter((x) => x.kind === f.kind);
    if (f.partner) a = a.filter((x) => (f.partner === 'creator' ? x.partner : !x.partner));
    if (f.lang) a = a.filter((x) => x.langKey === f.lang);
    const sp = (x) => (x.spend === '' || x.spend == null ? -1 : +x.spend);
    const cmp = {
      new: (x, y) => y.start.localeCompare(x.start) || y.copies - x.copies, long: (x, y) => (y.days || 0) - (x.days || 0),
      copies: (x, y) => (y.nads || 1) - (x.nads || 1) || (y.days || 0) - (x.days || 0), spend: (x, y) => sp(y) - sp(x),
      length: (x, y) => (y.length || 0) - (x.length || 0), az: (x, y) => nm(x).localeCompare(nm(y)),
    }[f.sort];
    return a.sort(cmp);
  }, [all, f]);

  const live = all.filter((x) => x.live).length;
  const nads = all.reduce((s, x) => s + (x.nads || 1), 0);
  const creators = new Set(all.filter((x) => x.partner !== false).map((x) => x.creator)).size;
  const avg = Math.round(all.reduce((s, x) => s + (x.days || 0), 0) / all.length);
  const hooks = mix ? countBy(all.flatMap((x) => x.angles || []), (x) => x) : countBy(all, (x) => x.hookType);
  const langs = countBy(all, (x) => x.langKey).sort((p, q) => (p[0] === 'English') - (q[0] === 'English') || (p[0] === 'No speech') - (q[0] === 'No speech') || q[1] - p[1]);
  const sorts = SORTS.filter(([k]) => k !== 'spend' || all.some((x) => x.spend));
  const active = [f.partner && (f.partner === 'creator' ? 'creator partnership' : 'brand ads'), f.kind && KIND[f.kind], f.hook, f.lang].filter(Boolean);
  const cohorts = window.COHORTS?.[brand] || [];

  return (
    <>
      <Kpis items={mix
        ? [[all.length, 'Ads launched, 16–23 Oct', null, <Logo k="meta" />], [all.filter((x) => x.partner).length, 'Creator partnership ads'], [creators, 'Creators'], [`${all.filter((x) => x.kind === 'video').length} · ${all.filter((x) => x.kind === 'carousel').length} · ${all.filter((x) => x.kind === 'image').length}`, 'Videos · carousels · images']]
        : [[all.length, 'Unique creatives', null, <Logo k="meta" />], [nads, 'Partnership ads'], [creators, 'Creators'], [`${avg} days`, 'Average time running'], [live, 'Live at last sync']]} />

      {S && (
        <>
          <div className="callout"><small>Key takeaway</small><p>{S.takeaway}</p></div>
          <div className="grid g4" style={{ marginTop: 14 }}>
            <div className="card"><h3>{mix ? 'Top angles' : 'Common hooks'}</h3>
              <ul className="hooklist">{S.hooks.map(([t, e]) => {
                const n = all.filter((x) => x.hookType === t || (x.angles || []).includes(t)).length;
                return <li key={t}><button className={f.hook === t ? 'on' : ''} onClick={() => set('hook')(f.hook === t ? null : t)}><b>{t}<em>{n}</em></b><span>{e}</span></button></li>;
              })}</ul></div>
            <div className="card"><h3>Problems they solve</h3><ul className="clean" style={{ marginTop: 12 }}>{S.problems.map((p) => <li key={p}>{p}</li>)}</ul></div>
            <div className="card"><h3>Offers and CTAs</h3><ul className="clean" style={{ marginTop: 12 }}>{S.offers.map((p) => <li key={p}>{p}</li>)}</ul></div>
            <div className="card"><h3>Formats and voice</h3><div style={{ marginTop: 12 }}><Bars pairs={mix ? countBy(all, (x) => KIND[x.kind]) : countBy(all, (x) => fmtGroup(x.visual)).slice(0, 4)} total={all.length} /></div>
              <h3 style={{ marginTop: 16 }}>{mix ? 'Who fronts it' : 'Language'}</h3><div style={{ marginTop: 10 }}><Bars pairs={mix ? countBy(all, (x) => (x.partner ? 'Creator partnership' : 'Brand ad')) : langs.slice(0, 4)} total={all.length} /></div></div>
          </div>
          {cohorts.length > 0 && (
            <section className="section"><h2>Regional languages: what they say</h2><p className="lead">Every non-English video was re-transcribed and translated. Pick a language to see those ads with their translation.</p>
              <div className="grid g3">{cohorts.map(([l, , t]) => {
                const k = all.filter((x) => x.langKey === l).length;
                return <button key={l} className={`card cohort${f.lang === l ? ' on' : ''}`} disabled={!k} onClick={() => set('lang')(f.lang === l ? null : l)}>
                  <h3>{l} <span className="muted" style={{ fontWeight: 400 }}>{k ? `${k} ad${k === 1 ? '' : 's'}` : 'none'}</span></h3><p>{t}</p></button>;
              })}</div></section>
          )}
        </>
      )}

      <section className="section">
        <h2>{mix ? 'Every ad' : 'Every partnership ad'}</h2>
        <p className="lead">Click a video to play it, or open an ad for its hook, copy, variants and transcript.</p>
        {mix ? <>
          <Chips label="Ad type" value={f.partner} set={set('partner')} total={all.length} opts={[['creator', 'Creator partnership', all.filter((x) => x.partner).length], ['brand', 'Brand ads', all.filter((x) => !x.partner).length]]} />
          <Chips label="Format" value={f.kind} set={set('kind')} total={all.length} opts={['video', 'carousel', 'image'].map((k) => [k, KIND[k], all.filter((x) => x.kind === k).length])} />
          <Chips label="Angle" value={f.hook} set={set('hook')} total={all.length} opts={hooks.map(([k, n]) => [k, k, n])} />
        </> : <>
          <Chips label="Hook" value={f.hook} set={set('hook')} total={all.length} opts={hooks.map(([k, n]) => [k, k, n])} />
          <Chips label="Language" value={f.lang} set={set('lang')} total={all.length} opts={langs.map(([k, n]) => [k, k, n])} />
        </>}
        <div className="toolbar" style={{ marginTop: 8 }}>
          <label className="search"><Icon n="search" /><input className="input" type="search" placeholder="Search creator, hook or copy" value={f.q} onChange={(e) => set('q')(e.target.value)} aria-label="Search ads" /></label>
          <div className="seg">{[['all', 'All'], ['live', 'Live'], ['stopped', 'Stopped']].map(([k, l]) => <button key={k} className={f.status === k ? 'on' : ''} onClick={() => set('status')(k)}>{l}</button>)}</div>
          <div className="sp" />
          <select className="input" value={f.sort} onChange={(e) => set('sort')(e.target.value)} aria-label="Sort">{sorts.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        </div>
        {active.length > 0 && <div className="hookline"><span>Showing <b>{rows.length}</b> of {all.length}: {active.join(' · ')}</span><div className="sp" /><button className="btn sm" onClick={() => setF((p) => ({ ...p, hook: null, lang: null, kind: null, partner: null }))}>Clear filters</button></div>}
        {rows.length ? (
          <div className="mgrid">{rows.map((x, i) => (
            <article className="mcard" key={x.id}>
              <div className="row">
                <span className={`dot ${x.live ? 'live' : ''}`} /><span className="meta">{x.days ?? '?'} days · {x.live ? 'live' : 'stopped'} · since {dshort(x.first || x.start)}</span>
                <div className="sp" />{x.nads > 1 && <span className="tag quiet" title={`The same video runs as ${x.nads} separate ads`}>×{x.nads} ads</span>}
              </div>
              <div className="person"><Avatar name={x.creator} size="sm" /><div><b>{x.creator}</b><small>{x.partner === false ? `Brand ad · ${KIND[x.kind]}` : x.handle ? `@${x.handle}` : 'Facebook page'}</small></div></div>
              <div className="row" style={{ flexWrap: 'wrap', gap: 6 }}>
                {x.hookType && <button className="tag" onClick={() => set('hook')(x.hookType)} title="Show every ad with this hook">{x.hookType}</button>}
                {x.langName && <span className="tag quiet">{x.langName}</span>}
                {(x.offers || []).slice(0, 1).map((o) => <span key={o} className="tag quiet">{o}</span>)}
              </div>
              <p className="copy">{x.copy || x.hook}</p>
              <Media x={x} />
              <div className="foot">
                <a className="btn sm" href={`https://www.facebook.com/ads/library/?id=${x.id}`} target="_blank" rel="noopener">Ad Library</a>
                <button className="btn sm primary" onClick={() => setOpen(i)}>Details</button>
              </div>
            </article>
          ))}</div>
        ) : <Empty title="No ads match">Try clearing a filter or the search.</Empty>}
      </section>
      {open != null && <MediaDialog list={rows} index={open} kind="ad" onClose={() => setOpen(null)} />}
    </>
  );
}

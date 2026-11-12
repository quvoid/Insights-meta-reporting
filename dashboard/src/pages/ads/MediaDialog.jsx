import { useCallback, useEffect, useState } from 'react';
import { Avatar, Icon, toast, useKey } from '../../components/ui';
import { nf, full, dlong, host, LANG, PLAT } from '../../lib/data';

const KIND = { video: 'Video', carousel: 'Carousel', image: 'Image' };
const libUrl = (id) => `https://www.facebook.com/ads/library/?id=${id}`;

/** Media box used on cards and in the dialog: video poster → plays inline, carousel with arrows. */
export function Media({ x, big, autoPlay }) {
  const [ci, setCi] = useState(0);
  const [play, setPlay] = useState(!!autoPlay);
  useEffect(() => { setCi(0); setPlay(!!autoPlay); }, [x.id, autoPlay]);
  if (x.missing) return <div className="media" style={{ display: 'grid', placeItems: 'center', color: 'var(--muted)', fontSize: 13 }}>Creative unavailable</div>;
  const cards = x.kind === 'carousel' && x.cards?.length ? x.cards : null;
  const m = cards ? cards[ci] : x;
  const isVid = (m.type || x.type) === 'video';
  return (
    <div className="media" style={big ? { aspectRatio: 'auto' } : null}>
      {isVid && (play || big)
        ? <video key={m.media} src={`/${m.media}`} poster={`/${m.poster}`} controls playsInline autoPlay={play} />
        : <img src={`/${isVid ? m.poster : m.media}`} alt="" loading="lazy" />}
      {isVid && !play && !big && <button className="playb" onClick={() => setPlay(true)} aria-label="Play video"><span><Icon n="play" size={18} style={{ color: '#111', marginLeft: 3 }} /></span></button>}
      {cards && <>
        <span className="tl">Carousel · {ci + 1}/{cards.length}</span>
        <button className="cnav l" disabled={!ci} onClick={() => { setCi(ci - 1); setPlay(false); }} aria-label="Previous card"><Icon n="left" /></button>
        <button className="cnav r" disabled={ci >= cards.length - 1} onClick={() => { setCi(ci + 1); setPlay(false); }} aria-label="Next card"><Icon n="right" /></button>
      </>}
      {m.length ? <span className="badge">{m.length}s</span> : null}
    </div>
  );
}

const KV = ({ icon, k, children }) => <div className="kv"><span><Icon n={icon} />{k}</span><b>{children}</b></div>;
const Sec = ({ h, v, hl }) => (v ? <div className={hl ? 'hl' : ''} style={{ marginTop: 14 }}><h4>{h}</h4><p>{v}</p></div> : null);

/** Full-screen detail with prev/next through the current filtered list. kind = 'ad' | 'reel'. */
export default function MediaDialog({ list, index, onClose, kind }) {
  const [i, setI] = useState(index);
  const [tab, setTab] = useState('details');
  const [zoom, setZoom] = useState(1);
  const x = list[i];
  const ad = kind === 'ad';
  const tabs = ad
    ? [['details', 'Ad details'], ['analysis', 'Creative analysis'], ['transcript', 'Transcript'], ['copy', 'Copy & variants']]
      .filter(([k]) => !x.kind || !['analysis', 'transcript'].includes(k) || (k === 'transcript' ? x.transcript : x.hook))
    : [['details', 'Reel details'], ['transcript', 'Transcript'], ['copy', 'Caption']];
  const t = tabs.some(([k]) => k === tab) ? tab : 'details';
  const step = useCallback((d) => setI((n) => Math.min(list.length - 1, Math.max(0, n + d))), [list.length]);
  useKey('Escape', onClose);
  useKey('ArrowRight', useCallback(() => step(1), [step]));
  useKey('ArrowLeft', useCallback(() => step(-1), [step]));
  useEffect(() => { document.body.style.overflow = 'hidden'; return () => { document.body.style.overflow = ''; }; }, []);
  const link = ad ? libUrl(x.id) : x.link;
  const text = ad ? x.copy : x.caption;

  return (
    <>
      <div className="scrim" onClick={onClose} />
      <div className="modal" role="dialog" aria-label={`${x.creator} ${ad ? 'ad' : 'reel'}`}>
        <div className="mhead">
          <button className="iconbtn" onClick={() => step(-1)} disabled={!i} aria-label="Previous"><Icon n="left" /></button>
          <span className="muted num" style={{ fontSize: 13, minWidth: 54, textAlign: 'center' }}>{i + 1} / {list.length}</span>
          <button className="iconbtn" onClick={() => step(1)} disabled={i === list.length - 1} aria-label="Next"><Icon n="right" /></button>
          <span className="muted" style={{ fontSize: 13, marginLeft: 6 }}>
            {ad ? `${(x.platforms || []).slice(0, 2).map((p) => PLAT[p] || p).join(' · ')}${x.platforms?.length > 2 ? ` +${x.platforms.length - 2}` : ''} · ${x.kind ? KIND[x.kind] : x.type === 'video' ? 'Video' : 'Image'}` : `Instagram · ${x.fmt}`}
          </span>
          <div className="sp" />
          <button className="iconbtn" title="Copy text" onClick={() => navigator.clipboard.writeText(text || '').then(() => toast(ad ? 'Ad copy copied' : 'Caption copied'))}><Icon n="copy" /></button>
          <button className="iconbtn" title="Copy link" onClick={() => navigator.clipboard.writeText(link).then(() => toast('Link copied'))}><Icon n="link" /></button>
          {x.media && <a className="iconbtn" title="Download" href={`/${x.media}`} download={`${(x.creator || 'creative').replace(/\W+/g, '_')}_${x.id}.${x.type === 'video' ? 'mp4' : 'jpg'}`}><Icon n="dl" /></a>}
          <a className="btn primary" href={link} target="_blank" rel="noopener">{ad ? 'Open in Ad Library' : 'Open on Instagram'}<Icon n="ext" /></a>
          <button className="iconbtn" onClick={onClose} aria-label="Close"><Icon n="x" /></button>
        </div>
        <div className="mbody">
          <div className="stage">
            <div className="zoomer">
              <button className="iconbtn" onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.1).toFixed(2)))} aria-label="Zoom out"><Icon n="zoomout" /></button>
              <span className="num">{Math.round(zoom * 100)}%</span>
              <button className="iconbtn" onClick={() => setZoom((z) => Math.min(1.5, +(z + 0.1).toFixed(2)))} aria-label="Zoom in"><Icon n="zoomin" /></button>
            </div>
            <div className="preview" style={{ transform: `scale(${zoom})` }}>
              <div className="person"><Avatar name={x.creator} />
                <div><b>{ad ? x.creator : `@${x.creator}`}</b><small>{ad ? <><span className={`dot ${x.live ? 'live' : ''}`} /> with {x.brand} · Sponsored</> : `${nf(x.followers)} followers · ${nf(x.views)} views`}</small></div></div>
              {text && <p className="ptext">{text}</p>}
              <Media x={x} big />
              {ad && <div className="pfoot"><div><small>{host(x.link)}</small><b>{x.headline || x.creator}</b></div>{x.link && <a className="btn sm" href={x.link} target="_blank" rel="noopener">{x.cta || 'Open'}</a>}</div>}
            </div>
          </div>
          <div className="mside">
            <div className="tabsbar" style={{ margin: '0 0 6px' }}>{tabs.map(([k, l]) => <button key={k} className={t === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>
            <div className="prose">
              {ad && t === 'details' && <>
                <h4>Performance signals</h4>
                <KV icon="pulse" k="Status">{x.live ? <span style={{ color: 'var(--live)' }}>● Still running</span> : 'Stopped'}</KV>
                <KV icon="clock" k="Time running">{x.days ?? '?'} days</KV>
                <KV icon="cal" k="Active period">{dlong(x.first || x.start)} → {x.live ? 'today' : 'ended'}</KV>
                {x.spend ? <KV icon="coin" k="Est. spend / day*">₹{Number(x.spend).toLocaleString('en-IN')}{x.tier ? ` · ${x.tier}` : ''}</KV> : null}
                <KV icon="reuse" k="Running as">{x.nads > 1 ? `${x.nads} separate ads` : '1 ad'}</KV>
                <KV icon="grid" k="Platforms">{(x.platforms || []).map((p) => PLAT[p] || p).join(', ')}</KV>
                <h4>Creator</h4>
                <KV icon="user" k="Name">{x.creator}</KV>
                <KV icon="user" k={x.partner === false ? 'Type' : 'Handle'}>{x.partner === false ? 'Brand ad, no creator' : x.handle ? `@${x.handle}` : 'Facebook page only'}</KV>
                <KV icon="ext" k="Profile">{x.profile ? <a href={x.profile} target="_blank" rel="noopener">{x.profile.replace(/^https?:\/\/(www\.)?/, '')}</a> : '–'}</KV>
                <h4>Creative and links</h4>
                <KV icon="id" k={x.nads > 1 ? 'Meta Library IDs' : 'Meta Library ID'}>{(x.ids || [x.id]).map((id) => <a key={id} href={libUrl(id)} target="_blank" rel="noopener" style={{ display: 'block' }}>{id}</a>)}</KV>
                <KV icon="film" k="Format">{x.kind ? KIND[x.kind] : x.type === 'video' ? 'Video' : 'Image'}{x.cards?.length ? ` · ${x.cards.length} cards` : ''}{x.length ? ` · ${x.length}s` : ''}</KV>
                {x.offers && <KV icon="coin" k="Offers">{x.offers.join(', ') || '–'}</KV>}
                {x.angles && <KV icon="pulse" k="Angles">{x.angles.join(', ') || '–'}</KV>}
                <KV icon="reuse" k="Copy versions">{x.variants?.length ? `${x.variants.length + 1} versions` : '1 version'}</KV>
                <KV icon="lang" k="Language">{x.langName ? `${x.langName} · translated` : LANG[x.lang] || x.lang || '–'}</KV>
                <KV icon="globe" k="Landing page">{x.link ? <a href={x.link} target="_blank" rel="noopener">{x.link.replace(/^https?:\/\//, '')}</a> : '–'}</KV>
                {x.spend ? <p className="muted" style={{ fontSize: 12, marginTop: 10 }}>*Model estimate from ad age and duplicates, not Meta data.</p> : null}
              </>}
              {ad && t === 'analysis' && <>
                <Sec h="Hook (first 3 seconds)" v={x.hook} hl /><Sec h="Problem or occasion" v={x.problem} /><Sec h="Solution or claim" v={x.solution} />
                <Sec h="Offer and CTA" v={x.offer} /><Sec h="Tone and voice" v={x.tone} /><Sec h="Visual format" v={x.visual} />
                <Sec h="Who appears" v={x.characters} /><Sec h="Editing and visual devices" v={x.devices} /><Sec h="On-screen text" v={x.onscreen} />
                <p className="muted" style={{ fontSize: 12, marginTop: 14 }}>Written from the video frames, transcript and caption.</p>
              </>}
              {ad && t === 'transcript' && (x.translation
                ? <><Sec h="What it says" v={x.langTheme} /><Sec h={`English translation (${x.langName})`} v={x.translation} hl /><Sec h={`Original (${x.langName})`} v={x.original || x.transcript} /></>
                : x.transcript ? <Sec h={`Voiceover${x.lang && x.lang !== 'en' ? ` (${LANG[x.lang] || x.lang})` : ''}`} v={x.transcript} hl /> : <p className="muted">No speech in this video (music or on-screen text only).</p>)}
              {ad && t === 'copy' && <>
                <div className="hl" style={{ marginTop: 14 }}><h4>Main copy</h4>{x.headline && <p><b>{x.headline}</b></p>}<p>{x.copy}</p></div>
                {x.variants?.length ? <><h4>Other copy versions ({x.variants.length})</h4>{x.variants.map((v, k) => <div key={k} className="hl" style={{ marginTop: 8 }}>{v.title && <p><b>{v.title}</b></p>}<p>{v.body}</p></div>)}</> : <p className="muted" style={{ marginTop: 12 }}>This ad runs a single copy version.</p>}
                {x.sameCreative?.length ? <><h4>Same video in other ads</h4><p>{x.sameCreative.map((id) => <a key={id} href={libUrl(id)} target="_blank" rel="noopener" style={{ marginRight: 10, color: 'var(--link)' }}>{id}</a>)}</p></> : null}
              </>}
              {!ad && t === 'details' && <>
                <h4>Instagram numbers (raw)</h4>
                <KV icon="eye" k="Views / plays">{full(x.views)}</KV>
                <KV icon="heart" k="Likes">{x.likesHidden ? 'Hidden by creator' : full(x.likes)}</KV>
                <KV icon="comment" k="Comments">{full(x.comments)}</KV>
                <KV icon="pulse" k="Like-to-view">{x.l2v == null ? '–' : `${x.l2v}%`}</KV>
                <KV icon="pulse" k="Engagement rate">{x.er == null ? '–' : `${x.er}%`}</KV>
                <h4>Creator</h4>
                <KV icon="user" k="Handle">@{x.creator}</KV>
                <KV icon="user" k="Followers">{x.followers == null ? '–' : `${full(x.followers)} · ${x.tier}`}</KV>
                <KV icon="cal" k="Posted">{dlong(x.date)}</KV>
                <KV icon="film" k="Format">{x.fmt}{x.cards?.length > 1 ? ` · ${x.cards.length} slides` : ''}{x.length ? ` · ${x.length}s` : ''}</KV>
                <KV icon="ext" k="Post"><a href={x.link} target="_blank" rel="noopener">{x.link.replace(/^https?:\/\/(www\.)?/, '')}</a></KV>
                <p className="muted" style={{ fontSize: 12, marginTop: 10 }}>ER = (likes + comments) ÷ followers. Like-to-view = likes ÷ views. Numbers as of 13 Oct 2026.</p>
              </>}
              {!ad && t === 'transcript' && (x.transcript ? <Sec h={`Voiceover${x.lang && x.lang !== 'en' ? ` (${LANG[x.lang] || x.lang})` : ''} · Whisper large-v3`} v={x.transcript} hl /> : <p className="muted">No speech in this reel (music or on-screen text only).</p>)}
              {!ad && t === 'copy' && <Sec h="Caption" v={x.caption || '–'} hl />}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

import { useEffect, useMemo, useState } from 'react';
import { getJSON } from '../../lib/data';
import { REGIONAL_BRANDS } from '../../lib/nav';
import { analyse, HOOK_NAMES, HOOK_COLOR, TIER_COLOR, AREA_COLOR, CAT, OTHER, INTENTS, TIERS, TIER_RANGE } from '../../lib/insights';
import { StackBars, HeatGrid, Who, fmt } from '../regional/viz';
import { Icon, Logo } from '../../components/ui';
import Evidence from './Evidence';

// Insights for the South India jewellers set: what the ads open with, how search is targeted,
// which creator sizes do what, and where the paid media goes. Built from the regional data files.
// Colour marks identity (an opening, a creator size, a channel); text stays in ink so it stays readable.

const NAMES = Object.fromEntries(REGIONAL_BRANDS.map((b) => [b.slug, b.name]));
const SECTIONS = [['learn', 'Key learnings'], ['youtube', 'YouTube hooks'], ['language', 'Language'], ['meta', 'Facebook & Instagram'],
  ['search', 'Google search'], ['creators', 'Creators by size'], ['mix', 'Channel mix'], ['trust', 'How much to trust this']];
const CHANNELS = ['Meta (FB + IG)', 'Google search', 'YouTube', 'Display', 'Maps / local'];
const CHANNEL_LOGO = { 'Meta (FB + IG)': 'meta', 'Google search': 'google', YouTube: 'yt', Display: 'google', 'Maps / local': 'maps' };
// Brand × category grid of shares: easier to read than a 7-part stacked bar.
function MixGrid({ rows, cats, colors, onCell }) {
  const share = (r, c) => { const t = Object.values(r.parts).reduce((x, y) => x + (y || 0), 0); return t ? (100 * (r.parts[c] || 0)) / t : 0; };
  const used = cats.filter((c) => rows.some((r) => share(r, c) >= 1));
  return <HeatGrid brands={rows.map((r) => r.name)} cats={used} value={(b, c) => share(rows.find((r) => r.name === b), c)} hueOf={(c) => colors[c] || OTHER} onCell={onCell}
    note={`Share of each brand’s ads. Ads per brand: ${rows.map((r) => `${r.name} ${Object.values(r.parts).reduce((x, y) => x + (y || 0), 0)}`).join(' · ')}.`} />;
}
// Platforms are shown by their logo, never a colour dot.
const AREA_LOGO = { YouTube: ['yt'], Meta: ['meta'], 'Meta formats': ['meta'], Offers: ['meta'], 'Google search': ['google'], Creators: ['ig'], Language: ['yt'] };
const Logos = ({ ks = [] }) => <span className="plogos">{ks.map((k) => <Logo key={k} k={k} />)}</span>;
const CHANNEL_COLOR = Object.fromEntries(CHANNELS.map((c, i) => [c, CAT[i]]));
const FUNNEL = ['Product Page', 'Category / Collection Page', 'Landing Page', 'Facebook / Messenger', 'Instagram', 'Store Locator'];
const FUNNEL_COLOR = Object.fromEntries(FUNNEL.map((c, i) => [c, CAT[i]]));

function useAllBrands() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    let on = true;
    Promise.all(REGIONAL_BRANDS.map((b) => getJSON(`regional-data/${b.slug}.json`).then((d) => [b.slug, d])))
      .then((all) => on && setData(Object.fromEntries(all))).catch((e) => on && setErr(e.message));
    return () => { on = false; };
  }, []);
  return [data, err];
}

const Dot = ({ c }) => <i className="idot" style={{ background: c }} aria-hidden="true" />;
// Anything that opens evidence is a real control: clickable, focusable, Enter/Space work.
const rowProps = (on, go) => (on ? { role: 'button', tabIndex: 0, onClick: go, onKeyDown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } } } : {});
const slugOf = (name) => Object.keys(NAMES).find((k) => NAMES[k] === name);
const tip = 'See the rows behind this';

/** Horizontal bars for non-brand labels. rows: [{name, value, sub?, color?}] */
function Bars({ rows, unit = '', fmtv = fmt, color = 'var(--ink)', onRow }) {
  const mx = Math.max(1, ...rows.map((r) => r.value || 0));
  return (
    <div className="ibars">
      {rows.map((r) => (
        <div key={r.name} {...rowProps(onRow && r.ev, () => onRow(r.ev))} className={`ibar${onRow && r.ev ? ' clk' : ''}`}>
          <span className="ibar-l" title={r.name}>{r.name}{r.sub && <small>{r.sub}</small>}</span>
          <s><u style={{ width: `${Math.max(1, (100 * (r.value || 0)) / mx)}%`, background: r.color || color }} title={`${r.name}: ${fmtv(r.value)}${unit}`} /></s>
          <em>{fmtv(r.value)}{unit}</em>
        </div>
      ))}
    </div>
  );
}

/** Share of items (pale) against share of views (full colour), one colour per row. */
function PairBars({ rows, a = 'Share of videos', b = 'Share of views', color, onRow }) {
  const mx = Math.max(1, ...rows.flatMap((r) => [r.videos, r.views]));
  return (
    <div className="pairs">
      <div className="pairs-lg"><span><i className="pa" />{a} (pale)</span><span><i className="pb" />{b} (full)</span></div>
      {rows.map((r) => {
        const c = color || HOOK_COLOR[r.hook] || OTHER;
        const up = r.views - r.videos;
        return (
          <div key={r.hook} className={`pair-r${onRow ? ' clk' : ''}`} {...rowProps(onRow, () => onRow(r))}>
            <span className="pair-l"><Dot c={c} />{r.hook}<small>{fmt(r.perVideo)} median views{Math.abs(up) >= 3 ? ` · ${up > 0 ? 'over' : 'under'}-delivers` : ''}</small></span>
            <div className="pair-b">
              <s><u style={{ width: `${(100 * r.videos) / mx}%`, background: `color-mix(in srgb, ${c} 32%, var(--panel))` }} title={`${a}: ${r.videos}%`} /><em>{r.videos}%</em></s>
              <s><u style={{ width: `${(100 * r.views) / mx}%`, background: c }} title={`${b}: ${r.views}%`} /><em>{r.views}%</em></s>
            </div>
          </div>
        );
      })}
    </div>
  );
}

const Card = ({ title, lead, children, className = '' }) => (
  <section className={`icard ${className}`}>
    {title && <h3>{title}</h3>}
    {lead && <p className="ilead">{lead}</p>}
    {children}
  </section>
);

function Section({ id, title, lead, logos, children }) {
  return (
    <section className="isec" id={id}>
      <header><h2>{logos && <Logos ks={logos} />}{title}</h2>{lead && <p>{lead}</p>}</header>
      {children}
    </section>
  );
}

const Quote = ({ slug, line, tag, meta, url }) => (
  <li className="iq">
    <Who name={NAMES[slug] || slug} />
    <p>“{line}”</p>
    <div className="iq-m"><span className="itag"><Dot c={HOOK_COLOR[tag] || OTHER} />{tag}</span>{meta}{url && <a href={url} target="_blank" rel="noopener" className="lnk">Open<Icon n="ext" size={12} /></a>}</div>
  </li>
);

const okColor = (v) => (v >= 70 ? '#2F9E44' : v >= 30 ? '#E67700' : '#E03131');
const okLabel = (v) => (v >= 70 ? 'Solid' : v >= 30 ? 'Partial' : 'Thin');

export default function Insights() {
  const [data, err] = useAllBrands();
  const A = useMemo(() => (data ? analyse(data, NAMES, 'grt') : null), [data]);
  const [ev, setEv] = useState(null); // the evidence panel's slice, or null
  if (err) return <div className="empty"><b>Couldn’t load the research data</b>{err}</div>;
  if (!A) return <div className="skel" style={{ height: 480 }} aria-busy="true" />;
  const Y = A.youtube, M = A.meta, S = A.search, C = A.creators;

  return (
    <>
      <div className="phead">
        <div>
          <small className="eyebrow">Insights · 9 jewellers · Meta, Google, YouTube and Instagram</small>
          <h1>What the ads say, and what works</h1>
          <p>Hooks, language, search targeting, creator sizes and channel mix, each with the learning it supports. Counts of ads and views, not spend.</p>
        </div>
      </div>
      <nav className="itoc" aria-label="Sections">{SECTIONS.map(([id, l]) => <a key={id} href={`#${id}`}>{l}</a>)}</nav>

      <Section id="learn" title="Key learnings" lead="Each one is worked out from the data below; the number is the evidence.">
        <div className="ilearn">
          {A.learn.map((l, i) => (
            <button key={i} type="button" className="icard il clk" style={{ '--c': AREA_COLOR[l.area] || 'var(--ink)' }} onClick={() => l.ev && setEv(l.ev)} disabled={!l.ev}>
              <small><Logos ks={AREA_LOGO[l.area]} />{l.area}</small><b>{l.big}</b><p>{l.text}</p>
              {l.ev && <span className="il-go">See the evidence <Icon n="right" size={13} /></span>}
            </button>
          ))}
        </div>
      </Section>

      <Section id="youtube" logos={["yt"]} title="YouTube: what the first seconds say" lead={`${(Y.share.reduce((a, x) => a + x.n, 0)).toLocaleString('en-IN')} ad videos, sorted by what they open with (the transcript’s first line, or the title when there’s no speech).`}>
        <div className="igrid g2">
          <Card title="Openings: share of videos against share of views" lead="When the full bar is longer than the pale one, that opening earns more than its share of views.">
            <PairBars rows={Y.share.filter((x) => x.hook !== 'Other')} onRow={(r) => setEv({ src: 'yt', hook: r.hook, title: `YouTube videos opening on “${r.hook}”` })} />
          </Card>
          <Card title="Video length against median views" lead="Median views per video, by length.">
            <Bars onRow={setEv} color={AREA_COLOR.YouTube} rows={Y.length.map((x) => ({ name: x.name, value: x.median, sub: `${x.videos.toLocaleString('en-IN')} videos`, ev: { src: 'yt', len: x.name, title: `YouTube videos ${x.name} long` } }))} />
          </Card>
        </div>
        <Card title="Opening mix by brand" lead="Read across a row: where each brand’s YouTube openings go. The strongest cell is in bold."><MixGrid rows={Y.byBrand} cats={HOOK_NAMES} colors={HOOK_COLOR} onCell={(b, c) => setEv({ src: 'yt', slug: slugOf(b), hook: c, title: `${b} YouTube videos opening on “${c}”` })} /></Card>
        <Card title="The most-watched ad openings">
          <ul className="iqs">{Y.top.map((x, i) => <Quote key={i} slug={x.slug} line={x.line} tag={x.hook} url={x.url}
            meta={<span>{fmt(x.views)} views{x.lang && !/^[-—]/.test(x.lang) ? ` · ${x.lang}` : ''}{x.secs ? ` · ${x.secs}s` : ''}</span>} />)}</ul>
        </Card>
      </Section>

      <Section id="language" logos={["yt"]} title="Language: what gets made against what gets watched" lead="YouTube ad videos with speech, by spoken language. Languages with fewer than 20 videos are left out.">
        <Card title="Share of videos against share of views, by language" lead="Regional videos are numerous; check whether they are watched.">
          <PairBars rows={A.lang} color={AREA_COLOR.Language} onRow={(r) => setEv({ src: 'yt', lang: r.hook, title: `${r.hook} YouTube ad videos` })} />
        </Card>
      </Section>

      <Section id="meta" logos={["fb", "ig"]} title="Facebook & Instagram: openings, formats, offers and funnel" lead="The first line of each Meta ad. An ad still live after 60 days is one the brand keeps paying for.">
        <div className="igrid g2">
          <Card title="Which openings brands keep running" lead="Share of each opening’s ads still live after 60+ days.">
            <Bars onRow={setEv} rows={[...M.proven].sort((a, b) => b.proven - a.proven).map((x) => ({ name: x.hook, value: x.proven, color: HOOK_COLOR[x.hook], sub: `${x.n} ads · median ${x.medianDays} days`, ev: { src: 'meta', hook: x.hook, title: `Meta ads opening on “${x.hook}”`, sort: 'days' } }))} unit="%" fmtv={(v) => v} />
          </Card>
          <Card title="Longest-running live ads" lead="Proven creatives: still live, longest first.">
            <ul className="iqs tight">{M.longest.slice(0, 4).map((x, i) => <Quote key={i} slug={x.slug} line={x.line} tag={x.hook} meta={<span>{x.days} days · {x.format}</span>} />)}</ul>
          </Card>
        </div>
        <Card title="Opening mix by brand" lead="Read across a row: where each brand’s Meta openings go. The strongest cell is in bold."><MixGrid rows={M.byBrand} cats={HOOK_NAMES} colors={HOOK_COLOR} onCell={(b, c) => setEv({ src: 'meta', slug: slugOf(b), hook: c, title: `${b} Meta ads opening on “${c}”`, sort: 'days' })} /></Card>
        <div className="igrid g2">
          <Card title="How long each format stays live" lead="Median days running. Short means brands replace it often.">
            <Bars onRow={setEv} color={AREA_COLOR.Meta} rows={A.formats.map((f) => ({ name: f.name, value: f.value, sub: `${f.n.toLocaleString('en-IN')} ads`, ev: { src: 'meta', format: f.name, title: `${f.name} Meta ads`, sort: 'days' } }))} unit=" days" fmtv={(v) => v} />
          </Card>
          <Card title="How deep the stated offers go" lead="Median discount in ads that state a %. Only brands with 8+ such ads.">
            <Bars onRow={setEv} color={AREA_COLOR.Offers} rows={A.offers.map((o) => ({ name: o.name, value: o.value, sub: `${o.n} ads · up to ${o.max}%`, ev: { src: 'meta', slug: slugOf(o.name), offer: true, title: `${o.name} Meta ads that state a discount`, sort: 'offer' } }))} unit="%" fmtv={(v) => v} />
          </Card>
        </div>
        <Card title="Where Meta ads send people" lead="Share of each brand’s Meta ads by landing destination."><MixGrid rows={A.funnel} cats={[...FUNNEL, 'Homepage']} colors={{ ...FUNNEL_COLOR, Homepage: OTHER }} onCell={(b, c) => setEv({ src: 'meta', slug: slugOf(b), landing: c, title: `${b} Meta ads sending people to: ${c}` })} /></Card>
      </Section>

      <Section id="search" logos={["google"]} title="Google search: how they target" lead={`${S.n.toLocaleString('en-IN')} search ads. What each brand’s headlines and descriptions lead with, the cities they name and the phrases they bid on.`}>
        <Card title="What search ads promise, by brand" lead="Share of each brand’s search ads mentioning each angle. One ad can mention several.">
          <HeatGrid hue={AREA_COLOR['Google search']} brands={S.intent.map((x) => x.name)} cats={INTENTS.map(([k]) => k)} value={(b, c) => S.intent.find((x) => x.name === b)?.[c]}
            onCell={(b, c) => setEv({ src: 'search', slug: slugOf(b), intent: c, title: `${b} search ads mentioning ${c.toLowerCase()}` })}
            note={`Ads per brand: ${S.intent.map((x) => `${x.name} ${x.n}`).join(' · ')}.`} />
        </Card>
        <div className="igrid g2">
          <Card title="Phrases that repeat in headlines" lead="Two-word phrases, brand names removed. Repeats signal the terms they bid on.">
            <Bars onRow={setEv} color={AREA_COLOR['Google search']} rows={S.phrases.map((p) => ({ ...p, ev: { src: 'search', phrase: p.name, title: `Search ads with “${p.name}” in the headline` } }))} />
          </Card>
          <Card title="Cities named in search ads" lead="Local targeting written into the ad itself.">
            <Bars onRow={setEv} color={AREA_COLOR['Google search']} rows={S.cities.map((c) => ({ name: c.name, value: c.ads, sub: c.brands.join(', '), ev: { src: 'search', city: c.name, title: `Search ads naming ${c.name}` } }))} />
          </Card>
        </div>
        <Card title="Search ads that have run the longest" lead="Days between first and last seen; long-lived ads are the ones worth copying.">
          <ul className="iqs">{S.lasting.map((x, i) => <Quote key={i} slug={x.slug} line={x.head} tag="Search" meta={<span>{x.days} days · {x.creatives} creatives</span>} />)}</ul>
        </Card>
      </Section>

      <Section id="creators" logos={["ig"]} title="Instagram creators by size" lead="Creators on each brand’s own feed, grouped by follower count. Boosted = the post’s reach is far above the creator’s normal, a sign of paid media.">
        <Card title="Creator sizes by brand"><StackBars rows={C.byBrand} top={5} order={TIERS} colors={TIER_COLOR} bars /></Card>
        <div className="itiers">
          {C.tiers.map((t) => (
            <div key={t.tier} className="icard tier">
              <div className="tier-h"><span className="tier-sw" style={{ background: TIER_COLOR[t.tier] }} /><b>{t.tier}</b><small>{t.range}</small></div>
              <dl className="tier-k">
                <div><dt>Creators</dt><dd>{t.creators}</dd></div>
                <div><dt>Posts</dt><dd>{t.posts}</dd></div>
                <div><dt>Median views</dt><dd>{fmt(t.medianViews)}</dd></div>
                <div><dt>Median ER</dt><dd title={t.posts < 10 ? 'Too few posts for a reliable rate' : undefined}>{t.medianER != null && t.posts >= 10 ? `${t.medianER}%` : '–'}</dd></div>
                <div><dt>Look boosted</dt><dd>{t.boosted}%</dd></div>
              </dl>
              <div className="tier-s"><small>What they post about</small>
                {t.hooks.map((h) => <div key={h.hook} className="mini"><span><Dot c={HOOK_COLOR[h.hook] || OTHER} />{h.hook}</span><s><u style={{ width: `${h.share}%`, background: HOOK_COLOR[h.hook] || OTHER }} /></s><em>{h.share}%</em></div>)}
              </div>
              {t.langs.length > 0 && <div className="tier-s"><small>Language</small><p>{t.langs.map((l) => `${l.lang} ${l.share}%`).join(' · ')}</p></div>}
              {t.example && <div className="tier-s"><small>Top post</small><p className="tier-q">“{t.example.line}”</p><p className="muted small">{t.example.creator} · {fmt(t.example.views)} views</p></div>}
              {t.posts < 10 && <p className="muted small">Only {t.posts} posts: read as a hint, not a pattern.</p>}
              {t.posts > 0 && <button type="button" className="btn tier-go" onClick={() => setEv({ src: 'posts', tier: t.tier, title: `${t.tier} creator posts (${t.range})` })}>See the {t.posts} posts<Icon n="right" size={13} /></button>}
            </div>
          ))}
        </div>
      </Section>

      <Section id="mix" logos={["meta", "google", "yt"]} title="Where the paid media goes" lead="Each brand’s ads by channel: live Meta ads and Google ads seen. Counts, not spend.">
        <Card><StackBars rows={A.mix.byBrand} top={5} order={CHANNELS} colors={CHANNEL_COLOR} icons={CHANNEL_LOGO} bars /></Card>
      </Section>

      <Section id="trust" title="How much to trust this" lead="Coverage of the fields each section leans on. Read thin sections as direction, not proof.">
        <div className="itrust">
          {A.quality.map((q) => (
            <div key={q.area} className="icard tq">
              <div className="tq-h"><b>{q.area}</b><span className="tq-badge" style={{ color: okColor(q.ok), borderColor: okColor(q.ok) }}>{okLabel(q.ok)}</span></div>
              <s className="tq-m" role="img" aria-label={`${q.ok}% coverage`}><u style={{ width: `${q.ok}%`, background: okColor(q.ok) }} /></s>
              <p>{q.text}</p>
            </div>
          ))}
        </div>
        <p className="muted small">{`Openings are sorted by keywords in the first line (price or offer, festival, store, trust, story, product). Creator sizes: ${TIERS.map((t) => `${t} ${TIER_RANGE[t]}`).join(', ')}. Neither Meta nor Google publishes spend or impressions for these ads.`}</p>
      </Section>
      {ev && <Evidence ev={ev} raw={A.raw} names={NAMES} onClose={() => setEv(null)} />}
    </>
  );
}

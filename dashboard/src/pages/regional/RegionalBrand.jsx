import { useState } from 'react';
import { NavLink, Navigate, useParams, Link } from 'react-router-dom';
import { useJSON, useScripts, nf, slug } from '../../lib/data';
import { REGIONAL_BRANDS, REG_VIEWS, logoFor } from '../../lib/nav';
import { BrandStrategy } from '../intel/Intel';
import { Avatar, Empty, Kpis, Loading, Logo, Seg, Icon } from '../../components/ui';
import DataTable, { PlainTable } from '../../components/DataTable';

const short = (n) => (n == null ? '–' : n >= 1e7 ? (n / 1e7).toFixed(1) + ' Cr' : n >= 1e5 ? (n / 1e5).toFixed(1) + ' L' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'K' : String(n));
const Sec = ({ title, lead, children }) => <section className="section"><h2>{title}</h2>{lead && <p className="lead">{lead}</p>}{children}</section>;
const verdict = (v) => {
  if (!v) return '–';
  const k = /likely/i.test(v) ? 'boost' : /possibly/i.test(v) ? 'viral' : /outperf/i.test(v) ? 'live' : 'quiet';
  return <span className={`tag ${k}`}>{v}</span>;
};
function NBars({ list }) {
  // Placeholder buckets in the source ("— no speech —", "— not downloaded —") aren't categories; note them under the bars.
  const real = list.filter((x) => !/^—/.test(x.name)), other = list.filter((x) => /^—/.test(x.name));
  const t = Math.max(1, ...real.map((x) => x.value));
  if (!real.length) return <p className="muted">No data.</p>;
  return (
    <>
      <div className="bars">{real.map((x) => <div key={x.name}><em><span>{x.name}</span><span>{nf(x.value)}</span></em><s><u style={{ width: `${Math.round((100 * x.value) / t)}%` }} /></s></div>)}</div>
      {other.length > 0 && <p className="muted small" style={{ marginTop: 12 }}>Not counted: {other.map((x) => `${nf(x.value)} ${x.name.replace(/—/g, '').trim()}`).join(', ')}.</p>}
    </>
  );
}
const Box = ({ title, children }) => <div className="card"><h3>{title}</h3><div style={{ marginTop: 12 }}>{children}</div></div>;
const PB = [['positioning', 'Positioning'], ['language', 'Regional-language approach'], ['messaging', 'Core messaging'], ['offers', 'Hero offers'], ['festivals', 'Festival calendar'], ['cta', 'CTA and conversion path'], ['creators', 'Creators and celebrities']];

function Summary({ b, D, base }) {
  const [lang, setLang] = useState('All');
  const s = b.stats, F = b.fields;
  const ex = b.examples.filter((e) => lang === 'All' || e.language === lang);
  return (
    <>
      <Sec title="Research notes" lead="Taken from the raw data for this brand."><div className="card"><ul className="clean">{D.notes.map((x, i) => <li key={i}>{x}</li>)}</ul></div></Sec>
      <Sec title="Playbook" lead="How the brand speaks, what it offers and how it converts.">
        <div className="grid g2">{PB.map(([k, h]) => <div className="card" key={k}><h3>{h}</h3><p style={{ margin: '8px 0 0', color: 'var(--ink-2)', lineHeight: 1.6 }}>{F[k]}</p></div>)}</div>
      </Sec>
      <Sec title="In numbers" lead="Counts of Meta ads. Neither platform publishes spend or reach for Indian commercial ads.">
        <div className="grid g2">
          <Box title="Meta ad themes"><NBars list={b.themes} /></Box><Box title="Meta CTA buttons"><NBars list={b.ctas} /></Box>
          <Box title="Where Meta ads send people"><NBars list={b.landing} /></Box><Box title="YouTube ads by spoken language"><NBars list={b.yt_languages} /></Box>
        </div>
      </Sec>
      <Sec title="Best regional examples" lead="The highest-reach Tamil and Telugu ads. Every ad is listed in the other views.">
        <div style={{ marginBottom: 12 }}><Seg value={lang} onChange={setLang} options={[['All', 'All'], ['Tamil', 'Tamil'], ['Telugu', 'Telugu']]} /></div>
        <div className="card">{ex.length ? ex.map((e, i) => (
          <div className="ex" key={i}>
            <div className="row" style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', fontSize: 12.5, color: 'var(--muted)' }}>
              <span className="tag">{e.language}</span><span className="tag quiet">{e.channel}</span>{e.title && <span>{e.title}</span>}{e.views != null && <span>{nf(e.views)} views</span>}
              {e.url && <a className="lnk" href={e.url} target="_blank" rel="noopener">Open<Icon n="ext" size={13} /></a>}
            </div>
            <p>{e.english}</p>{e.original && <p className="orig">{e.original}</p>}
          </div>
        )) : <p className="muted">No transcribed {lang === 'All' ? '' : `${lang} `}ads for this brand.</p>}</div>
      </Sec>
    </>
  );
}

function Meta({ D }) {
  const m = D.meta, ix = (c) => m.cols.indexOf(c), R = m.rows;
  const days = R.map((r) => r[ix('Days Running')]).filter((x) => x != null).sort((a, b) => a - b);
  return (
    <>
      <Kpis items={[[nf(R.length), 'Meta ads', `${nf(R.filter((r) => r[ix('Status')] === 'Active').length)} active`, <Logo k="meta" />],
        [nf(R.filter((r) => /Tamil|Telugu/.test((r[ix('Caption Language')] || '') + (r[ix('Spoken Language (video)')] || ''))).length), 'In Tamil / Telugu', 'caption or speech'],
        [nf(R.filter((r) => r[ix('Creator Partnership')] === 'Yes').length), 'Creator-partnership ads'],
        [`${days.length ? days[days.length >> 1] : '–'} days`, 'Median days running', `longest ${days.length ? days[days.length - 1] : '–'}`]]} />
      {D.meta_creators.length > 0 && (
        <Sec title="Creators in Meta partnership ads" lead={'"<Creator> with <Brand>" ads in the Meta Ad Library.'}>
          <PlainTable t={{ cols: ['Creator page', 'Ads', 'Active', 'First started', 'Longest run (days)'], rows: [...D.meta_creators].sort((a, b) => b.ads - a.ads).map((x) => [x.page, x.ads, x.active, x.first, x.longest]) }} />
        </Sec>
      )}
      <Sec title="Every Meta ad" lead="Longest-running first. Open a row for the full caption, transcript, UTM and landing URL.">
        <DataTable cols={m.cols} rows={R} label="ads" defaultSort="Days Running"
          show={['Status', 'Started', 'Days Running', 'Format', 'Caption Language', 'Spoken Language (video)', 'Hook (first line)', 'CTA Button', 'Landing Page Type', 'Offer %', 'Festival', 'Ad Library Link']}
          num={['Days Running', 'Offer %']} clip={['Hook (first line)']} link="Ad Library Link"
          filters={['Status', 'Format', 'Caption Language', 'Spoken Language (video)', 'CTA Button', 'Festival', 'Creator Partnership']} />
      </Sec>
    </>
  );
}

function Creators({ D }) {
  const C = D.creators, P = D.posts;
  const vc = {}; P.rows.forEach((r) => { const v = r[P.cols.indexOf('Boost Verdict')]; vc[v] = (vc[v] || 0) + 1; });
  const cols = ['Creator', 'Tier', 'Followers', 'Collab posts', 'Total views', 'Top post views', 'Avg ER %', 'Avg like/view %', 'Usual views (baseline)', 'Best lift vs usual (x)', 'Usual ER %', 'Hit rate %', 'Verdicts', 'Languages', 'First collab', 'Last collab', 'Brand handle(s)'];
  const rows = C.map((x) => [x.creator, x.tier, x.followers, x.posts, x.views, x.top_views, x.er, x.ltv, x.normal_views, x.lift, x.normal_er, x.hit,
    Object.entries(x.verdicts).map(([k, v]) => `${k}${v > 1 ? ` ×${v}` : ''}`).join(', '), x.langs.filter((l) => l !== '-').join(', '), x.first, x.last, x.handles.join(', ')]);
  return (
    <>
      <Kpis items={[[nf(C.length), 'Creators', `${nf(P.rows.length)} collab posts`, <Logo k="ig" />], [short(C.reduce((s, x) => s + (x.views || 0), 0)), 'Views on collab posts'],
        [nf(vc['Likely boosted'] || 0), 'Likely boosted', `${nf(vc['Possibly boosted'] || 0)} possibly`], [nf((vc.Organic || 0) + (vc['Organic outperformance'] || 0)), 'Organic', `${nf(vc['Organic outperformance'] || 0)} beat their usual`]]} />
      <Sec title="Creators" lead="One row per creator. Boost verdict compares a post's views and like rate with that creator's own last 10 reels.">
        <DataTable cols={cols} rows={rows} label="creators" defaultSort="Total views"
          show={['Creator', 'Tier', 'Followers', 'Collab posts', 'Total views', 'Avg ER %', 'Usual views (baseline)', 'Best lift vs usual (x)', 'Verdicts', 'Languages']}
          num={['Followers', 'Collab posts', 'Total views', 'Avg ER %', 'Usual views (baseline)', 'Best lift vs usual (x)']} filters={['Tier', 'Languages']}
          fmt={{ Creator: (v) => <a className="lnk" style={{ color: 'var(--ink)', fontWeight: 600 }} href={`https://www.instagram.com/${String(v).replace('@', '')}/`} target="_blank" rel="noopener" onClick={(e) => e.stopPropagation()}>{v}</a>,
            Verdicts: (v) => <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>{String(v || '').split(', ').filter(Boolean).map((t) => <span key={t}>{verdict(t)}</span>)}</div> }} />
      </Sec>
      <Sec title="Every collab post" lead="Every Instagram post the brand co-authored with a creator, with the boost reasoning and transcript.">
        <DataTable cols={P.cols} rows={P.rows} label="posts" defaultSort="Views"
          show={['Post Date', 'Creator', 'Followers', 'Boost Verdict', 'Views', 'Likes', 'Comments', 'ER %', 'Creator Normal Views', 'Views vs Normal (x)', 'Lang', 'Post Link']}
          num={['Followers', 'Views', 'Likes', 'Comments', 'ER %', 'Creator Normal Views', 'Views vs Normal (x)']} link="Post Link" filters={['Boost Verdict', 'Lang', 'Creator']} fmt={{ 'Boost Verdict': verdict }} />
      </Sec>
      {D.creator_ads?.rows?.length > 0 && (
        <Sec title="Paid creator-partnership ads: transcripts" lead={'Every "<Creator> with <Brand>" ad in the Meta Ad Library, with what the creator says in the original language and in English.'}>
          <DataTable cols={D.creator_ads.cols} rows={D.creator_ads.rows} label="ads" show={['Creator Page', 'Status', 'Started', 'Days Running', 'Spoken Language', 'Video Transcript (English)', 'CTA', 'Ad Library Link']}
            num={['Days Running']} clip={['Video Transcript (English)']} link="Ad Library Link" filters={['Creator Page', 'Spoken Language', 'Status']} />
        </Sec>
      )}
      {D.th_er && (
        <Sec title="Regional reels against each creator's usual" lead="Engagement benchmark against each creator's last 10 reels.">
          <DataTable cols={D.th_er.cols} rows={D.th_er.rows} label="reels" show={['Post Date', 'Creator(s)', 'Language', 'Views', 'Likes', 'Comments', 'ER %', "This Post vs Creator's Usual (x)", 'In Simple Words', 'Post Link']}
            num={['Views', 'Likes', 'Comments', 'ER %']} clip={['In Simple Words']} link="Post Link" />
        </Sec>
      )}
    </>
  );
}

function Google({ D }) {
  const sum = (t, from = 1, to) => (t.rows.length ? t.cols.slice(from, to).map((c, i) => ({ name: c, value: t.rows.reduce((s, r) => s + (+r[i + from] || 0), 0) })).filter((x) => x.value).sort((a, b) => b.value - a.value) : []);
  const months = D.g_month.rows.length ? D.g_month.cols.slice(1).map((c, i) => [c, D.g_month.rows.reduce((s, r) => s + (+r[i + 1] || 0), 0)]) : [];
  const mx = Math.max(1, ...months.map((m) => m[1]));
  return (
    <>
      <Sec title="Google Ads Transparency overview" lead="Searched by the brand's website, so agency-run ads are included."><PlainTable t={D.g_overview} /></Sec>
      <div className="grid g2" style={{ marginTop: 14 }}>
        <Box title="Ad type mix, all ads"><NBars list={sum(D.g_mix, 1, -1)} /></Box>
        <Box title="YouTube ads by spoken language"><NBars list={sum(D.g_lang)} /></Box>
      </div>
      {months.length > 0 && <div className="card" style={{ marginTop: 14 }}><h3>New Google ads per month</h3>
        <div className="vbars">{months.map(([m, v]) => <div key={m} title={`${m}: ${v}`}><i style={{ height: `${Math.max(2, (100 * v) / mx)}%` }} /><span>{String(m).slice(2)}</span></div>)}</div></div>}
      <Sec title="Themes, % of ads"><PlainTable t={D.g_themes} /></Sec>
      <Sec title="Themes, % of live ads"><PlainTable t={D.g_themes_live} /></Sec>
      <Sec title="Who pays for the ads"><PlainTable t={D.g_agencies} /></Sec>
      <Sec title="Every YouTube video ad" lead="Unique videos used in Google ads, with spoken language, views and the transcript.">
        <DataTable cols={D.yt.cols} rows={D.yt.rows} label="videos" defaultSort="Views" show={['YouTube title', 'Spoken language', 'Views', 'Length (sec)', 'Ad creatives using it', 'First shown', 'Last shown', 'Live (≤7 days)', 'YouTube URL']}
          num={['Views', 'Length (sec)', 'Ad creatives using it']} clip={['YouTube title']} link="YouTube URL" filters={['Spoken language', 'Live (≤7 days)', 'Themes']} />
      </Sec>
      <Sec title="Every search and shopping ad" lead={'Deduplicated by ad text. "Creatives" counts the Google creatives using that exact text.'}>
        <DataTable cols={D.search.cols} rows={D.search.rows} label="ads" defaultSort="Creatives" show={['Ad text', 'Creatives', 'Type', 'Themes', 'First shown', 'Last shown', 'Live creatives', 'Paid by']}
          num={['Creatives', 'Live creatives']} clip={['Ad text', 'Themes']} filters={['Type', 'Themes', 'Paid by']} />
      </Sec>
      <Sec title="Every display ad" lead="Text read from the banner, deduplicated.">
        <DataTable cols={D.display.cols} rows={D.display.rows} label="ads" show={['Ad text', 'Creatives', 'Themes', 'First shown', 'Last shown', 'Text quality', 'Transparency link']}
          num={['Creatives']} clip={['Ad text', 'Themes']} link="Transparency link" filters={['Themes', 'Text quality']} />
      </Sec>
      <Sec title="Google Maps and local store ads" lead="Which showrooms are promoted on Maps.">
        <DataTable cols={D.maps.cols} rows={D.maps.rows} label="stores" show={['Store / location', 'Ads', 'First shown', 'Last shown', 'Ad text']} num={['Ads']} clip={['Ad text']} />
      </Sec>
    </>
  );
}

function Boosted({ D }) {
  return (
    <>
      <Sec title="YouTube benchmark" lead={'From the third-party YouTube audit: channel mean against median views. "Boosted" is inferred from views far above the channel median, not confirmed paid media.'}>
        <PlainTable t={{ cols: D.ya_bench_cols, rows: D.ya_bench }} />
      </Sec>
      <Sec title="Every boosted Tamil and Telugu campaign" lead="Ranked by views. Open a row for the transcript and translation.">
        <DataTable cols={D.ya.cols} rows={D.ya.rows} label="campaigns" show={['Rank', 'Language', 'Campaign Title', 'Format', 'View Count', 'Multiplier (vs Median)', 'Campaign Focus', 'YouTube URL']}
          num={['Rank', 'View Count']} clip={['Campaign Title', 'Campaign Focus']} link="YouTube URL" filters={['Language', 'Format', 'Campaign Focus']} />
      </Sec>
    </>
  );
}

export default function RegionalBrand() {
  const { brand: bs, view } = useParams();
  const meta = REGIONAL_BRANDS.find((x) => x.slug === bs);
  const { ready } = useScripts(['regional.js']);
  const { data: D, error } = useJSON(meta ? `regional-data/${bs}.json` : null);
  if (!meta) return <Empty title="Brand not found">Pick a brand from the sidebar.</Empty>;
  if (!view || view === 'summary') return <Navigate to={`/regional/${bs}/strategy`} replace />; // Summary merged into Strategy
  if (error) return <Empty title="Couldn't load this brand">{error}</Empty>;
  if (!ready || !D) return <Loading />;
  const b = window.REGIONAL.brands.find((x) => slug(x.name) === bs);
  const base = `/regional/${bs}`;
  const cnt = { meta: D.meta.rows.length, creators: D.creators.length, google: D.yt.rows.length + D.search.rows.length + D.display.rows.length + D.maps.rows.length, boosted: D.ya.rows.length };
  return (
    <>
      <div className="phead">
        <div className="who"><Avatar src={logoFor(bs)} name={b.name} size="lg" />
          <div><h1>{b.name}</h1><p>{b.approach} · {b.message}. Hero offer: {b.hero}.</p></div></div>
      </div>
      <nav className="tabsbar" aria-label={`${b.name} views`}>
        {REG_VIEWS.map(([k, l]) => <NavLink key={k} to={`${base}/${k}`} className={({ isActive }) => (isActive ? 'on' : '')}>{l}{cnt[k] != null && <span className="tabn">{nf(cnt[k])}</span>}</NavLink>)}
      </nav>
      {view === 'strategy' && <><BrandStrategy /><Summary b={b} D={D} base={base} /></>}
      {view === 'meta' && <Meta D={D} />}
      {view === 'creators' && <Creators D={D} />}
      {view === 'google' && <Google D={D} />}
      {view === 'boosted' && <Boosted D={D} />}
    </>
  );
}

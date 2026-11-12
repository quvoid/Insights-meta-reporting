import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useJSON } from '../../lib/data';
import { Empty, Icon, Loading, Seg } from '../../components/ui';
import { PlainTable } from '../../components/DataTable';
import { BoostChart, CalendarHeat, FunnelChart } from '../intel/charts';
import { Block, HeatGrid, OfferRange, RankBars, Sparks, StackBars, Who, brandOf, col, fmt, partsOf, pivot } from './viz';

function useData() {
  const c = useJSON('regional-data/cross.json');
  const i = useJSON('regional-data/intel.json');
  return { C: c.data, I: i.data, error: c.error || i.error };
}

/** Column of brand b in a meta_matrix, matching by slug (tables spell brands differently). */
const bcol = (m, b) => m.cols.findIndex((c) => brandOf(c).slug === brandOf(b).slug);
const drop = (t, ...cs) => ({ cols: t.cols.filter((c) => !cs.includes(c)), rows: t.rows.map((r) => r.filter((_, k) => !cs.includes(t.cols[k]))) });

/** Meta matrix share: category count ÷ the brand's total live Meta ads, as %. */
function metaShare(C) {
  const tot = {};
  C['Meta summary'].rows.forEach((r) => { tot[brandOf(r[0]).slug] = r[col(C['Meta summary'], 'Total ads')]; });
  return (m) => (b, c) => {
    const j = bcol(m, b); const row = m.rows.find((r) => r[0] === c);
    const t = tot[brandOf(b).slug];
    return row && t && j >= 0 ? (100 * (row[j + 1] || 0)) / t : 0;
  };
}
const sum = (r) => r.slice(1).reduce((s, v) => s + (v || 0), 0);
const catsOf = (m, n = 10) => m.rows.slice().sort((a, b) => sum(b) - sum(a)).slice(0, n).map((r) => r[0]);
const brandOrder = (C) => C['Meta summary'].rows.map((r) => r[0]);
const VERDICTS = ['Likely Boosted', 'Possibly Boosted', 'Organic Outperformance', 'Organic', 'Not Enough Data'];

function Payers({ t }) {
  const by = {};
  t.rows.forEach((r) => { (by[r[0]] = by[r[0]] || []).push({ who: r[1], ads: r[2], live: r[3], share: r[6] }); });
  return (
    <div className="payers">
      {Object.entries(by).map(([b, ps]) => {
        const token = brandOf(b).name.split(' ')[0].toLowerCase();
        const main = ps.slice().sort((x, y) => y.share - x.share);
        const agencyShare = main.filter((p) => !p.who.toLowerCase().includes(token)).reduce((s, p) => s + p.share, 0);
        return (
          <div className="payer-r" key={b}>
            <div className="payer-h"><Who name={b} /><span className={`tag ${agencyShare > 50 ? 'conf' : 'quiet'}`}>{agencyShare > 50 ? 'Agency-run' : 'In-house'}</span></div>
            <div className="payer-l">{main.slice(0, 5).map((p) => (
              <span key={p.who} className={p.who.toLowerCase().includes('schbang') ? 'sch' : ''} title={`${p.ads.toLocaleString('en-IN')} ads, ${p.live} live`}>
                <s><u style={{ width: `${Math.max(3, p.share)}%` }} /></s><b>{p.who}</b><em>{p.share < 1 ? '<1' : Math.round(p.share)}%</em>
              </span>
            ))}</div>
          </div>
        );
      })}
    </div>
  );
}

function Campaigns({ I }) {
  return (
    <div className="camps">
      {I.brands.filter((b) => b.meta.campaigns.length).map((b) => (
        <div className="camp-r" key={b.slug}>
          <Who name={b.name} />
          <div>{b.meta.campaigns.slice(0, 7).map((c) => <code key={c.name} title={`${c.ads} live ads, first seen ${c.first}`}>{c.name}<em>{c.ads}</em></code>)}</div>
        </div>
      ))}
    </div>
  );
}

// ── Research write-up: every chapter leads with its finding, then the chart behind it ─────────
export function RegionalResearch() {
  const { C, I, error } = useData();
  if (error) return <Empty title="Couldn't load the research">{error}</Empty>;
  if (!C || !I) return <Loading />;
  const share = metaShare(C);
  const M = C.meta_matrix;
  const order = brandOrder(C);
  const months = C['New ads by month'].cols.slice(1);
  const from = months.length - 12;

  const CHART = [
    () => (
      <>
        <div className="grid g2">
          <div><h4 className="viz-h">Meta ads live</h4><RankBars rows={C['Meta summary'].rows.map((r) => ({ name: r[0], value: r[1] }))} /></div>
          <div><h4 className="viz-h">Google ads seen</h4><RankBars rows={C['Brand overview'].rows.map((r) => ({ name: r[0], value: r[2] }))} /></div>
        </div>
        <h4 className="viz-h">New Google ads per month, last 12 months</h4>
        <Sparks months={months.slice(from)} rows={C['New ads by month'].rows.map((r) => ({ name: r[0], values: r.slice(1 + from) }))} />
      </>
    ),
    () => (
      <div className="grid g2">
        <div><h4 className="viz-h">Campaign names in their ad links</h4><Campaigns I={I} /></div>
        <div><h4 className="viz-h">Google Maps store ads</h4><RankBars rows={C['Brand overview'].rows.map((r) => ({ name: r[0], value: r[col(C['Brand overview'], 'Google Maps / Local store ad')] }))} /></div>
      </div>
    ),
    () => <HeatGrid brands={order} cats={catsOf(M.Themes, 10)} value={share(M.Themes)} note="Share of each brand's live Meta ads that carry the theme. One ad can carry several; the outlined cell is that brand's lead theme." />,
    () => <OfferRange depth={C.offer_depth} />,
    () => (
      <>
        <HeatGrid brands={M.Festival.cols} cats={catsOf(M.Festival)} value={share(M.Festival)} note="Share of each brand's live Meta ads tagged with the festival." />
        <h4 className="viz-h">Google activity by month</h4>
        <div className="scroll-x"><CalendarHeat I={I} /></div>
      </>
    ),
    () => <StackBars rows={pivot(M.Format)} top={5} />,
    () => (
      <>
        <h4 className="viz-h first">CTA button</h4><StackBars rows={pivot(M['CTA Button'])} top={5} />
        <h4 className="viz-h">Where the ad sends people</h4><div className="scroll-x"><FunnelChart I={I} /></div>
      </>
    ),
    () => (
      <>
        <StackBars rows={partsOf(C['IG overview'], VERDICTS)} order={VERDICTS} />
        <h4 className="viz-h">Boosted against organic</h4><BoostChart I={I} />
      </>
    ),
    () => <Payers t={C.Agencies} />,
  ];

  const chapters = C.research.map((r, i) => {
    const h = r.h.replace(/^\d+\.\s*/, '');
    const k = h.indexOf(':');
    return {
      id: `ch${i + 1}`, kicker: k > 0 ? h.slice(0, k) : h,
      title: k > 0 ? h.slice(k + 1).trim().replace(/^./, (x) => x.toUpperCase()) : h,
      lead: r.p[0], more: r.p.slice(1), chart: CHART[i],
    };
  });
  const act = chapters[chapters.length - 1];

  return (
    <>
      <div className="phead">
        <div>
          <small className="eyebrow">Regional research · Tamil Nadu and AP/Telangana · 9 jewellers</small>
          <h1>How South India's jewellers advertise</h1>
          <p>2,623 Meta ads, 22,135 Google ads, 2,829 YouTube videos and 298 creator collabs. Each chapter leads with the finding, then the chart behind it.</p>
        </div>
        <div className="acts"><Link className="btn" to="/intel"><Icon n="pulse" />Executive brief</Link><Link className="btn" to="/regional/data"><Icon n="grid" />Cross-brand data</Link></div>
      </div>

      <nav className="toc" aria-label="Chapters">
        {chapters.map((c, i) => <a key={c.id} href={`#${c.id}`}><span>{String(i + 1).padStart(2, '0')}</span>{c.kicker}</a>)}
      </nav>

      {chapters.slice(0, -1).map((c, i) => (
        <article className="ins" id={c.id} key={c.id}>
          <div className="ins-card">
            <header><span className="ins-n">{String(i + 1).padStart(2, '0')}</span><div><small>{c.kicker}</small><h2>{c.title}</h2></div></header>
            <p className="ins-f">{c.lead}</p>
            {c.more.length > 0 && (
              <details className="more">
                <summary>Supporting detail · {c.more.length} {c.more.length === 1 ? 'point' : 'points'}</summary>
                <ul className="clean">{c.more.map((x, k) => <li key={k}>{x}</li>)}</ul>
              </details>
            )}
          </div>
          {c.chart && <div className="ins-card ins-c">{c.chart()}</div>}
        </article>
      ))}

      <section className="section" id={act.id}>
        <h2>{act.title}</h2>
        <p className="lead">The research turned into plays. The <Link to="/intel">executive brief</Link> has the reasoning and the numbers.</p>
        <div className="grid g3">
          {[act.lead, ...act.more].map((x, k) => {
            const cut = x.indexOf('. ');
            return (
              <div className="card act" key={k}>
                <span>{String(k + 1).padStart(2, '0')}</span>
                <h3>{cut > 0 ? x.slice(0, cut + 1) : x}</h3>
                {cut > 0 && <p>{x.slice(cut + 2)}</p>}
              </div>
            );
          })}
        </div>
      </section>
    </>
  );
}

// ── Cross-brand data: every table as a chart, the raw numbers one click away ─────────────────
function MetricRank({ t, metrics, unit = {} }) {
  const [m, setM] = useState(metrics[0]);
  return (
    <>
      <div className="chips filt">{metrics.map((x) => <button key={x} className={`chip${m === x ? ' on' : ''}`} onClick={() => setM(x)}>{x}</button>)}</div>
      <RankBars rows={t.rows.map((r) => ({ name: r[0], value: r[col(t, m)] }))} unit={unit[m] || ''} />
    </>
  );
}

function MetaTab({ C }) {
  const M = C.meta_matrix; const share = metaShare(C); const order = brandOrder(C);
  const mm = C.meta_month; const sp = M['Spoken Language (video)'];
  return (
    <>
      <Block title="Meta Ad Library at a glance" lead="Pick a measure to rank the brands." table={drop(C['Meta summary'], 'B')}>
        <MetricRank t={C['Meta summary']} metrics={['Total ads', 'Active now', 'Video', 'Creator partnership', 'Has offer / %', 'Non-English caption', 'Regional speech (English caption)']} />
      </Block>
      <Block title="Message themes" lead="Share of each brand's live ads that carry each theme. One ad can carry several." table={M.Themes} heat>
        <HeatGrid brands={order} cats={catsOf(M.Themes, 10)} value={share(M.Themes)} />
      </Block>
      <div className="grid g2">
        <Block title="Festival hooks" lead="Share of each brand's live ads tagged with a festival." table={M.Festival} heat>
          <HeatGrid brands={M.Festival.cols} cats={catsOf(M.Festival)} value={share(M.Festival)} />
        </Block>
        <Block title="Caption language" lead="Language of the ad text." table={M['Caption Language']} heat><StackBars rows={pivot(M['Caption Language'])} top={4} /></Block>
      </div>
      <Block title="Ad formats" table={M.Format} heat><StackBars rows={pivot(M.Format)} top={5} /></Block>
      {/* Six-column grids need the full width; side by side their headers wrap. */}
      <Block title="CTA button" table={M['CTA Button']} heat><StackBars rows={pivot(M['CTA Button'])} top={5} /></Block>
      <Block title="Where ads send people" table={M['Landing Page Type']} heat><StackBars rows={pivot(M['Landing Page Type'])} top={5} /></Block>
      <Block title="Spoken language in video ads" lead="Number of transcribed video ads per language. Covers the regional-messaging set only." table={sp} heat>
        <HeatGrid brands={order} cats={catsOf(sp, 9)} unit="" value={(b, c) => (bcol(sp, b) >= 0 && sp.rows.find((r) => r[0] === c)?.[bcol(sp, b) + 1]) || 0} />
      </Block>
      <Block title="Live ads by launch month" lead="When today's live ads first started. Meta drops ads once they stop, so older months look thinner than they were."
        table={{ cols: mm.cols, rows: mm.rows.slice().reverse() }} heat>
        <Sparks months={mm.rows.map((r) => r[0])} rows={mm.cols.map((b, j) => ({ name: b, values: mm.rows.map((r) => r[j + 1] || 0) }))} />
      </Block>
    </>
  );
}

function GoogleTab({ C }) {
  const [live, setLive] = useState('all');
  const mix = live === 'all' ? C['Ad type mix'] : C['Ad type mix (live)'];
  const th = live === 'all' ? C['Themes % (all ads)'] : C['Themes % (live ads)'];
  const months = C['New ads by month'].cols.slice(1); const from = months.length - 18;
  const toggle = <Seg value={live} onChange={setLive} options={[['all', 'All ads'], ['live', 'Live, last 7 days']]} />;
  return (
    <>
      <Block title="Google Ads Transparency at a glance" lead="Pick a measure to rank the brands."
        table={drop(C['Brand overview'], 'Top 5 themes (% of ads)', 'Top YouTube video', 'Spoken languages', 'Advertiser accounts', 'Sites')}>
        <MetricRank t={C['Brand overview']} unit={{ 'Live %': '%' }}
          metrics={['Total ads', 'Live now (≤7d)', 'Live %', 'Search / text ad', 'YouTube video', 'Google Maps / Local store ad', 'Unique YouTube videos', 'Total YouTube views', 'Median days running']} />
      </Block>
      <Block title="Ad type mix" lead="Search catches intent, YouTube builds reach, Maps sends people to a store." table={mix} aside={toggle}>
        <StackBars rows={partsOf(mix, mix.cols.slice(1, -1))} top={5} />
      </Block>
      <Block title="Message themes" lead="Share of each brand's Google ads that mention the theme." table={th} heat aside={toggle}>
        <HeatGrid brands={th.rows.map((r) => r[0])} cats={th.cols.slice(1)} value={(b, c) => th.rows.find((r) => r[0] === b)?.[col(th, c)] || 0} />
      </Block>
      <div className="grid g2">
        <Block title="YouTube ad languages" lead="Spoken language of each brand's video ads, where there is speech." table={C['Video languages']} heat>
          <StackBars rows={partsOf(C['Video languages'], C['Video languages'].cols.slice(1).filter((c) => !c.startsWith('—')))} top={5} />
        </Block>
        <Block title="Who pays for the ads" lead="The advertiser account behind each brand's Google ads." table={C.Agencies}><Payers t={C.Agencies} /></Block>
      </div>
      <Block title="New ads by month" lead="Last 18 months. Each line is scaled to its own peak, which is marked." table={C['New ads by month']} heat>
        <Sparks months={months.slice(from)} rows={C['New ads by month'].rows.map((r) => ({ name: r[0], values: r.slice(1 + from) }))} />
      </Block>
    </>
  );
}

function CreatorsTab({ C }) {
  const ig = C['IG overview']; const yb = C['YouTube benchmarks'];
  const mx = Math.max(...yb.rows.map((x) => x[2]));
  return (
    <>
      <div className="grid g2">
        <Block title="Creator collabs: boosted or organic" lead="Each collab post judged against the creator's own last 10 reels." table={ig}>
          <StackBars rows={partsOf(ig, VERDICTS)} order={VERDICTS} />
        </Block>
        <Block title="Unique creators" lead="Creators found on each brand's feed." table={ig}>
          <RankBars rows={ig.rows.map((r) => ({ name: r[0], value: r[col(ig, 'Unique Creators')], note: `${r[col(ig, 'Creator Collab Posts')]} posts` }))} />
        </Block>
      </div>
      <Block title="YouTube: average video against typical video" lead="A wide gap between the mean and the median means a few videos got heavy paid views. From a third-party audit." table={yb}>
        <div className="ybench">
          {yb.rows.slice().sort((a, b) => b[2] / Math.max(1, b[3]) - a[2] / Math.max(1, a[3])).map((r) => (
            <div className="yb-r" key={r[0]}>
              <Who name={r[0]} />
              <div className="yb-bars">
                <s><u style={{ width: `${(100 * r[2]) / mx}%` }} /><em>{fmt(r[2])} mean</em></s>
                <s className="lt"><u style={{ width: `${(100 * r[3]) / mx}%` }} /><em>{fmt(r[3])} median</em></s>
              </div>
              <p>{r[8]}<small>{r[6]} boosted campaigns · peak {fmt(r[7])} views · {r[1]}</small></p>
            </div>
          ))}
        </div>
      </Block>
    </>
  );
}

export function RegionalData() {
  const { C, I, error } = useData();
  const [tab, setTab] = useState('meta');
  if (error) return <Empty title="Couldn't load the data">{error}</Empty>;
  if (!C || !I) return <Loading />;
  return (
    <>
      <div className="phead">
        <div>
          <small className="eyebrow">Regional research</small>
          <h1>Cross-brand data</h1>
          <p>Every brand side by side, as charts. Switch any block to Table for the exact numbers.</p>
        </div>
        <div className="acts"><Link className="btn" to="/regional/research"><Icon n="text" />Research write-up</Link></div>
      </div>
      <div className="tabrow">
        <Seg value={tab} onChange={setTab} options={[['meta', 'Meta'], ['google', 'Google & YouTube'], ['creators', 'Creators'], ['qc', 'Data quality']]} />
      </div>
      <div className="vstack">
        {tab === 'meta' && <MetaTab C={C} />}
        {tab === 'google' && <GoogleTab C={C} />}
        {tab === 'creators' && <CreatorsTab C={C} />}
        {tab === 'qc' && <Block title="Google data quality checks" lead="How much of each brand's Google data has readable text, dates and video."><PlainTable t={C.QC} /></Block>}
      </div>
    </>
  );
}

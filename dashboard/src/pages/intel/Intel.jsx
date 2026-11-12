import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useJSON } from '../../lib/data';
import { logoFor } from '../../lib/nav';
import { Avatar, Empty, Icon, Kpis, Loading, Seg } from '../../components/ui';
import { CHARTS, CalendarHeat, ShiftChart, Threat, WeeklyHeat, compact, short } from './charts';

const CH = { google: 'Google', meta: 'Meta', youtube: 'YouTube', creator: 'Creator' };
const dlong = (d) => new Date(`${d}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' });

function useIntel() {
  const { data, error } = useJSON('regional-data/intel.json');
  return { I: data, error };
}

function Insight({ x, n, I }) {
  const Chart = CHARTS[x.chart];
  return (
    <article className="ins" id={x.id}>
      {/* One finding = a small group of separate cards: what we found, the evidence, so what, what we'd do. */}
      <div className="ins-card ins-head">
        <header>
          <span className="ins-n">{String(n).padStart(2, '0')}</span>
          <div><small>{x.kicker}</small><h2>{x.title}</h2></div>
        </header>
        <p className="ins-f">{x.finding}</p>
        <footer><span className={`tag ${x.confidence === 'High' ? 'conf' : 'quiet'}`}>{x.confidence} confidence</span><span>{x.basis}</span></footer>
      </div>
      {Chart && <div className="ins-card ins-c"><Chart I={I} /></div>}
      <div className="ins-a">
        <div className="ins-card"><small>So what</small><p>{x.so_what}</p></div>
        <div className="ins-card"><small>What we’d do</small><p>{x.now_what}</p></div>
      </div>
    </article>
  );
}

function BrandCard({ b }) {
  return (
    <Link to={`/regional/${b.slug}/strategy`} className="card rival">
      <div className="rival-h"><Avatar src={logoFor(b.slug)} name={b.name} /><div><b>{b.name}</b><small>{b.archetype}</small></div><Threat n={b.threat} /></div>
      <p>{b.strategy}.</p>
      <dl>
        <div><dt>Weak spot</dt><dd>{b.weak[0]}</dd></div>
        <div><dt>How to beat</dt><dd>{b.beat[0]}</dd></div>
      </dl>
    </Link>
  );
}

export function IntelBrief() {
  const { I, error } = useIntel();
  if (error) return <Empty title="Couldn't load the brief">{error}</Empty>;
  if (!I) return <Loading />;
  const B = Object.fromEntries(I.brands.map((b) => [b.slug, b]));
  const ta = I.sov.Tamil.brands[0], te = I.sov.Telugu.brands[0], E = I.boost_econ;
  return (
    <>
      <div className="phead">
        <div>
          <small className="eyebrow">Competitive brief · Tamil Nadu and AP/Telangana · {I.brands.length} jewellers</small>
          <h1>What South India's jewellers are really doing, and where to win</h1>
          <p>Paid media and influencer strategy read from Meta, Google, YouTube and Instagram creator data, up to {dlong(I.crawl)}.</p>
        </div>
        <div className="acts noprint">
          <Link className="btn" to="/intel/moves"><Icon n="pulse" />Moves and timeline</Link>
          <button className="btn" onClick={() => window.print()}><Icon n="dl" />Save as PDF</button>
        </div>
      </div>

      <div className="callout bluf"><small>The answer, in one paragraph</small><p>{I.bluf}</p></div>

      <Kpis items={[
        [`${Math.round(ta.view_share)}% / ${Math.round(te.view_share)}%`, `${ta.name}'s share of Tamil / Telugu ad views`, 'The regional reach leader'],
        [B.thangamayil.google.peak_month ? new Date(`${B.thangamayil.google.peak_month}-01`).toLocaleString('en-IN', { month: 'long' }) : '–', "Thangamayil's peak month", 'Aadi, not Diwali'],
        [`${E.Boosted.median_like_rate}% vs ${E.Organic.median_like_rate}%`, 'Like rate, boosted vs organic collabs', `${E.Boosted.posts} boosted posts`],
        [I.brands.reduce((s, b) => s + b.meta.call, 0), 'Live Meta ads with Call Now', `out of ${I.brands.reduce((s, b) => s + b.meta.live, 0).toLocaleString('en-IN')}`],
      ]} />

      <nav className="toc noprint" aria-label="Findings">
        {I.insights.map((x, i) => <a key={x.id} href={`#${x.id}`}><span>{String(i + 1).padStart(2, '0')}</span>{x.title}</a>)}
      </nav>

      {I.insights.map((x, i) => <Insight key={x.id} x={x} n={i + 1} I={I} />)}

      <section className="section">
        <h2>Where Schbang can win</h2>
        <p className="lead">Plays for a paid media and influencer agency, each tied to a gap in the data above.</p>
        <div className="grid g3 opps">
          {I.opportunities.map((o) => (
            <div className="card opp" key={o.title}>
              <div className="chips"><span className="tag">{o.lane}</span><span className="tag quiet">{o.market}</span></div>
              <h3>{o.title}</h3>
              <p className="why">{o.why}</p>
              <p className="play">{o.play}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2>The competitive set at a glance</h2>
        <p className="lead">Each brand's strategy in one line, how much of a threat it is to a challenger, and where it can be beaten. Open one for its full strategy page.</p>
        <div className="grid g3">{[...I.brands].sort((a, b) => b.threat - a.threat).map((b) => <BrandCard key={b.slug} b={b} />)}</div>
      </section>

      <section className="section">
        <h2>How to read this</h2>
        <div className="card"><dl className="notes">{I.method.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></div>
      </section>
    </>
  );
}

function MoveFeed({ moves, brands, showBrand = true }) {
  const by = Object.fromEntries(brands.map((b) => [b.slug, b]));
  let last = null;
  return (
    <ol className="feed">
      {moves.map((m, i) => {
        const head = m.date !== last ? <li key={`d${i}`} className="feed-d">{(last = m.date) && short(m.date)}</li> : null;
        const b = by[m.brand];
        return [head, (
          <li key={i} className={`feed-i${showBrand ? '' : ' nob'}`}>
            {showBrand && <Link to={`/regional/${m.brand}/strategy`} className="who-s"><Avatar src={logoFor(m.brand)} name={b?.name} size="xs" /><span>{b?.name}</span></Link>}
            <span className={`tag ch-${m.ch}`}>{m.shift ? 'Shift' : CH[m.ch]}</span>
            <p>{m.text}</p>
            {m.url && <a href={m.url} target="_blank" rel="noopener" className="iconbtn sm" aria-label="Open source"><Icon n="ext" /></a>}
          </li>
        )];
      })}
    </ol>
  );
}

export function IntelMoves() {
  const { I, error } = useIntel();
  const [mode, setMode] = useState('active');
  const [ch, setCh] = useState('all');
  const [br, setBr] = useState('');
  if (error) return <Empty title="Couldn't load the timeline">{error}</Empty>;
  if (!I) return <Loading />;
  const moves = I.moves.filter((m) => (ch === 'all' || m.ch === ch) && (!br || m.brand === br));
  return (
    <>
      <div className="phead">
        <div>
          <small className="eyebrow">Competitive brief</small>
          <h1>Moves and timeline</h1>
          <p>Who was on air each week, when each brand ramped up, and every notable move in the last few weeks. Google runs to {dlong(I.crawl)} and Meta to {dlong(I.meta_snapshot)}.</p>
        </div>
        <div className="acts"><Link className="btn" to="/intel"><Icon n="left" />Executive brief</Link></div>
      </div>

      <section className="section first">
        <div className="sec-h"><div><h2>Who is on air, week by week</h2><p className="lead">Google and YouTube creatives per week over the last 12 months. Each row is shaded against that brand's own busiest week.</p></div>
          <Seg value={mode} onChange={setMode} options={[['active', 'Live creatives'], ['new', 'New launches']]} /></div>
        <div className="card scroll-x"><WeeklyHeat I={I} mode={mode} /></div>
      </section>

      <section className="section">
        <h2>Diwali lead time</h2>
        <p className="lead">The week each brand's new Google launches first doubled its June–July pace, counted back from Diwali on 8 November.</p>
        <div className="lead-t">
          {I.brands.filter((b) => b.google?.ramp_week).sort((a, b) => b.google.ramp_weeks_before_diwali - a.google.ramp_weeks_before_diwali).map((b) => (
            <div key={b.slug} className="lead-r">
              <Link to={`/regional/${b.slug}/strategy`} className="who-s"><Avatar src={logoFor(b.slug)} name={b.name} size="xs" /><span>{b.name}</span></Link>
              <s><u style={{ width: `${(100 * b.google.ramp_weeks_before_diwali) / 12}%` }} /></s>
              <em>{b.google.ramp_weeks_before_diwali} weeks out · from {short(b.google.ramp_week)}</em>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2>Month by month</h2>
        <p className="lead">The same data by month. The outlined cell is each brand's peak month.</p>
        <div className="card scroll-x"><CalendarHeat I={I} /></div>
      </section>

      <section className="section">
        <h2>What changed in the last 30 days</h2>
        <p className="lead">Meta ads launched since {short(I.recent_from)} compared with the brand's older live ads. Only changes of 20 points or more are shown.</p>
        <div className="card"><ShiftChart I={I} limit={3} /></div>
      </section>

      <section className="section">
        <div className="sec-h"><div><h2>Latest moves</h2><p className="lead">Launch bursts, new campaigns, big films and creator collabs, newest first.</p></div>
          <Seg value={ch} onChange={setCh} options={[['all', 'All'], ['google', 'Google'], ['meta', 'Meta'], ['youtube', 'YouTube'], ['creator', 'Creators']]} /></div>
        <div className="chips filt">
          <button className={`chip${!br ? ' on' : ''}`} onClick={() => setBr('')}>All brands</button>
          {I.brands.map((b) => <button key={b.slug} className={`chip${br === b.slug ? ' on' : ''}`} onClick={() => setBr(br === b.slug ? '' : b.slug)}><Avatar src={logoFor(b.slug)} name={b.name} size="xs" />{b.name}</button>)}
        </div>
        <div className="card">{moves.length ? <MoveFeed moves={moves} brands={I.brands} /> : <p className="muted">No moves match.</p>}</div>
      </section>
    </>
  );
}

/** The Strategy tab on a regional brand page. */
export function BrandStrategy() {
  const { brand: s } = useParams();
  const { I, error } = useIntel();
  if (error) return <Empty title="Couldn't load the strategy">{error}</Empty>;
  if (!I) return <Loading />;
  const b = I.brands.find((x) => x.slug === s);
  if (!b) return <Empty title="No strategy yet">This brand isn't in the brief.</Empty>;
  const G = b.google, Mt = b.meta, C = b.creators;
  const moves = I.moves.filter((m) => m.brand === s);
  return (
    <>
      <div className="callout strat">
        <div className="strat-h"><small>{b.archetype}</small><Threat n={b.threat} /></div>
        <p>{b.strategy}.</p>
      </div>
      <Kpis items={[
        G && [G.total.toLocaleString('en-IN'), 'Google creatives', `${G.search}% search · ${G.video}% video · ${G.maps}% Maps`],
        [Mt.live.toLocaleString('en-IN'), 'Live Meta ads', `${Mt.recent_pct}% launched in the last 30 days`],
        [`${b.tamil ? Math.round(b.tamil.view_share) : 0}% / ${b.telugu ? Math.round(b.telugu.view_share) : 0}%`, 'Share of Tamil / Telugu ad views', `${b.tamil?.videos || 0} Tamil, ${b.telugu?.videos || 0} Telugu videos`],
        [C.creators, 'Creators', `${C.boosted_pct}% of collabs look boosted · ${C.regional} speak Tamil/Telugu`],
      ]} />

      <div className="grid g2" style={{ marginTop: 16 }}>
        <div className="card"><h3>Where they're weak</h3><ul className="clean">{b.weak.map((x) => <li key={x}>{x}</li>)}</ul></div>
        <div className="card"><h3>How to beat them</h3><ul className="clean">{b.beat.map((x) => <li key={x}>{x}</li>)}</ul></div>
      </div>

      {I.monthly[s] && (
        <section className="section">
          <h2>When they spend</h2>
          <p className="lead">Live Google creatives by month.{G.ramp_week ? ` The Diwali build started ${G.ramp_weeks_before_diwali} weeks out, in the week of ${short(G.ramp_week)}.` : ''}{G.dark_weeks ? ` ${G.dark_weeks} weeks in the year were at or near zero.` : ''}</p>
          <div className="card scroll-x"><CalendarHeat I={I} rows={[b]} /></div>
        </section>
      )}

      {Mt.shifts.length > 0 && (
        <section className="section">
          <h2>What changed in the last 30 days</h2>
          <p className="lead">Meta ads launched since {short(I.recent_from)} ({Mt.recent} ads) compared with their older live ads ({Mt.live - Mt.recent}).</p>
          <div className="card"><ShiftChart I={{ brands: [b] }} limit={6} /></div>
        </section>
      )}

      <div className="grid g2 section">
        {Mt.campaigns.length > 0 && (
          <div className="card"><h3>Campaigns we can see</h3><p className="sub">From the UTM tags on their live Meta ads. They show how the brand splits its targeting.</p>
            <ul className="kvlist">{Mt.campaigns.map((c) => <li key={c.name}><code>{c.name}</code><span>{c.ads} ads · from {short(c.first)}</span></li>)}</ul></div>
        )}
        <div className="card"><h3>Proven creatives</h3><p className="sub">The live Meta ads they have paid for the longest, which suggests they work.</p>
          <ul className="kvlist">{Mt.evergreen.map((e, i) => <li key={i}><span>{e.hook || '(no text)'}</span><span>{e.days} days · {e.format}{e.link && <> · <a href={e.link} target="_blank" rel="noopener">Ad Library</a></>}</span></li>)}</ul>
          {Mt.recent_hooks.length > 0 && <><h4 className="h4">Opening lines of the newest ads</h4><ul className="clean">{Mt.recent_hooks.map((h) => <li key={h}>{h}</li>)}</ul></>}
        </div>
      </div>

      {C.top.length > 0 && (
        <section className="section">
          <h2>Creator programme</h2>
          <p className="lead">{C.creators} creators across {C.posts} collab posts, with {compact(C.views)} total views. Tiers: {Object.entries(C.tiers).filter(([, n]) => n).map(([t, n]) => `${n} ${t}`).join(', ')}.</p>
          <div className="grid g3">{C.top.map((c) => (
            <a key={c.handle} className="card creator-s" href={`https://instagram.com/${c.handle.replace('@', '')}`} target="_blank" rel="noopener">
              <b>{c.handle}</b><small>{c.tier} · {compact(c.followers)} followers</small><span>{compact(c.views)} views{c.verdict ? ` · ${c.verdict.toLowerCase()}` : ''}</span>
            </a>
          ))}</div>
          <p className="muted" style={{ marginTop: 10, fontSize: 13 }}>Every creator and post is in the <Link to={`/regional/${s}/creators`}>Creators</Link> tab.</p>
        </section>
      )}

      {moves.length > 0 && (
        <section className="section">
          <h2>Recent moves</h2>
          <div className="card"><MoveFeed moves={moves} brands={I.brands} showBrand={false} /></div>
        </section>
      )}
    </>
  );
}

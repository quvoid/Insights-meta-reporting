import { Link } from 'react-router-dom';
import { logoFor } from '../../lib/nav';
import { Avatar } from '../../components/ui';

const M = (v) => (v >= 1e9 ? `${(v / 1e9).toFixed(1)}B` : v >= 1e6 ? `${Math.round(v / 1e6)}M` : v >= 1e3 ? `${Math.round(v / 1e3)}K` : String(v));
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const mon = (p) => MON[+p.slice(5, 7) - 1];
export const short = (d) => `${+d.slice(8, 10)} ${MON[+d.slice(5, 7) - 1]}`;
const shade = (v, mx) => (v ? `color-mix(in srgb, var(--ink) ${Math.round(6 + 86 * (v / mx) ** 1.2)}%, var(--sunk))` : 'var(--sunk)');

const Who = ({ slug, name }) => <Link to={`/regional/${slug}/strategy`} className="who-s"><Avatar src={logoFor(slug)} name={name} size="xs" /><span>{name}</span></Link>;

/** Share of videos vs share of views, per brand, for one language. The gap is the story. */
export function SovChart({ sov, lang }) {
  const L = sov[lang];
  return (
    <div className="pair">
      <div className="pair-h"><span>{lang} · {L.videos} videos · {M(L.views)} views</span><span className="lg"><i className="k1" />Share of videos<i className="k2" />Share of views</span></div>
      {L.brands.map((b) => (
        <div className="pair-r" key={b.slug}>
          <Who slug={b.slug} name={b.name} />
          <div className="pair-b">
            <s><u className="k1" style={{ width: `${b.video_share}%` }} /><em>{Math.round(b.video_share)}%</em></s>
            <s><u className="k2" style={{ width: `${b.view_share}%` }} /><em>{Math.round(b.view_share)}%</em></s>
          </div>
        </div>
      ))}
    </div>
  );
}

/** Tamil vs Telugu: videos on YouTube and creators on camera, per brand. */
export function LangChart({ I }) {
  const rows = I.brands.map((b) => ({ ...b, ta: b.tamil?.videos || 0, te: b.telugu?.videos || 0, cta: b.creators.tamil, cte: b.creators.telugu }))
    .sort((a, b) => b.te - a.te || b.ta - a.ta);
  const mx = Math.max(...rows.map((r) => Math.max(r.ta, r.te)));
  return (
    <div className="lang">
      <div className="lang-h"><span /><span>Tamil videos</span><span>Telugu videos</span><span className="n">Creators TA / TE</span></div>
      {rows.map((r) => (
        <div className="lang-r" key={r.slug}>
          <Who slug={r.slug} name={r.name} />
          <s><u style={{ width: `${(100 * r.ta) / mx}%` }} /><em>{r.ta}</em></s>
          <s className="te"><u style={{ width: `${(100 * r.te) / mx}%` }} /><em>{r.te}</em></s>
          <span className="n">{r.cta} / {r.cte}</span>
        </div>
      ))}
    </div>
  );
}

/** Month × brand heat strip of live Google creatives, peak month outlined. */
export function CalendarHeat({ I, months = I.months, rows = I.brands }) {
  const fest = {};
  I.festivals.forEach((f) => { const k = f.date.slice(0, 7); (fest[k] = fest[k] || []).push(f.label); });
  return (
    <div className="cal" style={{ '--n': months.length }}>
      <div className="cal-r cal-h"><span />{months.map((m) => <span key={m} title={(fest[m] || []).join(', ')}>{mon(m)}{fest[m] && <i />}</span>)}</div>
      {rows.filter((b) => I.monthly[b.slug]).map((b) => {
        const v = I.monthly[b.slug]; const mx = Math.max(1, ...v); const pk = v.indexOf(mx);
        return (
          <div className="cal-r" key={b.slug}>
            <Who slug={b.slug} name={b.name} />
            {v.map((x, i) => <span key={i} className={i === pk ? 'pk' : ''} style={{ background: shade(x, mx) }} title={`${b.name}, ${mon(months[i])}: ${x.toLocaleString('en-IN')} live creatives`} />)}
          </div>
        );
      })}
      <p className="cal-f">Each row is shaded against that brand's own busiest month, which is outlined. Dots mark festival months: {I.festivals.map((f) => `${f.label} (${short(f.date)})`).join(', ')}. Festival dates are approximate.</p>
    </div>
  );
}

/** Week × brand heat of live (or new) Google creatives with festival ticks. */
export function WeeklyHeat({ I, mode = 'active' }) {
  const W = I.weeks;
  let prev = -9;
  const fx = I.festivals.map((f) => ({ ...f, i: W.findIndex((w, k) => f.date >= w && (k === W.length - 1 || f.date < W[k + 1])) }))
    .filter((f) => f.i >= 0)
    .map((f) => { const show = f.i - prev >= 4; if (show) prev = f.i; return { ...f, show }; });  // label only when 4+ weeks from the last label
  return (
    <div className="wk" style={{ '--n': W.length }}>
      <div className="wk-fest"><span />{W.map((w, i) => { const f = fx.find((x) => x.i === i); return <span key={w}>{f && <b className={f.show ? '' : 'tick'} title={fx.filter((x) => x.i === i).map((x) => `${x.label}, ${short(x.date)}`).join(' · ')}>{f.show ? f.label.split(' ')[0] : ''}</b>}</span>; })}</div>
      {I.brands.filter((b) => I.weekly[b.slug]).map((b) => {
        const v = I.weekly[b.slug][mode]; const mx = Math.max(1, ...v);
        return (
          <div className="wk-r" key={b.slug}>
            <Who slug={b.slug} name={b.name} />
            {v.map((x, i) => <span key={i} style={{ background: shade(x, mx) }} title={`${b.name}, week of ${short(W[i])}: ${x.toLocaleString('en-IN')} ${mode === 'active' ? 'live' : 'new'} creatives`} />)}
          </div>
        );
      })}
      <div className="wk-axis"><span />{W.map((w, i) => <span key={w}>{i % 4 === 0 ? short(w) : ''}</span>)}</div>
    </div>
  );
}

/** Boosted vs organic creator posts: reach bought vs engagement earned. */
export function BoostChart({ I }) {
  const E = I.boost_econ; const keys = ['Boosted', 'Organic', 'Organic outperformance'];
  const mv = Math.max(...keys.map((k) => E[k].median_views)); const ml = Math.max(...keys.map((k) => E[k].median_like_rate));
  const lab = { Boosted: 'Likely boosted', Organic: 'Organic', 'Organic outperformance': 'Organic standouts' };
  return (
    <div className="boost">
      <div className="boost-h"><span /><span>Median views</span><span>Median like rate</span></div>
      {keys.map((k) => (
        <div className={`boost-r ${k === 'Boosted' ? 'b' : ''}`} key={k}>
          <span><b>{lab[k]}</b><small>{E[k].posts} posts</small></span>
          <s><u style={{ width: `${(100 * E[k].median_views) / mv}%` }} /><em>{M(E[k].median_views)}</em></s>
          <s><u style={{ width: `${(100 * E[k].median_like_rate) / ml}%` }} /><em>{E[k].median_like_rate}%</em></s>
        </div>
      ))}
      {I.shared_creators.length > 0 && (
        <div className="shared"><small>Creators who posted for competing jewellers</small>
          <ul>{I.shared_creators.map(([h, bs]) => <li key={h}><a href={`https://instagram.com/${h.replace('@', '')}`} target="_blank" rel="noopener">{h}</a><span>{bs.join(' · ')}</span></li>)}</ul>
        </div>
      )}
    </div>
  );
}

/** Where each brand's live Meta ads send people. */
export function FunnelChart({ I }) {
  const K = [['messenger', 'Messenger / lead form'], ['store', 'Store locator'], ['ecom', 'Product or category page'], ['instagram', 'Instagram profile'], ['landing', 'Campaign page or homepage']];
  return (
    <div className="fun">
      <div className="fun-lg">{K.map(([k, l], i) => <span key={k}><i className={`f${i}`} />{l}</span>)}<span><i className="f5" />Other</span></div>
      {I.brands.map((b) => {
        const v = K.map(([k]) => b.meta[k]); const other = Math.max(0, 100 - v.reduce((s, x) => s + x, 0));
        return (
          <div className="fun-r" key={b.slug}>
            <Who slug={b.slug} name={b.name} />
            <s>{v.map((x, i) => x > 0 && <u key={i} className={`f${i}`} style={{ width: `${x}%` }} title={`${K[i][1]}: ${x}%`} />)}<u className="f5" style={{ width: `${other}%` }} /></s>
            <small>{b.meta.call ? `${b.meta.call} Call Now` : ''}</small>
          </div>
        );
      })}
    </div>
  );
}

/** Biggest before → after shift per brand (Meta ads launched in the last 30 days vs the rest). */
export function ShiftChart({ I, limit = 2 }) {
  const rows = I.brands.flatMap((b) => b.meta.shifts.slice(0, limit).map((s) => ({ ...s, b })));
  return (
    <div className="shift">
      {rows.map((r, i) => (
        <div className="shift-r" key={i}>
          <Who slug={r.b.slug} name={r.b.name} />
          <span className="shift-w"><small>{r.dim}</small>{r.what}</span>
          <span className="shift-t">
            <i style={{ left: `${r.before}%` }} className="a" /><i style={{ left: `${r.after}%` }} className="z" />
            <u style={{ left: `${Math.min(r.before, r.after)}%`, width: `${Math.abs(r.after - r.before)}%` }} />
          </span>
          <span className={`shift-n ${r.delta > 0 ? 'up' : 'dn'}`}>{r.before}% → {r.after}%</span>
        </div>
      ))}
    </div>
  );
}

export function Threat({ n }) {
  return <span className="threat" title={`Competitive threat ${n} of 3`}>{[1, 2, 3].map((i) => <i key={i} className={i <= n ? 'on' : ''} />)}<em>{['', 'Low', 'Medium', 'High'][n]}</em></span>;
}

export const CHARTS = {
  sov: ({ I }) => <div className="grid g2"><SovChart sov={I.sov} lang="Tamil" /><SovChart sov={I.sov} lang="Telugu" /></div>,
  lang: ({ I }) => <LangChart I={I} />,
  calendar: ({ I }) => <CalendarHeat I={I} />,
  boost: ({ I }) => <BoostChart I={I} />,
  funnel: ({ I }) => <FunnelChart I={I} />,
  shifts: ({ I }) => <ShiftChart I={I} limit={1} />,
};
export { M as compact };

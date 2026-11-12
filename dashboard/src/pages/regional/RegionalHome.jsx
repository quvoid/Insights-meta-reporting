import { Link, useNavigate } from 'react-router-dom';
import { useScripts, slug } from '../../lib/data';
import { logoFor } from '../../lib/nav';
import { Avatar, Empty, Kpis, Loading, Logo } from '../../components/ui';

export default function RegionalHome() {
  const { ready, error } = useScripts(['regional.js']);
  const nav = useNavigate();
  if (error) return <Empty title="Couldn't load the research">{error}</Empty>;
  if (!ready) return <Loading />;
  const P = window.REGIONAL;
  const tot = (k) => P.brands.reduce((s, b) => s + (b.stats[k] || 0), 0);
  return (
    <>
      <div className="phead">
        <div>
          <h1>Regional messaging: Tamil Nadu and AP/Telangana</h1>
          <p>What {P.brands.length} South India jewellers say in Tamil and Telugu across Meta ads, Google and YouTube ads, and Instagram creator collabs. Snapshot {P.generated}.</p>
        </div>
        <div className="acts"><Link className="btn" to="/regional/research">Read the research</Link><Link className="btn" to="/regional/data">Cross-brand data</Link></div>
      </div>
      <Kpis items={[[tot('meta').toLocaleString('en-IN'), 'Meta ads', null, <Logo k="meta" />], [tot('google').toLocaleString('en-IN'), 'Google ads', null, <Logo k="google" />],
        [`${tot('yt_tamil')} / ${tot('yt_telugu')}`, 'YouTube ads in Tamil / Telugu', null, <Logo k="yt" />], [tot('ig_creators'), 'Instagram creators', `${tot('ig_posts')} collab posts`, <Logo k="ig" />]]} />

      <section className="section">
        <h2>Brand scorecard</h2>
        <p className="lead">Open a brand for its playbook, every ad and its creators.</p>
        <div className="tbl"><table>
          <thead><tr><th>Brand</th><th>Regional approach</th><th>Primary message</th><th>Hero offer</th><th className="n">Meta ads</th><th className="n">Tamil/Telugu</th><th className="n">Google (live)</th><th className="n">YT Tamil / Telugu</th><th className="n">IG creators</th></tr></thead>
          <tbody>{P.brands.map((b) => {
            const s = b.stats, sl = slug(b.name);
            return (
              <tr key={b.name} className="click" onClick={() => nav(`/regional/${sl}`)}>
                <td><div className="person"><Avatar src={logoFor(sl)} name={b.name} size="sm" /><b>{b.name}</b></div></td>
                <td>{b.approach}</td><td>{b.message}</td><td>{b.hero}</td>
                <td className="n">{s.meta.toLocaleString('en-IN')}</td><td className="n">{s.meta_tt.toLocaleString('en-IN')}</td>
                <td className="n">{s.google.toLocaleString('en-IN')} <span className="muted">({s.google_live.toLocaleString('en-IN')})</span></td>
                <td className="n">{s.yt_tamil} / {s.yt_telugu}</td><td className="n">{s.ig_creators}</td>
              </tr>
            );
          })}</tbody>
        </table></div>
      </section>

      <section className="section">
        <h2>Key insights</h2>
        <p className="lead">The full write-up with numbers is in the research.</p>
        <div className="grid g2">{P.insights.map((i) => (
          <div className="card" key={i.title}><h3>{i.title.replace(/^\d+\.\s*/, '')}</h3><p style={{ margin: '8px 0 0', color: 'var(--ink-2)', lineHeight: 1.6 }}>{i.body}</p></div>
        ))}</div>
      </section>

      <section className="section">
        <h2>Sources and caveats</h2>
        <div className="card"><dl className="notes">{P.notes.map((n) => <div key={n.source}><dt>{n.source}</dt><dd>{n.detail}</dd></div>)}</dl></div>
      </section>
    </>
  );
}

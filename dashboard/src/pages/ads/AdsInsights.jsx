import { Bars, Kpis, Logo } from '../../components/ui';
import { nf, pct, LANG, PLAT } from '../../lib/data';

const inr = (brand) => (v) => (v == null ? '–' : (brand === 'Grüns' ? '$' : '₹') + Math.round(v).toLocaleString('en-IN'));
const Sec = ({ title, lead, children }) => (children ? <section className="section"><h2>{title}</h2>{lead && <p className="lead">{lead}</p>}{children}</section> : null);
const Box = ({ title, children }) => <div className="card"><h3>{title}</h3><div style={{ marginTop: 12 }}>{children}</div></div>;
const List = ({ items }) => (items?.length ? <ul className="clean">{items.map((t, i) => <li key={i}>{t}</li>)}</ul> : null);

function Tops({ items, href, line }) {
  return (
    <div className="tops">
      {items.map((x, i) => (
        <a key={i} href={href(x)} target="_blank" rel="noopener">
          <img src={`/${x.poster}`} alt="" loading="lazy" />
          <div>{line(x)}</div>
        </a>
      ))}
    </div>
  );
}

export default function AdsInsights({ brand }) {
  const I = window.INSIGHTS[brand];
  const M = I.meta, G = I.ig, S = I.shop, N = I.story || {};
  const money = inr(brand);
  const perf = G?.perf || {};
  const all = Object.entries(perf).flatMap(([d, r]) => r.map((x) => ({ ...x, d, label: d === 'Language' ? LANG[x.label] || x.label : x.label })));
  const win = all.filter((x) => x.lift >= 1.3).sort((p, q) => q.lift - p.lift).slice(0, 6);
  const lose = all.filter((x) => x.lift <= 0.7).sort((p, q) => p.lift - q.lift).slice(0, 6);
  const li = (x) => <li key={x.d + x.label}><b>{x.label}</b> <span className="muted">({x.d.toLowerCase()}, {x.n} posts)</span>: {x.lift}× the median views, {nf(x.medViews)} median{x.medER != null ? `, ${pct(x.medER)} ER` : ''}</li>;

  return (
    <>
      <Kpis items={[
        M && [M.creatives, M.mix ? 'Ads launched, last 7 days' : 'Meta partnership creatives', null, <Logo k="meta" />],
        M && [M.creators, M.mix ? 'Creators in ads' : 'Creators in Meta ads'],
        G && [G.all.n, 'Instagram creator posts', null, <Logo k="ig" />],
        G && [nf(G.all.views), 'Instagram views'],
        G && [pct(G.all.medER), 'Median engagement rate'],
        S && [S.n.toLocaleString('en-IN'), 'Products in store', null, <Logo k="shopify" />],
        S && [money(S.medianPrice), 'Median price'],
      ]} />
      {N.headline && <div className="callout"><small>The one thing to know</small><p>{N.headline}</p>{N.summary && <p>{N.summary}</p>}</div>}

      {G && (
        <Sec title="Which reels win, and which don't" lead={`All ${G.all.n} creator partnership posts. Each group's median views compared with ${brand}'s overall median (${nf(G.baseViews)}). Groups need 2+ posts.`}>
          <div className="grid g2">
            <Box title="What's winning"><ul className="clean">{win.length ? win.map(li) : <li>No group clearly beats the median.</li>}</ul></Box>
            <Box title="What doesn't work"><ul className="clean">{lose.length ? lose.map(li) : <li>No group clearly lags the median.</li>}</ul></Box>
          </div>
          <div className="grid g2" style={{ marginTop: 14 }}>
            {['Angle', 'Video style', 'Creator size', 'Occasion', 'Language'].filter((d) => perf[d]?.length).map((d) => (
              <div className="tbl" key={d}>
                <table>
                  <thead><tr><th>{d}</th><th className="n">Posts</th><th className="n">Median views</th><th className="n">Median ER</th><th className="n">vs median</th></tr></thead>
                  <tbody>{perf[d].map((x) => (
                    <tr key={x.label}><td><b style={{ color: 'var(--ink)' }}>{d === 'Language' ? LANG[x.label] || x.label : x.label}</b></td><td className="n">{x.n}</td><td className="n">{nf(x.medViews)}</td><td className="n">{pct(x.medER)}</td>
                      <td className={`n ${x.lift >= 1.3 ? 'win' : x.lift <= 0.7 ? 'lose' : ''}`}>{x.lift}×</td></tr>
                  ))}</tbody>
                </table>
              </div>
            ))}
          </div>
          <div className="grid g3" style={{ marginTop: 14 }}>
            <Box title="Creator size"><Bars pairs={G.all.tiers} /></Box>
            <Box title="Angles"><Bars pairs={G.all.angles} /></Box>
            <Box title="Posts per month"><Bars pairs={G.months.map(([m, n]) => [new Date(m + '-01').toLocaleDateString('en-GB', { month: 'short', year: '2-digit' }), n])} total={Math.max(...G.months.map((x) => x[1]))} /></Box>
          </div>
        </Sec>
      )}

      <Sec title="The angles, explained" lead={`What each angle is, how ${brand} runs it, and why it works for them.`}>
        {(N.angles || []).length > 0 && <div className="grid g3">{N.angles.map((a) => <div className="card" key={a.name}><h3>{a.name}</h3><p className="sub" style={{ margin: '8px 0 0', color: 'var(--ink-2)' }}><b>What:</b> {a.what}</p><p className="sub" style={{ margin: '8px 0 0', color: 'var(--ink-2)' }}><b>Why it works:</b> {a.why}</p></div>)}</div>}
        {G?.angles?.length > 0 && (
          <div className="tbl" style={{ marginTop: 14 }}><table>
            <thead><tr><th>Instagram angle</th><th className="n">Posts</th><th className="n">Median views</th><th className="n">Median ER</th><th>Top examples</th></tr></thead>
            <tbody>{G.angles.map((a) => <tr key={a.angle}><td><b style={{ color: 'var(--ink)' }}>{a.angle}</b></td><td className="n">{a.n}</td><td className="n">{nf(a.medViews)}</td><td className="n">{pct(a.medER)}</td><td style={{ fontSize: 12.5 }}>{a.examples.join(' · ')}</td></tr>)}</tbody>
          </table></div>
        )}
        {M && <div className="grid g2" style={{ marginTop: 14 }}>
          <Box title={M.mix ? 'Ad angles (Meta)' : 'Hooks in Meta partnership ads'}><Bars pairs={M.hooks} /></Box>
          {M.offers.length ? <Box title="Offers in the ads"><Bars pairs={M.offers} /></Box> : <Box title="Ad formats"><Bars pairs={M.formats} /></Box>}
        </div>}
      </Sec>

      {((N.videos || []).length > 0 || G) && (
        <Sec title="What their videos are about" lead={G ? `All ${G.tagged} Instagram posts, each read and tagged by hand from its caption and Whisper transcript.` : ''}>
          <List items={N.videos} />
          {G && <>
            <div className="grid g3" style={{ marginTop: 14 }}>
              <Box title="Video style"><Bars pairs={G.all.video_styles} /></Box>
              <Box title="Occasion"><Bars pairs={G.all.occasions.filter((o) => o[0] !== 'None')} /></Box>
              <Box title="Spoken language"><Bars pairs={G.all.langs.map(([k, v]) => [LANG[k] || (k === 'none' || !k ? 'No speech' : k), v])} /></Box>
            </div>
            <div className="grid g2" style={{ marginTop: 14 }}>
              {[['Top reels by views', G.all.top], ['Weakest reels by views', G.bottom || []]].map(([t, g]) => (
                <Box key={t} title={t}><Tops items={g} href={(x) => `https://www.instagram.com/p/${x.id}/`} line={(x) => <><b>{nf(x.views)} views</b>@{x.creator} · {nf(x.followers)}<span>{x.about}</span></>} /></Box>
              ))}
            </div>
          </>}
        </Sec>
      )}

      {M && (
        <Sec title="Where the ads send people" lead={`Landing pages from the ${M.creatives} ${M.mix ? 'ads' : 'partnership creatives'}, matched to the store where possible.`}>
          <List items={N.landing} />
          <div className="grid" style={{ gridTemplateColumns: 'minmax(0,2fr) minmax(0,1fr)', marginTop: 14 }}>
            <div className="tbl"><table>
              <thead><tr><th>Landing page</th><th>Type</th><th className="n">Ads</th><th className="n">Creators</th><th>Main hook</th></tr></thead>
              <tbody>{M.landing.map((l, i) => (
                <tr key={i}>
                  <td><a href={l.url || `https://${l.path}`} target="_blank" rel="noopener" style={{ color: 'var(--link)', textDecoration: 'none', wordBreak: 'break-all' }}>{l.path.replace(/^[^/]+/, '') || '/'}</a>
                    {l.product && <div className="muted" style={{ fontSize: 12 }}>{l.product.title} · {money(l.product.price)}{l.product.disc ? ` · ${l.product.disc}% off` : ''}{l.product.rank ? ` · best-seller #${l.product.rank}` : ''}</div>}</td>
                  <td>{l.kind}</td><td className="n">{l.n}</td><td className="n">{l.creators}</td><td>{l.topHook}</td>
                </tr>
              ))}</tbody>
            </table></div>
            <div className="grid" style={{ alignContent: 'start' }}>
              <Box title="Landing page types"><Bars pairs={M.landingKinds} /></Box>
              <Box title="Ad formats"><Bars pairs={M.formats} /></Box>
              <Box title="Platforms"><Bars pairs={M.platforms.map(([k, v]) => [PLAT[k] || k, v])} /></Box>
            </div>
          </div>
        </Sec>
      )}

      {M && (
        <Sec title="Ads they keep running" lead={`${M.live} of ${M.creatives} still live at the last sync · median ${M.medianDays} days running${M.videoLen ? ` · median video ${M.videoLen}s` : ''}.`}>
          <div className="card"><Tops items={M.longest.slice(0, 6)} href={(x) => `https://www.facebook.com/ads/library/?id=${x.id}`} line={(x) => <><b>{x.days} days</b>{x.creator}<span>{x.hook}</span></>} /></div>
        </Sec>
      )}

      {S && (
        <Sec title="The store" lead={`${S.source}.`}>
          <List items={N.store} />
          <div style={{ marginTop: 14 }}>
            <Kpis items={[[S.n.toLocaleString('en-IN'), 'Products'], [`${money(S.p25)} – ${money(S.p75)}`, 'Middle 50% of prices'], [`${S.discounted}%${S.medianDisc ? ` · ${S.medianDisc}% off` : ''}`, 'On discount · median cut'], [S.new30, 'New in the last 30 days']]} />
          </div>
          <div className="grid g3">
            <Box title="Price bands"><Bars pairs={S.bands} /></Box>
            <Box title="Top product types"><Bars pairs={S.types} /></Box>
            <Box title="New launches by type, 30 days"><Bars pairs={S.newTypes} /></Box>
          </div>
          {S.best.length > 0 && <div className="card" style={{ marginTop: 14 }}><h3>Best sellers</h3><p className="sub">The store's own best-selling order.</p>
            <div className="best">{S.best.map((p) => (
              <a key={p.handle} href={`https://${S.domain}/products/${p.handle}`} target="_blank" rel="noopener"><img src={p.img} alt="" loading="lazy" /><div><b>{money(p.price)}</b>{p.disc ? <span className="muted"> · {p.disc}% off</span> : null}<span>{p.title}</span></div></a>
            ))}</div></div>}
        </Sec>
      )}

      {(N.opportunities || []).length > 0 && (
        <Sec title="What to copy, test or avoid"><ol className="opp">{N.opportunities.map((o, i) => <li key={i}>{o}</li>)}</ol></Sec>
      )}
      <p className="src">Sources: Meta Ad Library (partnership ads{M?.mix ? ', ads launched 16–23 Oct 2026' : ''}){G ? '; Instagram creator posts 1 Apr – 13 Oct 2026 with raw views, likes, comments and followers, Whisper large-v3 transcripts, every post tagged by hand' : ''}{S ? `; ${S.source}` : ''}.</p>
    </>
  );
}

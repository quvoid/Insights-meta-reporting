import { Link } from 'react-router-dom';
import { Wordmark, useSession } from '../App.jsx';

// Real numbers from the South India jewellery brief (Meta to 7 Nov 2026, Google to 9 Nov 2026).
const QUESTIONS = [
  {
    q: 'Who actually owns attention in our market?',
    a: 'Share of ad views by language and platform, not just who runs the most ads.',
    n: '46%', cap: "of Tamil YouTube ad views went to one jeweller that made 10% of the videos",
  },
  {
    q: 'When do competitors move, and with what?',
    a: 'A weekly on-air calendar per brand, lined up against your category’s festival and sale dates.',
    n: 'July', cap: 'when a regional rival peaked, while the national brands held their weight for Diwali',
  },
  {
    q: 'Which creators are worth paying for?',
    a: 'Every creator collab with its engagement rate, the posts behind it, and whether reach looks bought.',
    n: '0.24%', cap: 'like rate on likely boosted collabs, against 1.62% on organic ones',
  },
];

const STEPS = [
  ['Add your brand', 'Paste your website. We read your name, logo, Instagram and Facebook page from it, and you confirm.'],
  ['Pick competitors', 'Add up to 12. Each one is checked the same way, so you only fix what we got wrong.'],
  ['Set the market', 'States, ad languages and the festival or sale calendar your category runs on.'],
  ['Read the brief', 'We collect, count and draft findings. Your strategist writes the recommendation and approves it.'],
];

const CAN = [
  'Every ad running on Meta, with format, call to action and landing page',
  'Google search, display and YouTube creatives, and the weeks they ran',
  'YouTube view counts on ad videos, as a measure of relative weight',
  'Creator partnership ads and Instagram collabs, with engagement from the last 12 posts',
];
const CANNOT = [
  'Spend, impressions or audience size for Indian commercial ads. No public source has them.',
  'Proof that a creator post was paid. Boosted is an inference, and we label it that way.',
  'Meta history older than the ads still running. Stopped ads leave the library.',
];

export default function Landing() {
  const { user } = useSession();
  const primary = user ? { to: '/app', label: 'Open your workspaces' } : { to: '/signup', label: 'Start a workspace' };
  return (
    <div className="lp">
      <header className="lp-nav">
        <Wordmark />
        <nav aria-label="Main">
          <a href="#how">How it works</a>
          <a href="#sample">Sample brief</a>
          <a href="#data">The data</a>
        </nav>
        <div className="lp-nav-r">
          {!user && <Link to="/signin" className="lnk">Sign in</Link>}
          <Link to={primary.to} className="btn btn-ink">{user ? 'Workspaces' : 'Start'}</Link>
        </div>
      </header>

      <main>
        <section className="hero">
          <h1>See what your competitors run.<br />Know what to do about it.</h1>
          <p className="lede">Meta, Google, YouTube and Instagram creator activity for your brand and its rivals, turned into a brief a client can read in ten seconds.</p>
          <div className="hero-cta">
            <Link to={primary.to} className="btn btn-ink btn-lg">{primary.label}</Link>
            <a href="#sample" className="btn btn-lg">See a sample brief</a>
          </div>
          <figure className="hero-shot" id="sample">
            <img src="/brief-sample.jpg" width="1264" height="750"
                 alt="A finding from the South India jewellery brief: GRT holds 46% of Tamil and 48% of Telugu YouTube ad views, with the chart and the recommended response." />
            <figcaption>From the South India jewellery brief: 9 brands, 2,623 live Meta ads, 478 YouTube films.</figcaption>
          </figure>
        </section>

        <section className="lp-sec" aria-labelledby="q-h">
          <h2 id="q-h" className="lp-h">Three questions every pitch gets asked</h2>
          <ol className="qs">
            {QUESTIONS.map((x, i) => (
              <li key={x.q}>
                <span className="q-i" aria-hidden="true">{String(i + 1).padStart(2, '0')}</span>
                <h3>{x.q}</h3>
                <p>{x.a}</p>
                <div className="q-n"><b>{x.n}</b><small>{x.cap}</small></div>
              </li>
            ))}
          </ol>
        </section>

        <section className="lp-sec" id="how" aria-labelledby="how-h">
          <h2 id="how-h" className="lp-h">Set up in about five minutes</h2>
          <p className="lp-sub">Collection runs in the background. You can watch it brand by brand, and the brief opens when it finishes.</p>
          <ol className="steps">
            {STEPS.map(([t, d], i) => (
              <li key={t}><span className="st-i">{i + 1}</span><h3>{t}</h3><p>{d}</p></li>
            ))}
          </ol>
        </section>

        <section className="lp-sec" id="data" aria-labelledby="data-h">
          <h2 id="data-h" className="lp-h">What we can see, and what nobody can</h2>
          <p className="lp-sub">Every finding states its source and how many ads or posts it rests on.</p>
          <div className="cancant">
            <div><h3>We collect</h3><ul>{CAN.map((x) => <li key={x}>{x}</li>)}</ul></div>
            <div><h3>We never claim</h3><ul>{CANNOT.map((x) => <li key={x}>{x}</li>)}</ul></div>
          </div>
        </section>

        <section className="lp-end">
          <h2>Start with one client and three rivals.</h2>
          <Link to={primary.to} className="btn btn-ink btn-lg">{primary.label}</Link>
        </section>
      </main>

      <footer className="lp-foot"><Wordmark /><span>Public ad libraries and public Instagram data only.</span></footer>
    </div>
  );
}

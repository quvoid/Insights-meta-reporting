import { NavLink, Navigate, useParams } from 'react-router-dom';
import { ADS_BRANDS, ADS_VIEWS, logoFor } from '../../lib/nav';
import { useScripts } from '../../lib/data';
import { Avatar, Empty, Loading } from '../../components/ui';
import AdsInsights from './AdsInsights';
import AdsMeta from './AdsMeta';
import AdsReels from './AdsReels';

export default function AdsBrand() {
  const { brand: bs, view } = useParams();
  const b = ADS_BRANDS.find((x) => x.slug === bs);
  const { ready, error } = useScripts(['data.js', 'summary.js', 'insights.js', 'ig.js']);
  if (!b) return <Empty title="Brand not found">Pick a brand from the sidebar.</Empty>;
  if (error) return <Empty title="Couldn't load the data">{error}. Reload the page to try again.</Empty>;
  if (!ready) return <Loading />;

  const name = b.name;
  const has = { insights: !!window.INSIGHTS?.[name], meta: !!window.ADS?.[name]?.length, reels: !!window.IG?.[name]?.length };
  const views = ADS_VIEWS.filter(([k]) => has[k]);
  const cur = view && has[view] ? view : views[0]?.[0];
  if (!view || view !== cur) return <Navigate to={`/ads/${bs}/${cur}`} replace />;
  const ads = window.ADS[name] || [];
  const mix = ads.some((x) => x.kind);
  const label = { insights: 'Insights', meta: mix ? 'Meta ads' : 'Meta partnership ads', reels: 'Instagram creator reels' };

  return (
    <>
      <div className="phead">
        <div className="who">
          <Avatar src={logoFor(bs)} name={name} size="lg" />
          <div>
            <h1>{name}</h1>
            <p>{mix ? 'Every Meta ad launched in the last 7 days, creator and brand.' : `Creator partnership ads on Meta${has.reels ? ' and creator reels on Instagram' : ''}, through ${window.UPDATED || 'the last sync'}.`}</p>
          </div>
        </div>
      </div>
      <nav className="tabsbar" aria-label={`${name} views`}>
        {views.map(([k]) => <NavLink key={k} to={`/ads/${bs}/${k}`} className={({ isActive }) => (isActive ? 'on' : '')}>{label[k]}</NavLink>)}
      </nav>
      {cur === 'insights' && <AdsInsights brand={name} />}
      {cur === 'meta' && <AdsMeta brand={name} key={name} />}
      {cur === 'reels' && <AdsReels brand={name} key={name} />}
    </>
  );
}

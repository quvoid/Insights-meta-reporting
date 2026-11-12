import { BrowserRouter, Navigate, Route, Routes, useParams } from 'react-router-dom';
import Shell from './components/Shell';
import Home from './pages/Home';
import AdsBrand from './pages/ads/AdsBrand';
import RegionalBrand from './pages/regional/RegionalBrand';
import { RegionalResearch, RegionalData } from './pages/regional/RegionalCross';
import Lookup from './pages/lookup/Lookup';
import { IntelBrief, IntelMoves } from './pages/intel/Intel';
import Insights from './pages/insights/Insights';
import { ADS_BRANDS } from './lib/nav';
import { Empty } from './components/ui';
import { SessionProvider, RB, AuthLayout, RequireUser } from './rb/session.jsx';
import Auth from './rb/Auth.jsx';
import Workspaces from './rb/Workspaces.jsx';
import Onboarding from './rb/Onboarding.jsx';
import Building from './rb/Building.jsx';
import Brief from './rb/Brief.jsx';
import BrandPage from './rb/BrandPage.jsx';

function AdsIndex() { return <Navigate to={`/ads/${ADS_BRANDS[0].slug}`} replace />; }
function NotFound() { return <Empty title="Page not found" heading>This link doesn't match any brand or tool. Use the sidebar or ⌘K.</Empty>; }

export default function App() {
  return (
    <BrowserRouter>
      <SessionProvider>
      <Routes>
        {/* Auth layout: logo and one card, no sidebar. Signed-out only. */}
        <Route element={<AuthLayout />}>
          <Route path="login" element={<Auth mode="signin" />} />
          <Route path="signup" element={<Auth mode="signup" />} />
        </Route>
        <Route path="signin" element={<Navigate to="/login" replace />} />
        {/* App layout: everything else needs a signed-in user. */}
        <Route element={<RequireUser><Shell /></RequireUser>}>
          <Route path="app" element={<Home />} />
          <Route path="intel" element={<IntelBrief />} />
          <Route path="intel/moves" element={<IntelMoves />} />
          <Route path="insights" element={<Insights />} />
          <Route path="ads" element={<AdsIndex />} />
          <Route path="ads/:brand/:view?" element={<AdsBrand />} />
          <Route path="regional" element={<Navigate to="/intel" replace />} />
          <Route path="regional/research" element={<RegionalResearch />} />
          <Route path="regional/data" element={<RegionalData />} />
          <Route path="regional/:brand/:view?" element={<RegionalBrand />} />
          <Route path="lookup/:brand?" element={<Lookup />} />
          <Route element={<RB />}>
            <Route path="new" element={<Workspaces />} />
            <Route path="w/:slug" element={<Brief />} />
            <Route path="w/:slug/setup/:step?" element={<Onboarding />} />
            <Route path="w/:slug/building" element={<Building />} />
            <Route path="w/:slug/b/:brand/:tab?" element={<BrandPage />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
      </SessionProvider>
    </BrowserRouter>
  );
}

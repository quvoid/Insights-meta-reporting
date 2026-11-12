import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { api } from './api.js';
import Landing from './pages/Landing.jsx';
import Auth from './pages/Auth.jsx';
import Workspaces from './pages/Workspaces.jsx';
import Onboarding from './pages/Onboarding.jsx';
import Building from './pages/Building.jsx';
import Brief from './pages/Brief.jsx';
import BrandPage from './pages/BrandPage.jsx';

const Session = createContext(null);
export const useSession = () => useContext(Session);

export function Wordmark() {
  return <Link to="/" className="wordmark" aria-label="RivalBrief home"><span className="wm-mark" aria-hidden="true" />RivalBrief</Link>;
}

function RequireUser({ children }) {
  const { user } = useSession();
  const loc = useLocation();
  if (user === undefined) return <div className="page-loading" aria-busy="true">Loading</div>;
  if (!user) return <Navigate to={`/signin?next=${encodeURIComponent(loc.pathname)}`} replace />;
  return children;
}

export default function App() {
  const [user, setUser] = useState(undefined);
  const [bootErr, setBootErr] = useState('');
  // Only a 401 means "signed out". Any other failure is shown, not mistaken for a sign-out.
  const refresh = useCallback(() => api('/session').then((r) => { setUser(r.user); setBootErr(''); })
    .catch((e) => { if (e.status === 401) setUser(null); else { setUser(null); setBootErr(e.message); } }), []);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => { window.scrollTo(0, 0); }, [useLocation().pathname]);

  return (
    <Session.Provider value={{ user, refresh, setUser }}>
      {bootErr && <p className="boot-err" role="alert">{bootErr}</p>}
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/signin" element={<Auth mode="signin" />} />
        <Route path="/signup" element={<Auth mode="signup" />} />
        <Route path="/app" element={<RequireUser><Workspaces /></RequireUser>} />
        <Route path="/w/:slug/setup/:step?" element={<RequireUser><Onboarding /></RequireUser>} />
        <Route path="/w/:slug/building" element={<RequireUser><Building /></RequireUser>} />
        <Route path="/w/:slug" element={<RequireUser><Brief /></RequireUser>} />
        <Route path="/w/:slug/b/:brand/:tab?" element={<RequireUser><BrandPage /></RequireUser>} />
        <Route path="*" element={<div className="notfound"><Wordmark /><h1>Page not found</h1><Link to="/" className="btn">Back to home</Link></div>} />
      </Routes>
    </Session.Provider>
  );
}

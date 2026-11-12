import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import { api } from './api.js';
import './rb.css';

// Signed-in user and their workspaces. Only a 401 means "signed out".
const Session = createContext({ user: null, refresh: () => {}, setUser: () => {} });
export const useSession = () => useContext(Session);

export function SessionProvider({ children }) {
  const [user, setUser] = useState(undefined);
  const refresh = useCallback(() => api('/session').then((r) => setUser(r.user))
    .catch((e) => { if (e.status !== 401) console.warn('session check failed:', e.message); setUser(null); }), []);
  useEffect(() => { refresh(); }, [refresh]);
  return <Session.Provider value={{ user, refresh, setUser }}>{children}</Session.Provider>;
}

export function Wordmark() {
  return <Link to="/" className="wordmark">Schbang × Creator Ads</Link>;
}

// Scopes the workspace pages' styles inside the app layout.
export function RB() { return <div className="rb"><Outlet /></div>; }

// Gate for the whole app: signed-out visitors go to /login and come back after.
export function RequireUser({ children }) {
  const { user } = useSession();
  const loc = useLocation();
  if (user === undefined) return <div className="boot" aria-busy="true" />;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  return children;
}

// Auth layout: the sign-in and sign-up card on its own page. Signed-in users go straight to the app.
export function AuthLayout() {
  const { user } = useSession();
  if (user === undefined) return <div className="boot" aria-busy="true" />;
  if (user) return <Navigate to="/app" replace />;
  return <div className="rb"><Outlet /></div>;
}

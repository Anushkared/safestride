import {createContext, lazy, Suspense, useCallback, useContext, useEffect, useState} from 'react';
import {Bookmark, Footprints, Menu, Moon, Radio, Sun, X} from 'lucide-react';
import {Link, NavLink, Route, Routes, useLocation} from 'react-router-dom';
import {api, disclaimer} from './services';
import Landing from './Landing';

const Dashboard = lazy(() => import('./Dashboard'));
const Tools = lazy(() => import('./Tools'));
const Account = lazy(() => import('./Account'));
const AppState = createContext(null);
const defaults = {theme:'light', map_theme:'standard', night_mode:false, safety_preference:.5, max_detour:30, history_enabled:false, trusted_contact:''};
export const useApp = () => useContext(AppState);

export function Brand() {
  return <Link className="brand" to="/" aria-label="SafeStride home"><img src="/logo.svg" alt="" /><span>Safe<span>Stride</span></span></Link>;
}

export function Disclaimer() {
  return <p className="disclaimer">{disclaimer}</p>;
}

function Header() {
  const {account, prefs, updatePrefs, notify} = useApp();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const landing = location.pathname === '/';
  useEffect(() => setOpen(false), [location]);
  const toggleTheme = () => updatePrefs({theme: prefs.theme === 'dark' ? 'light' : 'dark'}).catch(error => notify(error.message, true));
  return <header className="site-header"><div className="header-inner">
    <Brand />
    <button type="button" className="icon-button mobile-menu" aria-label={open ? 'Close navigation' : 'Open navigation'} aria-expanded={open}
      onClick={() => setOpen(!open)}>{open ? <X /> : <Menu />}</button>
    <nav className={'main-nav' + (open ? ' open' : '')} aria-label="Main navigation">
      {landing && <NavLink to="/" end>Home</NavLink>}
      <NavLink to="/routes"><Footprints className="app-nav-icon" />Explore Routes</NavLink>
      {landing && <><a href="#how" onClick={() => setOpen(false)}>How It Works</a><a href="#features" onClick={() => setOpen(false)}>Safety Features</a></>}
      {!landing && <><NavLink to="/saved"><Bookmark className="app-nav-icon" />Saved Routes</NavLink><NavLink to="/report">Report a Spot</NavLink><NavLink to="/settings">Settings</NavLink></>}
      <NavLink to="/about">About</NavLink>
      <NavLink to="/account" className={landing ? 'home-account-nav' : undefined}>{account ? 'Account' : 'Log in'}</NavLink>
    </nav>
    <div className="header-actions"><button className="icon-button theme-button" type="button" onClick={toggleTheme} aria-label="Toggle theme">{prefs.theme === 'dark' ? <Sun /> : <Moon />}</button>
      <Link className="emergency-link" to="/emergency"><Radio /> <span>Emergency<span className="emergency-word"> Assistance</span></span></Link>
      {landing && <Link to="/account" className="button primary header-cta">{account ? 'Account' : 'Log in'}</Link>}</div>
  </div></header>;
}

export default function App() {
  const [prefs, setPrefs] = useState(defaults);
  const [health, setHealth] = useState(null);
  const [account, setAccount] = useState(undefined);
  const [toast, setToast] = useState(null);
  const location = useLocation();
  useEffect(() => { if (!location.hash) window.scrollTo(0, 0); }, [location.pathname, location.hash]);
  useEffect(() => { document.documentElement.dataset.theme = prefs.theme; }, [prefs.theme]);
  const notify = useCallback((message, error = false) => {
    if (message) setToast({message, error});
  }, []);
  const connect = useCallback(async () => {
    const results = await Promise.allSettled([api('/health'), api('/preferences')]);
    if (results[1].status === 'fulfilled') setPrefs(results[1].value);
    setHealth(results[0].status === 'fulfilled' ? results[0].value : {error: true});
  }, []);
  useEffect(() => {
    connect().then(() => api('/account')).then(setAccount).catch(() => setAccount(null));
  }, [connect]);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5500);
    return () => clearTimeout(timer);
  }, [toast]);
  const updatePrefs = async changes => {
    const updated = await api('/preferences', {method:'PUT', data:changes});
    setPrefs(updated);
    return updated;
  };
  const changeAccount = async (action, data) => {
    const updated = await api('/account/' + action, {method:'POST', data});
    setAccount(updated);
    setPrefs(defaults);
    await connect();
  };
  return <AppState.Provider value={{account, changeAccount, prefs, health, updatePrefs, notify, connect}}>
    <a href="#main" className="skip-link">Skip to content</a>
    <Header />
    {health?.mode === 'demo' && <div className="demo-banner"><span></span>DEMONSTRATION MODE — Illustrative data, not real-world safety information.</div>}
    <Suspense fallback={<main id="main" className="page"><div className="skeleton" aria-label="Loading page" /></main>}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/routes" element={<Dashboard />} />
        <Route path="/account" element={<Account />} />
        {['saved','report','settings','emergency','about'].map(page => <Route key={page} path={'/' + page} element={<Tools page={page} key={page} />} />)}
        <Route path="*" element={<main id="main" className="page"><h1>Page unavailable</h1><Link to="/">Return to SafeStride</Link></main>} />
      </Routes>
    </Suspense>
    {toast && <div className={'toast' + (toast.error ? ' error' : '')} role="status">{toast.message}<button className="icon-button" type="button" aria-label="Dismiss notification" onClick={() => setToast(null)}><X /></button></div>}
  </AppState.Provider>;
}

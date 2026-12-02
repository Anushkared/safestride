import {useState} from 'react';
import {LogIn, LogOut, UserRound} from 'lucide-react';
import {Link} from 'react-router-dom';
import {useApp} from './App';

export default function Account() {
  const {account, changeAccount} = useApp();
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const title = account ? 'Your account' : creating ? 'Create an account' : 'Log in';

  async function submit(action, data) {
    setBusy(true);
    setError('');
    try {
      await changeAccount(action, data);
      setCreating(false);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function submitCredentials(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    submit(creating ? 'register' : 'login', data);
  }

  return <main id="main" className="page account-page">
    <div className="page-head">
      <div className="large-icon"><UserRound size={22} /></div>
      <h1>{title}</h1>
      <p>{account ? 'Access your saved routes and preferences.' : 'Save routes and preferences to your SafeStride account.'}</p>
    </div>
    <section className="page-card" aria-label={title}>
      {account === undefined ? <p role="status">Checking sign-in status…</p> : account ? <>
        <p className="account-email">Signed in as <strong>{account.email}</strong></p>
        <div className="form-actions">
          <Link to="/saved" className="button primary">Saved routes</Link>
          <button className="button outline" type="button" disabled={busy} onClick={() => submit('logout')}>
            <LogOut size={17}/>{busy ? 'Signing out…' : 'Sign out'}
          </button>
        </div>
      </> : <>
        <form onSubmit={submitCredentials}>
          <label htmlFor="account-email">Email address</label>
          <input id="account-email" name="email" type="email" autoComplete="username" maxLength={254} required disabled={busy} />
          <label htmlFor="account-password">Password</label>
          <input key={creating} id="account-password" name="password" type="password" minLength={creating ? 10 : undefined}
            maxLength={128} autoComplete={creating ? 'new-password' : 'current-password'}
            aria-describedby={creating ? 'password-help' : undefined} required disabled={busy} />
          {creating && <p id="password-help">Use at least 10 characters.</p>}
          <div className="form-actions">
            <button className="button primary" type="submit" disabled={busy}>
              <LogIn size={17}/>{busy ? 'Please wait…' : title}
            </button>
            <button className="button outline" type="button" disabled={busy} onClick={() => {setError(''); setCreating(!creating);}}>
              {creating ? 'Back to login' : 'Create an account'}
            </button>
          </div>
        </form>
        <Link className="inline-link" to="/routes">Continue as a guest</Link>
      </>}
      {error && <p className="field-error" role="alert">{error}</p>}
    </section>
  </main>;
}

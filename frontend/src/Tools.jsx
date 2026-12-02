import {useEffect, useMemo, useState} from 'react';
import {Bookmark, Copy, Crosshair, FileWarning, HeartPulse, MapPin, Phone, Radio, Settings2, Share2, Shield, Trash2} from 'lucide-react';
import {Link} from 'react-router-dom';
import {Disclaimer, useApp} from './App';
import MapView from './MapView';
import {api, coordinatesFromText, copyText, date, formatRouteScore, geolocate, km, mins, percent, pointParams, shareText} from './services';

function Page({Icon, kicker, title, intro, children}) {
  return <main id="main" className="page"><div className="page-head"><div className="eyebrow"><Icon size={17}/>{kicker}</div><h1>{title}</h1><p>{intro}</p></div>{children}</main>;
}

function useList(path, ready = true) {
  const [data,setData] = useState(null);
  const [error,setError] = useState('');
  const reload = () => api(path).then(items => {setData(items);setError('');}).catch(err => setError(err.message));
  useEffect(() => {if(ready) reload();}, [path,ready]);
  return {data,error,reload};
}

function Saved() {
  const {health, notify} = useApp();
  const {data,error,reload} = useList('/saved-routes', !!health && !health.error);
  return <Page Icon={Bookmark} kicker="YOUR JOURNEYS" title="Saved routes" intro="Reanalyse a saved trip to check the latest available indicators.">
    {health?.error && <p className="field-error" role="alert">The SafeStride backend is unavailable.</p>}
    {error && <p className="field-error" role="alert">{error} <button type="button" className="text-button" onClick={reload}>Retry</button></p>}
    {!data && !error && !health?.error && <div className="skeleton" aria-label="Loading saved routes"/>}
    {data?.length === 0 && <div className="page-card empty-state"><Bookmark size={31}/><h2>No saved routes yet</h2><p>Save a route from the planner to find it here.</p><Link className="button primary" to="/routes">Explore routes</Link></div>}
    <div className="saved-list">{data?.map(item => <article className="page-card saved-item" key={item.id}>
      <div className="large-icon"><Bookmark size={23}/></div><div><h2>{item.name}</h2>
      <p>{km(item.distance_m)} · {mins(item.duration_s)} · {item.mode === 'demo' ? 'Illustrative trip' : 'Live-data snapshot'}</p>
      <small>Originally analysed {date(item.analysed_at)}{item.observed_score != null ? ' · ' + formatRouteScore(item.observed_score) + ' observed · ' + percent(item.confidence) + ' confidence' : ' · Score unavailable'}</small></div>
      <div className="saved-actions">{health?.mode === item.mode && <Link className="button outline" to="/routes" state={{trip:item}}>Reanalyse route</Link>}
        <button type="button" className="icon-button" aria-label={'Delete ' + item.name} onClick={async () => {
          try {await api('/saved-routes/' + item.id,{method:'DELETE'});await reload();notify('Saved route deleted.');} catch(err) {notify(err.message,true);}
        }}><Trash2 size={19}/></button></div></article>)}</div>
  </Page>;
}

function Settings() {
  const {prefs, updatePrefs, notify, health} = useApp();
  const [form, setForm] = useState(prefs);
  const [saving, setSaving] = useState(false);
  const [clearing, setClearing] = useState(false);
  useEffect(() => setForm(prefs), [prefs]);
  const change = (key,value) => setForm(prev => ({...prev,[key]:value}));
  return <Page Icon={Settings2} kicker="PREFERENCES" title="Make it your walk" intro="Set your default routing preferences, theme and privacy choices.">
    <form className="page-card settings-form" onSubmit={async event => {
      event.preventDefault();setSaving(true);
      try {await updatePrefs(form);notify('Preferences saved.');} catch(err) {notify(err.message,true);} finally {setSaving(false);}
    }}>
      <h2>Route planning</h2>
      <label className="check-row"><input type="checkbox" checked={form.night_mode} onChange={e => change('night_mode',e.target.checked)}/> Enable Night Safety Mode by default</label>
      <label>Safety versus speed <strong>{percent(form.safety_preference)}</strong><input type="range" min={0} max={1} step={.05}
        value={form.safety_preference} onChange={e => change('safety_preference',Number(e.target.value))}/></label>
      <label>Maximum detour <strong>{form.max_detour}%</strong><input type="range" min={0} max={100} step={5}
        value={form.max_detour} onChange={e => change('max_detour',Number(e.target.value))}/></label>
      <h2>Appearance</h2><div className="settings-columns">
        <label>Interface theme<select value={form.theme} onChange={e => change('theme',e.target.value)}><option value="light">Light</option><option value="dark">Dark</option></select></label>
        <label>Map theme<select value={form.map_theme} onChange={e => change('map_theme',e.target.value)}><option value="standard">Standard</option><option value="muted">Muted</option></select></label>
      </div>
      <h2>Privacy and sharing</h2>
      <label className="check-row"><input type="checkbox" checked={form.history_enabled} onChange={e => change('history_enabled',e.target.checked)}/> Save future searches, including precise endpoints</label>
      <p>Saved routes always retain their selected endpoints. Delete individual routes from Saved Routes.</p>
      <label>Trusted contact label <input placeholder="e.g. My roommate" maxLength={80} value={form.trusted_contact}
        onChange={e => change('trusted_contact',e.target.value)}/><small>Used in the share dialog. You choose the recipient on your device.</small></label>
      <div className="form-actions"><button type="submit" className="button primary" disabled={saving || !health || health.error}>{saving ? 'Saving…' : 'Save preferences'}</button>
        <button type="button" className="button outline" disabled={clearing} onClick={async () => {
          setClearing(true);
          try {await api('/history',{method:'DELETE'});notify('Search history cleared.');} catch(err) {notify(err.message,true);} finally {setClearing(false);}
        }}><Trash2 size={17}/>{clearing ? 'Clearing…' : 'Clear search history'}</button></div>
    </form>
  </Page>;
}

function Report() {
  const {health, prefs, notify} = useApp();
  const [point,setPoint] = useState(null);
  const [manual,setManual] = useState('');
  const [category,setCategory] = useState('');
  const [description,setDescription] = useState('');
  const [saving,setSaving] = useState(false);
  const [error,setError] = useState('');
  const {data,reload,error:listError} = useList('/reports', !!health?.mode);
  const points = useMemo(() => point ? [point] : [], [point]);
  const pick = coords => {setPoint(coords);setManual(coords[1].toFixed(6) + ', ' + coords[0].toFixed(6));setError('');};
  const submit = async event => {
    event.preventDefault();
    if (saving) return;
    setSaving(true);setError('');
    try {
      const coords = point || coordinatesFromText(manual);
      if (!coords) throw new Error('Enter latitude, longitude or choose a location on the map.');
      await api('/reports',{method:'POST',data:{coordinates:coords,category,description}});
      setDescription('');setCategory('');setManual('');setPoint(null);await reload();
      notify('Submitted as an unverified community report.');
    } catch(err) {setError(err.message);} finally {setSaving(false);}
  };
  return <Page Icon={FileWarning} kicker="COMMUNITY REPORTING" title="Report a spot" intro="Flag a broken streetlight, blocked footpath or another walking condition.">
    <div className="tools-grid"><form className="page-card report-form" onSubmit={submit}>
      <h2>New report</h2><p>Pick a point on the map or enter latitude, longitude.</p>
      <label>Report location<input placeholder="12.97730, 77.59180" value={manual} onChange={e => {setManual(e.target.value);setPoint(null);}} required/></label>
      <label>Category<select value={category} required onChange={e => setCategory(e.target.value)}>
        <option value="">Select a category</option>{health?.report_categories?.map(name => <option key={name}>{name}</option>)}</select></label>
      <label>Description <small>(optional)</small><textarea maxLength={400} value={description} onChange={e => setDescription(e.target.value)}
        rows={4} placeholder="Describe the physical condition. Leave out names and personal details."/></label>
      <p className="faint">Reports start as pending and are labelled “Unverified community report”.</p>
      {error && <p className="field-error" role="alert">{error}</p>}
      <button type="submit" className="button primary" disabled={saving || !health?.mode}>{saving ? 'Submitting…' : 'Submit report'}</button>
    </form>{health?.mode ? <MapView demo={health.mode === 'demo'} muted={prefs.map_theme === 'muted'} picking reportMode points={points} onPick={pick} reports={data || []}/> :
      <div className="map-frame skeleton" aria-label="Map unavailable until the backend connects"/>}</div>
    <div className="page-card report-history"><h2>Your submissions</h2>{listError && <p className="field-error" role="alert">{listError}</p>}
      {data?.filter(item => item.own).length === 0 && <p>No reports submitted yet.</p>}
      {data?.filter(item => item.own).map(item => <article className="submission" key={item.id}><div>
        <strong>{item.category}</strong><p>{item.description}</p><small>{date(item.created_at)}</small></div>
        <span className="status-tag">{item.status === 'pending' ? 'Pending · Unverified community report' : item.status}</span></article>)}</div>
  </Page>;
}

function Emergency() {
  const {health, prefs, notify} = useApp();
  const [current,setCurrent] = useState(null);
  const [facilities,setFacilities] = useState([]);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [consent,setConsent] = useState(false);
  const [searched,setSearched] = useState(false);
  const acquire = async () => {
    setBusy(true);setError('');setConsent(false);setFacilities([]);setSearched(false);
    try {
      const coords = await geolocate();
      setCurrent(coords);
      if (health?.mode === 'real') {
        const result = await api('/facilities/nearby?' + pointParams(coords));
        setFacilities(result.facilities);setSearched(true);
      } else if (health?.mode === 'demo') setError('Nearby real facilities are unavailable in demonstration mode.');
      else setError('The backend is unavailable for facility lookups.');
    } catch(err) {setError(err.message);} finally {setBusy(false);}
  };
  const coordinates = current ? current[1].toFixed(5) + ', ' + current[0].toFixed(5) : '';
  const snapshot = 'SafeStride location snapshot\n' + coordinates;
  return <Page Icon={Radio} kicker="EMERGENCY ASSISTANCE" title="Emergency assistance" intro="If you are in immediate danger in India, call the national emergency number.">
    <div className="emergency-hero"><div className="emergency-symbol"><Phone size={33}/></div><div><h2>112</h2>
      <p>India’s emergency number for police, fire and medical assistance</p></div><a href="tel:112" className="button danger"><Phone size={18}/> Call 112</a></div>
    <p className="dispatch-note">SafeStride does not automatically dispatch emergency services.</p>
    <div className="tools-grid emergency-grid"><section className="page-card"><div className="large-icon"><MapPin size={23}/></div>
      <h2>Location snapshot</h2><p>Get your coordinates to share a one-time snapshot{prefs.trusted_contact ? ' with ' + prefs.trusted_contact : ''}.</p>
      <button className="button outline" type="button" onClick={acquire} disabled={busy}><Crosshair size={17}/>{busy ? 'Getting location…' : 'Use my current location'}</button>
      {error && <p className="field-error" role="alert">{error}</p>}
      {current && <div><p className="coordinate-value">{coordinates}</p>
        <label className="check-row"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)}/> I want to copy or share my precise location</label>
        <div className="form-actions"><button type="button" className="button outline" disabled={!consent} onClick={() =>
          copyText(snapshot).then(() => notify('Location snapshot copied.')).catch(err => notify(err.message,true))}><Copy size={17}/> Copy location</button>
        <button type="button" className="button primary" disabled={!consent} onClick={() =>
          shareText('SafeStride location snapshot',snapshot).then(message => notify(message)).catch(err => notify(err.message,true))}><Share2 size={17}/> Share location</button></div></div>}
    </section><section className="page-card"><div className="large-icon"><HeartPulse size={23}/></div><h2>Nearby hospitals and police</h2>
      <p>Mapped straight-line proximity. Facilities may be closed, unstaffed or unavailable.</p>
      {facilities.length ? <ul className="facilities-list">{facilities.map((item,i) => <li key={i}><strong>{item.name}</strong><small>{item.kind} · {item.proximity_m} m</small></li>)}</ul> :
        <p>{searched ? 'No mapped facilities found within the lookup area.' : 'Grant location permission to look up nearby facilities.'}</p>}
    </section></div><Disclaimer/>
  </Page>;
}

function About() {
  const {health} = useApp();
  const {data} = useList('/data-sources', !!health?.mode);
  return <Page Icon={Shield} kicker="DATA TRANSPARENCY" title="About SafeStride" intro="A pedestrian route comparison project by Team Merge Conflicts.">
    <div className="tools-grid"><section className="page-card"><h2>How to read the evidence</h2><p>Observed scores summarise the available route indicators. Data coverage tracks which indicators were found. Evidence confidence also accounts for their configured reliability.</p>
      <p>Scores are heuristic estimates. Conditions can change, map data can be wrong, and a mapped facility may be unavailable. Unknown lighting is shown separately from mapped unlit segments.</p></section>
      <section className="page-card"><h2>Your privacy</h2><p>Saved routes, preferences and your reports belong to your account when you are signed in, or to your browser session when you use SafeStride as a guest. Precise search history requires opt-in. You can clear history and delete saved routes.</p>
      <p>In real mode, place searches and requested coordinates are shared with the listed providers to fulfil your request. Location sharing is a snapshot you explicitly control.</p><Link className="inline-link" to="/settings">Manage preferences</Link></section></div>
    <section className="page-card source-list"><h2>Data sources</h2>{data?.sources.map(source => <article key={source.name}><strong>{source.name}</strong><p>{source.purpose}</p>{source.url && <a className="inline-link" href={source.url}>Source documentation</a>}</article>)}
      {!data && <p>Provider information appears when the app connects to the backend.</p>}</section>
    <Disclaimer/>
  </Page>;
}

const pages = {saved:Saved, settings:Settings, report:Report, emergency:Emergency, about:About};
export default function Tools({page}) {
  const Screen = pages[page];
  return <Screen/>;
}

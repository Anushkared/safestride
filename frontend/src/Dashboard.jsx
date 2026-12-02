import {useEffect, useMemo, useRef, useState} from 'react';
import {ArrowDownUp, Bike, Bookmark, Car, ChevronDown, CircleDot, Clock3, Footprints, LocateFixed, MapPin, MoonStar, Radio, Route, Search, Share2, SlidersHorizontal, X} from 'lucide-react';
import {Link, useLocation} from 'react-router-dom';
import {Disclaimer, useApp} from './App';
import Analysis, {RouteDetails} from './Analysis';
import DavanagereDirectory from './DavanagereDirectory';
import MapView from './MapView';
import {api, geolocate, km, kolkataDeparture, mins, percent, pointParams, resolvePlaceInput, ROUTE_SCORE_MAX, routePoints, routeSummary, shareText, suggestPlaces} from './services';
import {shopHoursStatus} from './shopHours';
import {googleDirectionsUrl} from './googleMaps';
import {districtPresets} from './districtPresets';

const names = {origin:'Starting point', destination:'Destination'};
const tripModes = [['walk','Walk',Footprints],['bicycle','Bicycle',Bike],['motorbike','Motorbike',Route],['cab','Cab',Car]];
const settingsOf = ({night_mode, safety_preference, max_detour}) => ({night_mode, safety_preference, max_detour});
const cityExamples = [
  {city:'Bengaluru', origin:{name:'Kasturba Road, Bengaluru', coordinates:[77.5981,12.9758]},
    destination:{name:'Mahatma Gandhi Road, Bengaluru', coordinates:[77.602,12.9766]}},
  {city:'Davanagere', origin:{name:'Davanagere Railway Station', coordinates:[75.9195682,14.4679807]},
    destination:{name:'Old Bus Stand, Davanagere', coordinates:[75.9226834,14.4671079]}},
];
const examplePlaces = [...cityExamples, ...districtPresets].flatMap(({origin, destination}) => [origin, destination]);
const normaliseExampleName = name => name.toLowerCase().replace(/[,\s]+/g, ' ').trim();

function LocationField({field, text, chosen, change, choose, pick, picking, lookup = {}, onSearch, onSubmit, disabled, catalog}) {
  const {choices,error,busy} = lookup;
  const [focused, setFocused] = useState(false);
  const [active, setActive] = useState(-1);
  const [dismissed, setDismissed] = useState(false);
  const input = useRef(null);
  const suggestions = focused && !choices && !disabled ?
    (chosen || text.trim().length < 2 ? catalog.slice(0,6) : suggestPlaces(text, catalog)) : [];
  const options = dismissed ? [] : choices || suggestions;
  const showSearch = focused && !dismissed && !disabled && !choices && !chosen && text.trim().length >= 2;
  const listId = field + '-suggestions';
  const expanded = options.length > 0 || showSearch;
  const Icon = field === 'origin' ? CircleDot : MapPin;
  useEffect(() => {
    if (active >= 0) document.getElementById(listId + '-' + active)?.scrollIntoView({block:'nearest'});
  }, [active, listId]);
  const select = option => {
    setActive(-1);
    setDismissed(true);
    choose(option);
  };
  const toggleDropdown = () => {
    setActive(-1);
    if (expanded) setDismissed(true);
    else {
      input.current?.focus();
      setFocused(true);
      setDismissed(false);
    }
  };
  const search = () => {
    input.current?.focus();
    setDismissed(false);
    setActive(-1);
    onSearch(field);
  };
  const handleKeys = event => {
    if (event.key === 'Escape' && (options.length || showSearch)) {
      event.preventDefault();
      setDismissed(true);
      setActive(-1);
    } else if (options.length && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
      event.preventDefault();
      const direction = event.key === 'ArrowDown' ? 1 : -1;
      setActive(previous => previous < 0 ? (direction > 0 ? 0 : options.length - 1) :
        (previous + direction + options.length) % options.length);
    }
  };
  return <div className="location-field" onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) {setFocused(false);setActive(-1);}
  }}>
    <div className="location-label-row">
      <label htmlFor={field}>{names[field]}</label>
      <button type="button" className="text-button field-pick" onClick={() => pick(field)}
        aria-label={(picking === field ? 'Cancel map selection for ' : 'Pick on map for ') + names[field].toLowerCase()} aria-pressed={picking === field}>
        <MapPin size={13}/>{picking === field ? 'Cancel selection' : 'Pick on map'}</button>
    </div>
    <form onSubmit={event => {
      event.preventDefault();
      if (options[active]) select(options[active]);
      else if (!disabled) onSubmit(field);
    }}
      className={'location-input' + (chosen ? ' has-location' : '')}>
      <Icon size={18}/>
      <input ref={input} id={field} placeholder={field === 'origin' ? 'Enter a starting point' : 'Where are you walking?'} autoComplete="off"
        role="combobox" aria-autocomplete="list" aria-expanded={options.length > 0} aria-controls={options.length ? listId : undefined}
        aria-activedescendant={options[active] ? listId + '-' + active : undefined}
        onFocus={() => {setFocused(true);setDismissed(false);}}
        onKeyDown={handleKeys} value={text}
        onChange={event => {setFocused(true);setActive(-1);setDismissed(false);change(event.target.value);}} />
      {text && <button type="button" className="field-button" onClick={() => change('')}
        aria-label={'Clear ' + names[field].toLowerCase()}><X size={15}/></button>}
      <button type="button" className="field-button" aria-label={'Search ' + names[field].toLowerCase()} title="Show matching places"
        onClick={search}
        disabled={disabled || busy || text.trim().length < 2}><Search size={17}/></button>
      <button type="button" className="field-button field-dropdown" aria-label={names[field] + ' dropdown'}
        aria-expanded={expanded} aria-controls={expanded && options.length ? listId : undefined}
        title={'Browse ' + names[field].toLowerCase() + ' suggestions'} onClick={toggleDropdown} disabled={disabled}>
        <ChevronDown size={17}/>
      </button>
    </form>
    {busy && <div className="skeleton small" role="status" aria-label="Searching places"/>}
    {error && <p className="field-error" role="alert">{error}</p>}
    {expanded && <div className={'places' + (focused ? ' places-dropdown' : '')}>
      {options.length > 0 && <div id={listId} role="listbox" aria-label={names[field] + ' suggestions'}>
        {options.map((option,i) => <button type="button" key={i} id={listId + '-' + i} role="option" aria-selected={active === i}
          tabIndex={-1} onPointerDown={event => event.preventDefault()} onClick={() => select(option)}>
          <strong>{option.name}</strong><small>{option.address}</small></button>)}
      </div>}
      {!choices && suggestions.some(place => place.source === 'OpenStreetMap') && <p>
        <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
      </p>}
      {showSearch && <button type="button" className="places-search" onClick={search}>
        <Search size={15}/> Search for “{text.trim()}”
      </button>}
    </div>}
  </div>;
}

function RouteCard({route, index, active, onSelect, onDetail, onSave, onShare}) {
  const walking = !route.travel_mode || route.travel_mode === 'walk';
  const Icon = tripModes.find(([key]) => key === (route.travel_mode || 'walk'))[2];
  const title = route.labels.find(label => ['Safety-prioritised route','Shortest walking route','Shortest of returned routes','Balanced route','Quickest of returned routes'].includes(label)) || (walking ? 'Walking alternative' : 'Route alternative');
  const extra = route.additional_time_s ? (route.additional_time_s > 0 ? '+' : '−') + mins(Math.abs(route.additional_time_s)) : (walking ? 'Walking baseline' : 'Time baseline');
  return <article className={'route-card' + (active ? ' chosen' : '')}>
    <button className="route-selection" type="button" aria-pressed={active} onClick={onSelect}>
      <span className="route-icon"><Icon size={18}/></span><span><strong>{title}</strong><small>Route {index + 1}{walking && ' · ' + route.classification}</small></span>
      {walking && <span className="card-score">{routePoints(route.observed_score) ?? '—'}<small>{route.observed_score == null ? 'No score' : '/' + ROUTE_SCORE_MAX}</small></span>}
    </button>
    <div className="route-meta"><span><Clock3 size={14}/>{mins(route.duration_s)}</span><span>{km(route.distance_m)}</span><span>{extra}</span></div>
    {walking && <div className="route-evidence"><span>{percent(route.confidence)} confidence</span><span>{percent(route.data_coverage)} coverage</span></div>}
    {active && <div className="route-notes">
      {route.labels.filter(label => label !== title).map(label => <span key={label}>{label}</span>)}
      {route.favourable.length > 0 && <p>Favourable indicators: {route.favourable.join(', ')}.</p>}
      {route.warnings.slice(0,2).map(warning => <p key={warning} className="route-warning">{warning}</p>)}
    </div>}
    <div className="route-actions"><button type="button" className="text-button" onClick={onDetail}>View details</button>
      <button type="button" className="icon-button" aria-label={'Save route ' + (index+1)} onClick={onSave}><Bookmark size={16}/></button>
      <button type="button" className="icon-button" aria-label={'Share route ' + (index+1)} onClick={onShare}><Share2 size={16}/></button></div>
  </article>;
}

export default function Dashboard() {
  const {account, health, prefs, notify, connect} = useApp();
  const location = useLocation();
  const [fields, setFields] = useState({origin:null,destination:null});
  const [texts, setTexts] = useState({origin:'',destination:''});
  const [lookups, setLookups] = useState({});
  const [travelMode,setTravelMode] = useState('walk');
  const [shopTime,setShopTime] = useState(() => new Date());
  const [result, setResult] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [controls, setControls] = useState(settingsOf(prefs));
  const [districtId, setDistrictId] = useState(districtPresets[0].id);
  const districtPreset = districtPresets.find(item => item.id === districtId) || districtPresets[0];
  const [depart, setDepart] = useState('');
  const [showDeparture, setShowDeparture] = useState(false);
  const [india, setIndia] = useState(true);
  const [picking, setPicking] = useState(null);
  const [current, setCurrent] = useState(null);
  const [locating, setLocating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [history, setHistory] = useState([]);
  const [mappedPlaces, setMappedPlaces] = useState([]);
  const [cityDirectory, setCityDirectory] = useState(null);
  const [compare, setCompare] = useState(false);
  const [open, setOpen] = useState(true);
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [share, setShare] = useState(null);
  const [includeLocation, setIncludeLocation] = useState(false);
  const lastOptions = useRef('');
  const pending = useRef(null);
  const awaitingChoice = useRef(false);
  const first = useRef(false);
  const locationRevision = useRef(0);
  const analysisRef = useRef(null);
  const mapRegionRef = useRef(null);
  const shareDialog = useRef(null);
  const selected = result?.routes.find(route => route.id === selectedId) || result?.routes[0];
  const chosenGeometry = selected?.geometry;
  const points = useMemo(() => chosenGeometry?.coordinates || [fields.origin?.coordinates,fields.destination?.coordinates].filter(Boolean), [chosenGeometry,fields]);
  const mode = health?.mode;
  const catalog = useMemo(() => {
    if (mode === 'demo') return health.demo_places;
    const recent = prefs.history_enabled ? history.flatMap(({origin,destination}) => [origin,destination]) : [];
    const directoryPlaces = cityDirectory?.Shops.filter(shop => shop.coordinates).map(shop =>
      ({name:shop.name, address:shop.address_or_area, coordinates:shop.coordinates, source:shop.location_source})) || [];
    return [...examplePlaces, ...directoryPlaces, ...mappedPlaces, ...recent];
  }, [mode, health?.demo_places, cityDirectory, mappedPlaces, prefs.history_enabled, history]);
  const walking = travelMode === 'walk';
  const modeLabel = tripModes.find(([key]) => key === travelMode)[1];
  const searching = Object.values(lookups).some(lookup => lookup.busy);
  const currentDeparture = walking && showDeparture ? depart : '';
  const optionsId = JSON.stringify([controls,currentDeparture,travelMode]);
  const shops = useMemo(() => (selected?.route_context?.osm?.shop_markers || []).map(shop =>
    ({...shop,status:shopHoursStatus(shop,shopTime)})), [selected,shopTime]);

  useEffect(() => {setControls(settingsOf(prefs));}, [prefs.night_mode, prefs.safety_preference, prefs.max_detour]);
  useEffect(() => {
    if (mode !== 'real') return;
    const controller = new AbortController();
    api('/locations/catalog', {signal:controller.signal}).then(setMappedPlaces).catch(() => {});
    api('/datasets/davanagere', {signal:controller.signal}).then(setCityDirectory).catch(() => {});
    return () => controller.abort();
  }, [mode]);
  useEffect(() => () => {pending.current?.abort();locationRevision.current++;}, []);
  useEffect(() => {
    const timer = setInterval(() => setShopTime(new Date()),60000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (prefs.history_enabled || result) api('/history').then(setHistory).catch(() => {});
  }, [prefs.history_enabled, result]);
  useEffect(() => {
    const dialog = shareDialog.current;
    if (share && dialog && !dialog.open) dialog.showModal();
  }, [share]);

  const loadRoutes = async (places, options, timing, variant = '/routes', transport = travelMode) => {
    if (!places.origin || !places.destination) {
      setError('Enter a starting point and destination.');
      return;
    }
    if (transport === 'walk' && showDeparture && !timing && variant === '/routes') {
      setError('Choose a departure time, or select Leave now.');
      return;
    }
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    lastOptions.current = JSON.stringify([options,timing,transport]);
    setBusy(true); setError('');
    try {
      const next = await api(variant, {method:'POST', signal:controller.signal,
        data:{...places, preferences:options, travel_mode:transport, departure:kolkataDeparture(timing)}});
      if (!controller.signal.aborted) {setResult(next); setSelectedId(next.routes[0]?.id);}
    } catch (err) {
      if (!controller.signal.aborted) {setError(err.message); setResult(null);}
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  };

  useEffect(() => {
    if (!mode || first.current) return;
    first.current = true;
    const saved = location.state?.trip;
    if (saved?.mode && saved.mode !== mode) {
      setError('This saved trip belongs to a different data mode.');
      return;
    }
    const locations = saved || (mode === 'demo' ? {origin:health.demo_places[0],destination:health.demo_places[1]} : null);
    if (locations?.origin && locations.destination) {
      const places = {origin:locations.origin,destination:locations.destination};
      setFields(places);setTexts({origin:places.origin.name,destination:places.destination.name});
      const transport = tripModes.some(([key]) => key === saved?.travel_mode) && mode !== 'demo' ? saved.travel_mode : 'walk';
      setTravelMode(transport);
      loadRoutes(places, settingsOf(prefs), '', '/routes/analyze', transport);
    }
  }, [mode]);

  useEffect(() => {
    if (!result || !fields.origin || !fields.destination || optionsId === lastOptions.current || (walking && showDeparture && !depart)) return;
    const id = setTimeout(() => loadRoutes(fields, controls, currentDeparture, '/routes/analyze'), 325);
    return () => clearTimeout(id);
  }, [optionsId, result, fields, showDeparture, depart]);

  const invalidate = () => {pending.current?.abort();setResult(null);setBusy(false);setError('');};
  const changeTravelMode = transport => {
    if (transport === travelMode) return;
    invalidate();
    setLookups({});
    awaitingChoice.current = false;
    setTravelMode(transport);
  };
  const update = (field, value, point) => {
    ++locationRevision.current;
    invalidate();
    setLookups(previous => Object.fromEntries(Object.entries(previous).filter(([key, lookup]) => key !== field && !lookup.busy)));
    awaitingChoice.current = false;
    setFields(prev => ({...prev,[field]:point || null}));
    setTexts(prev => ({...prev,[field]:value}));
    setPicking(null);
  };
  const selectPoint = (field, point, label) => {
    update(field, label, {name:label,coordinates:point});
    const revision = locationRevision.current;
    if (mode === 'real') api('/locations/reverse?' + pointParams(point)).then(place => {
      if (!place || revision !== locationRevision.current) return;
      setFields(previous => ({...previous,[field]:{...place,coordinates:point}}));
      setTexts(previous => ({...previous,[field]:place.name}));
    }).catch(() => {});
  };
  const useCurrent = async () => {
    setLocating(true);
    const revision = locationRevision.current;
    try {
      const point = await geolocate();
      setCurrent(point);
      if (mode === 'demo') notify('Location acquired. Demo routing uses illustrative locations only.');
      else if (revision === locationRevision.current) selectPoint('origin', point, 'Current location');
    } catch (err) {notify(err.message, true);}
    finally {setLocating(false);}
  };
  const swap = () => {
    ++locationRevision.current; invalidate();setPicking(null);
    setLookups({});
    awaitingChoice.current = false;
    setFields({origin:fields.destination,destination:fields.origin});
    setTexts({origin:texts.destination,destination:texts.origin});
  };
  const pick = point => {
    if (!picking) return;
    if (mode === 'demo') {
      const nearest = [...health.demo_places].sort((a,b) =>
        Math.hypot(a.coordinates[0]-point[0],a.coordinates[1]-point[1]) -
        Math.hypot(b.coordinates[0]-point[0],b.coordinates[1]-point[1]))[0];
      if (Math.hypot(nearest.coordinates[0]-point[0],nearest.coordinates[1]-point[1]) > .0017) {
        notify('Pick near a demo place or use its name in search.', true);return;
      }
      update(picking, nearest.name, nearest);
    } else selectPoint(picking, point, point[1].toFixed(5) + ', ' + point[0].toFixed(5));
  };
  const saveRoute = async route => {
    try {await api('/saved-routes', {method:'POST', data:{route_id:route.id}});notify(account ? 'Route saved to your account.' : 'Route saved to this browser session.');}
    catch (err) {notify(err.message,true);}
  };
  const showDetails = id => {
    setSelectedId(id);setShowAnalysis(true);
    if (window.matchMedia('(max-width: 900px)').matches) setTimeout(() => analysisRef.current?.scrollIntoView({behavior:'smooth',block:'start'}), 50);
  };
  const applyHistory = trip => {
    ++locationRevision.current;
    setLookups({});
    awaitingChoice.current = false;
    const locations = {origin:trip.origin,destination:trip.destination};
    setFields(locations);setTexts({origin:trip.origin.name,destination:trip.destination.name});
    loadRoutes(locations,controls,currentDeparture);
  };
  const resolveLocations = async (requested, route = false, selectBest = true) => {
    if (route && Object.keys(names).some(field => !fields[field] && !texts[field].trim())) {
      setError('Enter a starting point and destination.');
      return;
    }
    const unresolved = requested.filter(field => !route || !fields[field]);
    if (!unresolved.length) {
      loadRoutes(fields, controls, currentDeparture);
      return;
    }

    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    ++locationRevision.current;
    awaitingChoice.current = false;
    setError('');
    setPicking(null);
    setLookups(Object.fromEntries(unresolved.map(field => [field,{busy:true}])));
    const responses = await Promise.all(unresolved.map(async field => {
      try {
        if (mode === 'real' && selectBest) {
          const name = normaliseExampleName(texts[field]);
          const example = catalog.find(place => (examplePlaces.includes(place) || place.source === 'Reliance store locator') &&
            normaliseExampleName(place.name) === name);
          if (example) return [field,{place:example}];
        }
        const search = query => api('/locations/search?' + new URLSearchParams({q:query,india}), {signal:controller.signal});
        return [field,await resolvePlaceInput(texts[field],search,selectBest)];
      } catch (err) {
        return [field,{error:err.message}];
      }
    }));
    if (controller.signal.aborted) return;

    const resolved = {...fields};
    const labels = {...texts};
    const remaining = {};
    for (const [field, response] of responses) {
      if (response.place) {
        resolved[field] = response.place;
        labels[field] = response.place.name;
      } else remaining[field] = response;
    }
    setFields(resolved);
    setTexts(labels);
    setLookups(remaining);
    if (route && resolved.origin && resolved.destination) loadRoutes(resolved, controls, currentDeparture);
    else if (route) awaitingChoice.current = Object.values(remaining).every(lookup => lookup.choices);
  };
  const findRoutes = () => resolveLocations(Object.keys(names), true);
  const chooseMatch = (field, point) => {
    const resolved = {...fields,[field]:point};
    const resume = awaitingChoice.current;
    update(field,point.name,point);
    awaitingChoice.current = resume && (!resolved.origin || !resolved.destination);
    if (resume && resolved.origin && resolved.destination) loadRoutes(resolved,controls,currentDeparture);
  };
  const togglePick = field => {
    if (searching) {
      pending.current?.abort();
      setLookups({});
    }
    setPicking(picking === field ? null : field);
    if (picking !== field && window.matchMedia('(max-width: 680px)').matches) {
      mapRegionRef.current?.scrollIntoView({block:'start'});
    }
  };
  const summary = share && result ? routeSummary(result.origin,result.destination,share,result.mode,includeLocation ? current : null) : '';

  return <main id="main" className="dashboard">
    <div className="dashboard-head"><h1>Explore routes</h1>
      <p>Compare routes, travel times and shops along the way.</p></div>
    {health?.error && <div className="page-alert" role="alert">The SafeStride backend is unavailable.<button type="button" className="text-button" onClick={connect}>Retry connection</button></div>}
    <div className="dashboard-grid">
      <aside className="planner-panel" aria-labelledby="planner-heading">
        <div className="panel-title"><div className="panel-icon"><Route size={20}/></div><div><h2 id="planner-heading">Plan a {walking ? 'walk' : 'trip'}</h2><p>Choose your start and destination</p></div>
          <button type="button" className="icon-button collapse-control" aria-expanded={open} aria-label={open ? 'Collapse planner' : 'Expand planner'} onClick={() => setOpen(!open)}><ChevronDown size={19}/></button></div>
        <div className={'planner-content' + (open ? '' : ' collapsed')}>
          <div className="transport-picker" role="group" aria-label="Travel mode">
            {tripModes.map(([key,label,Icon]) => <button type="button" key={key} aria-pressed={travelMode === key}
              disabled={mode === 'demo' && key !== 'walk'} onClick={() => changeTravelMode(key)}><Icon size={18}/>{label}</button>)}
          </div>
          <div className="location-group">
            {Object.keys(names).map(field => <LocationField key={field} {...{field,picking}} text={texts[field]} chosen={fields[field]}
              change={value => update(field,value,null)} choose={point => chooseMatch(field,point)} disabled={!mode || busy || searching}
              lookup={lookups[field]} pick={togglePick} catalog={catalog} onSearch={key => resolveLocations([key],false,false)}
              onSubmit={key => texts.origin.trim() && texts.destination.trim() ? findRoutes() : resolveLocations([key])}/>)}
          </div>
          <div className="lookup-actions">
            <button type="button" className="text-button location-use" onClick={useCurrent} disabled={locating}><LocateFixed size={16}/>{locating ? 'Getting location…' : 'Use my current location'}</button>
            <button type="button" className="swap-button" aria-label="Swap starting point and destination" onClick={swap}><ArrowDownUp size={17}/></button>
          </div>
          <div className="planner-help">{mode === 'demo' ? 'Offline demo supports walking. Try Juniper Library, Cedar Metro or Aster Commons.' : 'Enter two place names or coordinates, then find routes. If several places match, choose from the results below that field.'}
            {mode === 'real' && <>
              <div className="city-examples">{cityExamples.map(example =>
                <button type="button" key={example.city} className="text-button" disabled={busy || searching}
                  onClick={() => applyHistory(example)}>Try {example.city}</button>)}</div>
              <div className="district-preset-row">
                <select aria-label="Karnataka district preset" value={districtId} disabled={busy || searching}
                  onChange={event => {
                    const chosen = districtPresets.find(item => item.id === event.target.value);
                    if (!chosen) return;
                    setDistrictId(chosen.id);
                    applyHistory(chosen);
                  }}>
                  {districtPresets.map(item => <option key={item.id} value={item.id}>{item.district} — {item.origin.name.split(',')[0]} → {item.destination.name.split(',')[0]}</option>)}
                </select>
                <button type="button" className="text-button" disabled={busy || searching} onClick={() => applyHistory(districtPreset)}>
                  Try {districtPreset.district} {walking ? 'walk' : 'trip'}
                </button>
              </div>
            </>}
          </div>
          {history.length > 0 && <details className="simple-details"><summary>Recent journeys</summary>{history.slice(0,5).map(trip =>
            <button className="text-button history-link" type="button" key={trip.id} onClick={() => applyHistory(trip)}>{trip.origin.name} → {trip.destination.name}</button>)}</details>}
          {walking && <div className="night-card"><span className="night-icon"><MoonStar size={19}/></span><div><strong>Night Safety Mode</strong><small>Prioritise mapped lighting</small></div>
            <button className="switch" type="button" role="switch" aria-checked={controls.night_mode} aria-label="Night Safety Mode"
              onClick={() => setControls({...controls,night_mode:!controls.night_mode})}><span/></button></div>}
          <details className="simple-details planner-options"><summary><SlidersHorizontal size={15}/> Routing preferences</summary>
            {walking && <>
            <label htmlFor="preference">Safety versus speed <strong>{Math.round(controls.safety_preference * 100)}%</strong></label>
            <input id="preference" type="range" min={0} max={1} step={.05} value={controls.safety_preference}
              onChange={e => setControls({...controls,safety_preference:Number(e.target.value)})}/>
            <div className="range-labels"><span>Fastest</span><span>Safety-prioritised</span></div>
            <label htmlFor="detour">Maximum detour <strong>{controls.max_detour}%</strong></label>
            <input id="detour" type="range" min={0} max={100} step={5} value={controls.max_detour}
              onChange={e => setControls({...controls,max_detour:Number(e.target.value)})}/>
            <label htmlFor="departure">Departure</label>
            <select id="departure" value={showDeparture ? 'later' : 'now'} onChange={e => setShowDeparture(e.target.value === 'later')}>
              <option value="now">Leave now</option><option value="later">Choose departure time</option></select>
            {showDeparture && <label>Departure time (Asia/Kolkata)<input type="datetime-local" value={depart} onChange={e => setDepart(e.target.value)}/></label>}</>}
            {mode !== 'demo' && <label className="check-row"><input type="checkbox" checked={india} onChange={e => setIndia(e.target.checked)}/> Prefer results in India</label>}
          </details>
          <button type="button" className="button primary full find-button" disabled={busy || searching || !mode} onClick={findRoutes}>
            <Route size={18}/>{searching ? 'Finding locations…' : busy ? 'Analysing routes…' : walking ? 'Find walking routes' : 'Find routes'}</button>
          {error && <p className="field-error" role="alert">{error}</p>}
          {busy && <div className="skeleton route-skeleton" aria-label="Analysing walking routes" role="status"/>}
          {result && <div className="results">
            <div className="results-title"><h3>{walking ? 'Walking alternatives' : modeLabel + ' routes'}</h3><span>{result.routes.length} found</span></div>
            {result.eligible_count < result.routes.length && <p className="route-warning">Some routes exceed your detour limit.</p>}
            {result.routes.map((route,index) => <RouteCard key={route.id} {...{route,index}} active={route.id === selected?.id}
              onSelect={() => setSelectedId(route.id)} onDetail={() => showDetails(route.id)} onSave={() => saveRoute(route)}
              onShare={() => {setIncludeLocation(false);setShare(route);}} />)}
          </div>}
        </div>
      </aside>
      <section className="map-region" aria-label="Interactive route map" ref={mapRegionRef}>
        {mode ? <MapView demo={mode === 'demo'} muted={prefs.map_theme === 'muted'} routes={result?.routes} selected={selected} onSelect={setSelectedId}
          origin={fields.origin} destination={fields.destination} current={mode === 'demo' ? null : current} picking={picking} onPick={pick}
          points={points} shops={shops}/> : <div className="map-frame skeleton" aria-label="Map unavailable until the backend connects"/>}
        <div className="map-below"><span><MapPin size={16}/>{mode === 'demo' ? 'Offline demo map' : 'Route overview'}</span><span>{selected ? km(selected.distance_m) + ' · ' + mins(selected.duration_s) : 'Enter two locations to begin'}</span></div>
        {selected && mode !== 'demo' && fields.origin?.coordinates && fields.destination?.coordinates &&
          <a className="button outline google-directions" href={googleDirectionsUrl(fields.origin.coordinates, fields.destination.coordinates, travelMode)}
            target="_blank" rel="noopener noreferrer"><MapPin size={16}/> Open directions in Google Maps</a>}
        {mode === 'real' && cityDirectory && <DavanagereDirectory tables={cityDirectory} busy={busy || searching}
          choose={(field, shop) => update(field, shop.name, {name:shop.name, coordinates:shop.coordinates})}/>}
      </section>
      <div className="analysis-wrap">
        <RouteDetails route={selected} result={result} shops={shops}/>
        <div ref={analysisRef}>
          <button type="button" className="button outline full analysis-mobile-toggle" onClick={() => setShowAnalysis(!showAnalysis)} aria-expanded={showAnalysis}>
            {showAnalysis ? 'Hide route analysis' : 'Show route analysis'}<ChevronDown size={17}/></button>
          <div className={showAnalysis ? 'analysis-content visible' : 'analysis-content'}><Analysis route={selected} {...{result,compare,setCompare,modeLabel}}/></div>
        </div>
      </div>
    </div>
    <div className="dashboard-footer"><Disclaimer/><Link to="/about">Data and privacy</Link></div>
    <Link to="/emergency" className="emergency-fab" aria-label="Emergency assistance"><Radio size={22}/></Link>
    {share && result && <dialog ref={shareDialog} aria-labelledby="share-title" className="modal" onCancel={() => setShare(null)}>
      <button type="button" autoFocus className="icon-button modal-close" onClick={() => setShare(null)} aria-label="Close sharing"><X/></button>
      <h2 id="share-title">Share route snapshot</h2>
      <p>{prefs.trusted_contact ? 'Share with ' + prefs.trusted_contact + ' using your device’s share sheet.' : 'Choose a recipient in your device’s share sheet or paste the summary into a message.'}</p>
      {current && <label className="check-row"><input type="checkbox" checked={includeLocation} onChange={e => setIncludeLocation(e.target.checked)}/> Include my precise current location</label>}
      <pre>{summary}</pre><button type="button" className="button primary full" onClick={() =>
        shareText('SafeStride route snapshot',summary).then(message => {if(message){notify(message);setShare(null);}}).catch(err => notify(err.message,true))}
        ><Share2 size={17}/> Share summary</button>
    </dialog>}
  </main>;
}

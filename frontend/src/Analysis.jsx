import {lazy, Suspense, useState} from 'react';
import {Activity, CircleHelp, CloudSun, Footprints, Lightbulb, MapPin, Route, ShieldCheck, ShieldPlus, Store, Users} from 'lucide-react';
import {Disclaimer} from './App';
import {date, km, mins, percent} from './services';
import {shopStatusLabel} from './shopHours';

const Comparison = lazy(() => import('./Comparison'));
const icons = {lighting:Lightbulb, incidents:Activity, infrastructure:Footprints, facilities:ShieldPlus, activity:Users, weather:CloudSun};
const sampleIndicators = {
  lighting: {name:'Street lighting', value:'5 illustrated poles', detail:'Example pole count from a fictional route.'},
  incidents: {name:'Historical incidents', value:'1 fictional incident', detail:'Example report of a blocked footpath in a fictional district.'},
  activity: {name:'Crowd activity', value:'72 pedestrians / 15 min', detail:'Simulated count at an example pedestrian checkpoint.'},
};
const verdictLabels = {
  'High indicator score': 'Favourable safety indicators',
  'Moderate indicator score': 'Mixed safety indicators',
  'Low indicator score': 'Caution advised',
  'Insufficient data': 'Safety unclear · insufficient evidence',
};
export const scoreLabel = value => value == null ? '—' : Math.round(value);

export function ScoreRing({score}) {
  return <div className="score-ring" role="img" aria-label={score == null ? 'Indicator score unavailable' : 'Observed indicator score ' + Math.round(score) + ' out of 100'}
    style={{'--ring':(score ?? 0) + '%'}}><div><strong>{scoreLabel(score)}</strong><small>{score == null ? 'No score' : '/ 100'}</small></div></div>;
}

function Factor({item, sample}) {
  const Icon = icons[item.key];
  const weather = item.values;
  return <details className="factor">
    <summary><span className="factor-icon"><Icon size={16}/></span><span>{item.name}<small>{sample ? <>
      <span className="sample-indicator-label">Sample</span> {sample.value}
    </> : item.score == null ? 'Data unavailable' : item.status.replace(/^./, char => char.toUpperCase()) + ' · ' + percent(item.coverage) + ' coverage'}</small></span>
      <strong aria-label={sample ? 'No verified score' : undefined}>{item.score == null ? '—' : Math.round(item.score)}</strong></summary>
    <div className="factor-body"><p>{item.explanation}</p>
      {sample && <p><strong>Sample display</strong> · {sample.detail}</p>}
      {item.key === 'lighting' && item.unknown_m !== undefined && <p>{item.lit_m ?? 0} m mapped lit · {item.unlit_m ?? 0} m mapped unlit · {item.unknown_m} m unknown
        {item.lamp_count !== undefined && <><br/>{item.lamp_count} mapped street lamps nearby</>}</p>}
      {item.crossing_count !== undefined && <p>{item.crossing_count} mapped crossings · {item.steps_m} m mapped steps</p>}
      {weather && <p>{weather.temperature_2m} °C · {weather.precipitation} mm precipitation · {weather.wind_speed_10m} km/h wind
        {weather.visibility != null ? ' · ' + Math.round(weather.visibility) + ' m visibility' : ''}</p>}
      <dl><div><dt>Weight</dt><dd>{percent(item.weight)}</dd></div><div><dt>Effective weight</dt><dd>{percent(item.effective_weight)}</dd></div>
      {item.source && <div><dt>Source</dt><dd>{item.source}</dd></div>}
      {item.observed_at && <div><dt>Observation</dt><dd>{date(item.observed_at)}</dd></div>}
      {item.retrieved_at && <div><dt>Retrieved</dt><dd>{date(item.retrieved_at)}</dd></div>}</dl>
    </div>
  </details>;
}

function SampleControls({visible, onChange}) {
  return <div className="sample-controls">
    <label className="check-row"><input type="checkbox" checked={visible} onChange={event => onChange(event.target.checked)}/> Show sample data</label>
    {visible && <p>Sample figures illustrate the display. They have no effect on route scores or coverage.</p>}
  </div>;
}

function PublishedData({context}) {
  const {osm, footfall, incident_reports:incidents} = context;
  const cached = data => data.stale ? ' · older snapshot' : '';
  return <details className="explain" open>
    <summary><Activity size={17}/> Published data and sources</summary>
    <p><strong>Residential buildings</strong><br/>{osm?.residential_buildings == null ? 'Data unavailable for this route.' :
      osm.residential_buildings + ' mapped within ' + osm.radius_m + ' m of the route. Occupancy is unverified.'}</p>
    {osm?.residential_snapshot && <p>Residential records retrieved {date(osm.residential_snapshot.retrieved_at)}
      {cached(osm.residential_snapshot)}.</p>}
    {osm && <>
      <p><a className="inline-link" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a><br/>
        {osm.observed_at ? 'Map snapshot ' + date(osm.observed_at) + ' · ' : ''}Retrieved {date(osm.retrieved_at)}{cached(osm)}.</p></>}
    <p><strong>Measured pedestrian counts</strong><br/>{footfall ? 'City of Melbourne' + cached(footfall) + '.' : 'No measured counts from a supported source for this route.'}
    {footfall && <>
      {' '}{footfall.interval === 'minute' ? 'Recent minute readings' : 'Published historical hourly totals'} at nearby sensors.
    </>}</p>
    {footfall && <ul>{footfall.sensors.map((sensor,i) => <li key={i}>{sensor.count} crossings · {sensor.distance_m} m from route
      {' · '}{sensor.observed_at ? 'minute starting ' + date(sensor.observed_at) : 'hour starting ' + sensor.local_hour + ' Melbourne time'}</li>)}</ul>}
    <p><strong>Published incident reports</strong><br/>{incidents ?
      <>{incidents.approximate_reports} Police UK reports with approximate locations within {incidents.radius_m} m
      {' '}({incidents.periods.join(', ')}{cached(incidents)}). Reporting and location coverage vary.</> : 'No route-level incident data from a supported source.'}</p>
    <p>These counts are contextual and have no weight in the safety score.</p>
  </details>;
}

function ShopsAlongRoute({osm, shops}) {
  const [openOnly, setOpenOnly] = useState(false);
  const ordered = [...shops].sort((a,b) => (a.status !== 'open') - (b.status !== 'open') || a.distance_m - b.distance_m);
  const openCount = shops.filter(shop => shop.status === 'open').length;
  const visible = openOnly ? ordered.filter(shop => shop.status === 'open') : ordered;
  return <details className="explain route-shops" open>
    <summary><Store size={17}/> Shops along the route</summary>
    {osm ? <>
      <p><strong>{osm.shops} mapped shops</strong> within {osm.radius_m} m. {osm.shops_with_hours} have published hours.</p>
      {osm.downloaded && <p>From the downloaded OpenStreetMap CSV. Coverage is limited to the mapped areas in the extract.</p>}
      {osm.sampled && <p>Counts cover selected sections of this long route.</p>}
      {shops.length < osm.shops && <p>Showing {shops.length} shops, prioritising published hours and proximity.</p>}
      {ordered.length > 0 && <label className="check-row shop-filter"><input type="checkbox" checked={openOnly}
        onChange={event => setOpenOnly(event.target.checked)}/> Open by published hours ({openCount})</label>}
      {visible.length > 0 && <ul className="shop-list" tabIndex={0} aria-label="Listed shops">{visible.map(shop => <li key={shop.id}>
        <div><strong>{shop.name}</strong><small>{shop.distance_m} m from route</small></div>
        <span className={'shop-status ' + shop.status}>{shopStatusLabel(shop.status)}</span>
        {shop.hours && <small className="shop-hours">Published hours · {shop.hours}</small>}
      </li>)}</ul>}
      {openOnly && !visible.length && <p>No listed shops are marked open by published hours.</p>}
      {ordered.length === 0 && <p>No shops were mapped in the checked area.</p>}
      <p>Statuses use the shop’s local time and published hours. Actual opening can change.</p>
    </> : <p>No OpenStreetMap shop data was returned for this route. Shop coverage could not be checked.</p>}
  </details>;
}

export function RouteDetails({route, result, shops}) {
  if (!route) return null;
  const walking = result.strategy !== 'road_routing';
  const lighting = route.indicators?.find(item => item.key === 'lighting');
  const context = route.route_context || {};
  const inventory = context.lamp_inventory;
  const sample = result.mode === 'demo' ? context.demonstration : null;
  return <section className="analysis-panel route-details" aria-labelledby="route-details-heading">
    <div className="panel-title"><div className="panel-icon"><MapPin size={20}/></div><div>
      <h2 id="route-details-heading">Along this route</h2>
      <p>{result.mode === 'demo' ? 'Illustrative route details' : 'What’s mapped near the selected route'}</p>
    </div></div>
    {(walking || inventory) && <div className="lighting-details">
      <h3><Lightbulb size={17}/> Streetlights</h3>
      <p>{sample ? <><strong>{route.lamps.length}</strong> illustrative streetlight pins on this route.</> :
        inventory ? <><strong>{inventory.count}</strong> streetlights within {inventory.radius_m} m from the downloaded OpenStreetMap CSV.
        {' '}Snapshot {date(inventory.observed_at)}. Operation is unverified.</> :
        !lighting?.lamp_count ? 'The route sources provide no pole locations within 20 m. Lighting coverage depends on the road data below.' :
        <><strong>{lighting.lamp_count}</strong> streetlights mapped within 20 m. Operation is unverified.</>}</p>
      {lighting?.unknown_m != null && <dl>
        <div><dt>{sample ? 'Simulated lit' : 'Mapped lit'}</dt><dd>{lighting.lit_m ?? 0} m</dd></div>
        <div><dt>{sample ? 'Simulated unlit' : 'Mapped unlit'}</dt><dd>{lighting.unlit_m ?? 0} m</dd></div>
        <div><dt>Lighting unknown</dt><dd>{lighting.unknown_m} m</dd></div>
      </dl>}
    </div>}
    {sample && <>
      <details className="explain" open>
        <summary><Users size={17}/> Simulated crowd activity</summary>
        <p><strong>{sample.crowd.pedestrians} pedestrians per {sample.crowd.minutes} minutes</strong> · {sample.crowd.level}</p>
        <p>Illustrative count at the route’s sample checkpoint.</p>
      </details>
      <details className="explain" open>
        <summary><Activity size={17}/> Fictional incidents ({sample.incidents.length})</summary>
        <ul>{sample.incidents.map(incident => <li key={incident.id}>
          {incident.category} · {incident.age_days} days ago in the scenario
        </li>)}</ul>
        <p>Source · {sample.source}</p>
      </details>
    </>}
    {!walking && !inventory && <p className="planner-help">No downloaded streetlight records were found along this route.</p>}
    <ShopsAlongRoute key={route.id} osm={context.osm} shops={shops}/>
    {context.directory_shops?.length > 0 && <details className="explain" open>
      <summary><Store size={17}/> Davanagere directory shops nearby</summary>
      <ul>{context.directory_shops.map(shop => <li key={shop.id}>
        <strong>{shop.name}</strong> · {shop.distance_m} m from route<br/>
        {shop.opening_hours && <>Directory hours · {shop.opening_hours}<br/></>}
        <a className="inline-link" href={shop.location_url}>Check the store listing</a>
      </li>)}</ul>
    </details>}
    {result.mode === 'real' && <PublishedData context={context}/>}
    {walking && route.facilities?.length > 0 && <details className="explain"><summary><ShieldPlus size={17}/> Nearby facilities</summary>
      <ul>{route.facilities.map((facility,i) => <li key={i}>{facility.name} · {facility.proximity_m} m proximity</li>)}</ul>
      <p>Straight-line proximity. Operating status is unverified.</p></details>}
  </section>;
}

export default function Analysis({route, result, compare, setCompare, modeLabel}) {
  const [showSamples, setShowSamples] = useState(true);
  const context = route?.route_context;
  const hasPublishedEvidence = {
    lighting: context?.lamp_inventory?.count || route?.lamps?.length,
    incidents: context?.incident_reports,
    activity: context?.footfall,
  };
  const road = result?.strategy === 'road_routing';
  const missingSamples = result?.mode === 'real' && route ? Object.keys(sampleIndicators).filter(key =>
    !hasPublishedEvidence[key] && (road || route.indicators.some(item => item.key === key && item.score == null))) : [];
  const sampleControls = missingSamples.length > 0 && <SampleControls visible={showSamples} onChange={setShowSamples}/>;
  if (road) return <section className="analysis-panel" aria-labelledby="analysis-heading">
    <div className="panel-title"><div className="panel-icon"><Route size={20}/></div><div><h2 id="analysis-heading">{modeLabel} route</h2>
      <p>{route ? km(route.distance_m) + ' · ' + mins(route.duration_s) + ' estimated' : 'Select a route'}</p></div></div>
    {modeLabel === 'Cab' && <p className="planner-help">Driving estimate. Pickup time and fares vary.</p>}
    {route && <p className="planner-help"><strong>Safety assessment unavailable for this travel mode.</strong></p>}
    {sampleControls}
    {showSamples && missingSamples.length > 0 && <dl className="sample-summary">
      {missingSamples.map(key => <div key={key}><dt>{sampleIndicators[key].name}</dt>
        <dd><span className="sample-indicator-label">Sample</span> {sampleIndicators[key].value}</dd></div>)}
    </dl>}
    {route && <p className="analysis-time">Updated {date(route.analysis_timestamp)} · {route.routing_source}</p>}
    <Disclaimer/>
  </section>;
  return <section className="analysis-panel" aria-labelledby="analysis-heading">
    <div className="panel-title"><div className="panel-icon"><ShieldCheck size={20}/></div><div><h2 id="analysis-heading">Route analysis</h2><p>Evidence for the selected walk</p></div></div>
    {route ? <>
      <div className="analysis-score"><ScoreRing score={route.observed_score}/><div><span className="caption">{result.mode === 'demo' ? 'SAMPLE ROUTE VERDICT' : 'ROUTE VERDICT'}</span>
        <strong>{verdictLabels[route.classification] || route.classification}</strong>
        <small>Evidence-adjusted ranking {route.ranking_score == null ? 'unavailable' : scoreLabel(route.ranking_score) + '/100'}</small></div></div>
      <div className="evidence-grid"><div><small>Evidence confidence</small><strong>{percent(route.confidence)}</strong><progress value={route.confidence} max={1}/></div>
        <div><small>Data coverage</small><strong>{percent(route.data_coverage)}</strong><progress value={route.data_coverage} max={1}/></div></div>
      <h3 className="analysis-subhead">Indicator breakdown</h3>
      {sampleControls}
      <div className="factors">{route.indicators.map(item => <Factor item={item} key={item.key}
        sample={showSamples && missingSamples.includes(item.key) ? sampleIndicators[item.key] : null}/>)}</div>
      <details className="explain"><summary><CircleHelp size={17}/> How is this calculated?</summary>
        <p>Multiply each weight by its coverage and reliability. Divide the total weighted score by the sum of those effective weights. Confidence is that sum, and ranking multiplies the score by confidence by default.</p>
        <p>Coverage tracks the weighted share with data. Confidence describes evidence quality and coverage. Both are independent of the chance of personal harm.</p>
        <ul>{route.indicators.map(item => <li key={item.key}>{item.name} · {percent(item.weight)}</li>)}</ul></details>
      <button type="button" className="button outline full" onClick={() => setCompare(!compare)} aria-expanded={compare}>{compare ? 'Hide comparison' : 'Compare routes'}</button>
      {compare && <Suspense fallback={<div className="skeleton"/>}><Comparison result={result}/></Suspense>}
      <p className="analysis-time">Updated {date(route.analysis_timestamp)} · {route.routing_source || (result.strategy === 'graph_weighted' ? 'NetworkX graph optimisation' : 'Provider candidate ranking')}</p>
      <Disclaimer/>
    </> : <div className="empty-state"><Activity size={26}/><p>Find a walking route to see its lighting, infrastructure, nearby facilities and other available evidence.</p><Disclaimer/></div>}
  </section>;
}

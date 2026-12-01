import {lazy, Suspense} from 'react';
import {Activity, CircleHelp, CloudSun, Footprints, Lightbulb, MapPin, Route, ShieldCheck, ShieldPlus, Store, Users} from 'lucide-react';
import {Disclaimer} from './App';
import {date, km, mins, percent} from './services';
import {shopStatusLabel} from './shopHours';

const Comparison = lazy(() => import('./Comparison'));
const icons = {lighting:Lightbulb, incidents:Activity, infrastructure:Footprints, facilities:ShieldPlus, activity:Users, weather:CloudSun};
export const scoreLabel = value => value == null ? '—' : Math.round(value);

export function ScoreRing({score}) {
  return <div className="score-ring" role="img" aria-label={score == null ? 'Indicator score unavailable' : 'Observed indicator score ' + Math.round(score) + ' out of 100'}
    style={{'--ring':(score ?? 0) + '%'}}><div><strong>{scoreLabel(score)}</strong><small>{score == null ? 'No score' : '/ 100'}</small></div></div>;
}

function Factor({item}) {
  const Icon = icons[item.key];
  const weather = item.values;
  return <details className="factor">
    <summary><span className="factor-icon"><Icon size={16}/></span><span>{item.name}<small>{item.score == null ? 'Data unavailable' : item.status.replace(/^./, char => char.toUpperCase()) + ' · ' + percent(item.coverage) + ' coverage'}</small></span>
      <strong>{item.score == null ? '—' : Math.round(item.score)}</strong></summary>
    <div className="factor-body"><p>{item.explanation}</p>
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

function PublishedData({context}) {
  const {osm, footfall, incident_reports:incidents} = context;
  const cached = data => data.stale ? ' · older snapshot' : '';
  return <details className="explain" open>
    <summary><Activity size={17}/> Published route data</summary>
    {osm ? <><p><strong>{osm.shops}</strong> mapped shops{osm.residential_buildings != null && <> · <strong>{osm.residential_buildings}</strong> mapped residential buildings</>} within {osm.radius_m} m.
      {' '}{osm.shops_with_hours} shops have published hours. Hours, occupancy and lighting operation are unverified.</p>
      <p><a className="inline-link" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a><br/>
        {osm.observed_at ? 'Map snapshot ' + date(osm.observed_at) + ' · ' : ''}Retrieved {date(osm.retrieved_at)}{cached(osm)}.</p></> :
      <p>Mapped shops and residential buildings are unavailable for this search.</p>}
    {footfall ? <><p><strong>Measured pedestrian counts</strong> · City of Melbourne{cached(footfall)}.
      {' '}{footfall.interval === 'minute' ? 'Recent minute readings' : 'Published historical hourly totals'} at nearby sensors.</p>
      <ul>{footfall.sensors.map((sensor,i) => <li key={i}>{sensor.count} crossings · {sensor.distance_m} m from route
        {' · '}{sensor.observed_at ? 'minute starting ' + date(sensor.observed_at) : 'hour starting ' + sensor.local_hour + ' Melbourne time'}</li>)}</ul></> :
      <p>Measured pedestrian counts are unavailable along this route.</p>}
    {incidents ? <p><strong>{incidents.approximate_reports}</strong> published Police UK reports with approximate locations within {incidents.radius_m} m
      {' '}({incidents.periods.join(', ')}{cached(incidents)}). Reporting and location coverage vary.</p> :
      <p>Published area-level incident reports are unavailable along this route.</p>}
    <p>These counts are contextual and have no weight in the safety score.</p>
  </details>;
}

function ShopsAlongRoute({osm, shops, locateShop}) {
  const ordered = [...shops].sort((a,b) => (a.status !== 'open') - (b.status !== 'open') || a.distance_m - b.distance_m);
  const openCount = shops.filter(shop => shop.status === 'open').length;
  return <details className="explain route-shops" open>
    <summary><Store size={17}/> Shops along the route</summary>
    {osm ? <>
      <p><strong>{openCount} open by published hours</strong> · {shops.length} mapped shops.</p>
      {osm.sampled && <p>Long trip. Shops are mapped near selected sections of the route.</p>}
      {shops.length < osm.shops && <p>The closest mapped shops with published hours are prioritised on the map.</p>}
      {ordered.length > 0 && <div className="shop-list">{ordered.map(shop => <button type="button" key={shop.id} onClick={() => locateShop(shop)}>
        <span className={'shop-status ' + shop.status}><MapPin size={16}/></span><span><strong>{shop.name}</strong>
          <small>{shopStatusLabel(shop.status)} · {shop.distance_m} m from route</small></span></button>)}</div>}
      {ordered.length === 0 && <p>No shops were mapped in the checked area.</p>}
      <p>Statuses use the shop’s local time and published hours. Actual opening can change.</p>
    </> : <p>Mapped shops are unavailable for this search.</p>}
  </details>;
}

export default function Analysis({route, result, compare, setCompare, shops = [], locateShop, modeLabel}) {
  if (result?.strategy === 'road_routing') return <section className="analysis-panel" aria-labelledby="analysis-heading">
    <div className="panel-title"><div className="panel-icon"><Route size={20}/></div><div><h2 id="analysis-heading">{modeLabel} route</h2>
      <p>{route ? km(route.distance_m) + ' · ' + mins(route.duration_s) + ' estimated' : 'Select a route'}</p></div></div>
    {modeLabel === 'Cab' && <p className="planner-help">Driving estimate. Pickup time and fares vary.</p>}
    <ShopsAlongRoute osm={route?.route_context?.osm} {...{shops,locateShop}}/>
    {route && <p className="analysis-time">Updated {date(route.analysis_timestamp)} · {route.routing_source}</p>}
    <Disclaimer/>
  </section>;
  return <section className="analysis-panel" aria-labelledby="analysis-heading">
    <div className="panel-title"><div className="panel-icon"><ShieldCheck size={20}/></div><div><h2 id="analysis-heading">Route analysis</h2><p>Evidence for the selected walk</p></div></div>
    {route ? <>
      <div className="analysis-score"><ScoreRing score={route.observed_score}/><div><span className="caption">OBSERVED SCORE</span><strong>{route.classification}</strong>
        <small>Evidence-adjusted ranking {route.ranking_score == null ? 'unavailable' : scoreLabel(route.ranking_score) + '/100'}</small></div></div>
      <div className="evidence-grid"><div><small>Evidence confidence</small><strong>{percent(route.confidence)}</strong><progress value={route.confidence} max={1}/></div>
        <div><small>Data coverage</small><strong>{percent(route.data_coverage)}</strong><progress value={route.data_coverage} max={1}/></div></div>
      <h3 className="analysis-subhead">Indicator breakdown</h3>
      <div className="factors">{route.indicators.map(item => <Factor item={item} key={item.key}/>)}</div>
      {route.route_context && <ShopsAlongRoute osm={route.route_context.osm} {...{shops,locateShop}}/>}
      {route.route_context && result.mode === 'real' && <PublishedData context={route.route_context}/>}
      <details className="explain"><summary><CircleHelp size={17}/> How is this calculated?</summary>
        <p>Multiply each weight by its coverage and reliability. Divide the total weighted score by the sum of those effective weights. Confidence is that sum, and ranking multiplies the score by confidence by default.</p>
        <p>Coverage tracks the weighted share with data. Confidence describes evidence quality and coverage. Both are independent of the chance of personal harm.</p>
        <ul>{route.indicators.map(item => <li key={item.key}>{item.name} · {percent(item.weight)}</li>)}</ul></details>
      {route.facilities.length > 0 && <details className="explain"><summary><ShieldPlus size={17}/> Nearby facilities</summary>
        <ul>{route.facilities.map((facility,i) => <li key={i}>{facility.name} · {facility.proximity_m} m proximity</li>)}</ul>
        <p>Straight-line proximity. Operating status is unverified.</p></details>}
      <button type="button" className="button outline full" onClick={() => setCompare(!compare)} aria-expanded={compare}>{compare ? 'Hide comparison' : 'Compare routes'}</button>
      {compare && <Suspense fallback={<div className="skeleton"/>}><Comparison result={result}/></Suspense>}
      <p className="analysis-time">Updated {date(route.analysis_timestamp)} · {route.routing_source || (result.strategy === 'graph_weighted' ? 'NetworkX graph optimisation' : 'Provider candidate ranking')}</p>
      <Disclaimer/>
    </> : <div className="empty-state"><Activity size={26}/><p>Find a walking route to see its lighting, infrastructure, nearby facilities and other available evidence.</p><Disclaimer/></div>}
  </section>;
}

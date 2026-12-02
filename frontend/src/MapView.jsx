import {Fragment, useEffect, useRef, useState} from 'react';
import {CircleMarker, MapContainer, Marker, Polygon, Polyline, Popup, TileLayer, Tooltip, useMapEvents, ZoomControl} from 'react-leaflet';
import {divIcon} from 'leaflet';
import {Crosshair, Layers3, Lightbulb, Maximize, Minimize, LocateFixed, MapPin, Satellite, Store} from 'lucide-react';
import 'leaflet/dist/leaflet.css';
import {useGoogleBasemap} from './googleMaps';
import {shopStatusLabel} from './shopHours';
import googleMapsLogo from './google-maps-attribution.png';

const demoCenter = [12.9778, 77.5981];
const liveCenter = [20.59, 78.96];
const ll = ([x,y]) => [y,x];
const tileUrl = import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const tileAttribution = import.meta.env.VITE_TILE_ATTRIBUTION || '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>';
const satelliteTiles = 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg';
const satelliteAttribution = '<a href="https://maps.eox.at/">EOX Maps</a> · <a href="https://cloudless.eox.at/">EOxCloudless</a> by EOX IT Services GmbH (modified Copernicus Sentinel data 2016)';
const shopIcon = divIcon({className:'route-shop-pin', html:'<span aria-hidden="true"></span>', iconSize:[22,22], iconAnchor:[11,11], popupAnchor:[0,-11]});
const greens = [
  [[12.9804,77.5933],[12.9816,77.5936],[12.9816,77.5974],[12.9805,77.5978]],
  [[12.9742,77.5969],[12.9743,77.6009],[12.9726,77.6009],[12.9727,77.5971]],
  [[12.9804,77.6016],[12.9816,77.6017],[12.98165,77.6046],[12.9805,77.6048]],
  [[12.976,77.5887],[12.9767,77.5889],[12.97675,77.5911],[12.9756,77.5909]],
];
const roads = [
  ...Array.from({length:12}, (_,i) => {
    const x = 77.586 + i * .0021;
    return [[12.968,x],[12.975,x-.0003],[12.979,x+.0004],[12.983,x+.0003],[12.99,x-.0002]];
  }),
  ...Array.from({length:10}, (_,i) => {
    const y = 12.969 + i * .002;
    return [[y,77.579],[y+.0002,77.588],[y-.00025,77.596],[y+.0001,77.604],[y-.00013,77.615]];
  }),
];
const creek = [[12.970,77.580],[12.9747,77.589],[12.9731,77.594],[12.9734,77.599],[12.9723,77.603],[12.9733,77.613]];
const alternatives = ['var(--map-alternate)','var(--map-alternate-second)'];
function MapState({points, picking, onPick, onMap, current, demo, reportMode}) {
  const map = useMapEvents({click: ({latlng}) => {
    if (picking && onPick) onPick([latlng.lng, latlng.lat]);
  }});
  const hasFit = useRef(false);
  useEffect(() => { onMap(map); }, [map, onMap]);
  useEffect(() => {
    if (points.length >= 2) map.fitBounds(points.map(ll), {padding:[44,54], maxZoom:16, animate:false});
    else if (points.length === 1) map.setView(ll(points[0]), Math.max(map.getZoom(), 15), {animate:false});
    else if (!hasFit.current) map.setView(demo ? demoCenter : liveCenter, demo ? 15 : 5, {animate:false});
    hasFit.current = points.length > 0;
  }, [map, points, demo]);
  useEffect(() => {
    if (current && !points.length && !reportMode && !demo) map.setView(ll(current), 15);
  }, [map, current, points, reportMode, demo]);
  useEffect(() => {
    if (!window.ResizeObserver) return;
    const observer = new ResizeObserver(() => map.invalidateSize({pan:false}));
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  return null;
}

export default function MapView({demo = false, muted = false, routes = [], selected, onSelect, origin, destination, current,
  picking, onPick, reports = [], points = [], reportMode = false, shops = []}) {
  const [map, setMap] = useState(null);
  const [satellite, setSatellite] = useState(false);
  const useSatellite = satellite && !demo && !reportMode;
  const google = useGoogleBasemap(map, !demo && !useSatellite);
  const [expanded, setExpanded] = useState(false);
  const [layersOpen, setLayersOpen] = useState(false);
  const [tileError, setTileError] = useState(false);
  const [satelliteError, setSatelliteError] = useState(false);
  const [showReports, setShowReports] = useState(true);
  const wrap = useRef(null);
  useEffect(() => {
    const sync = () => setExpanded(document.fullscreenElement === wrap.current);
    document.addEventListener('fullscreenchange', sync);
    return () => document.removeEventListener('fullscreenchange', sync);
  }, []);
  const recenter = () => {
    if (!map) return;
    if (points.length > 1) map.fitBounds(points.map(ll), {padding:[44,54], maxZoom:16});
    else if (points.length === 1) map.setView(ll(points[0]), Math.max(map.getZoom(), 15));
    else if (current && !demo) map.setView(ll(current), 16);
    else map.setView(demo ? demoCenter : liveCenter, demo ? 15 : 5);
  };
  const fullscreen = () => {
    if (document.fullscreenElement) document.exitFullscreen?.().catch(() => setExpanded(false));
    else if (wrap.current?.requestFullscreen && document.fullscreenEnabled) wrap.current.requestFullscreen().catch(() => setExpanded(true));
    else setExpanded(!expanded);
  };
  useEffect(() => {
    if (!expanded) return;
    const escape = event => { if (event.key === 'Escape') setExpanded(false); };
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, [expanded]);
  const sorted = [...routes.filter(r => r.id !== selected?.id), ...routes.filter(r => r.id === selected?.id)];
  const shopCount = selected?.route_context?.osm?.shops;
  const lampInventory = selected?.route_context?.lamp_inventory;
  const lamps = lampInventory?.markers || selected?.lamps || [];
  const sample = demo ? selected?.route_context?.demonstration : null;
  const directoryShops = selected?.route_context?.directory_shops || [];
  const pins = [...shops.filter(shop => !directoryShops.some(listing => listing.osm_marker_id === shop.id)), ...directoryShops];
  return <div className={'map-frame' + (expanded ? ' expanded' : '') + (muted && !google.tiles && !useSatellite ? ' map-muted' : '') +
    (picking ? ' picking' : '') + (google.tiles ? ' google-basemap' : '') + (useSatellite ? ' satellite-basemap' : '')} ref={wrap}>
    <MapContainer center={demo ? demoCenter : liveCenter} zoom={demo ? 15 : 5} zoomControl={false} scrollWheelZoom={false}
      preferCanvas={false} className={'leaflet-shell' + (demo ? ' demo-map' : '')}>
      {demo ? <>
        {greens.map((positions,i) => <Polygon key={i} positions={positions} pathOptions={{stroke:false,fillColor:'var(--map-parks)',fillOpacity:.95,interactive:false}}/>)}
        <Polyline positions={creek} pathOptions={{color:'var(--map-water)',weight:14,opacity:1,interactive:false}}/>
        {roads.map((positions,i) => <Polyline key={'base' + i} positions={positions} pathOptions={{color:'var(--map-road-edge)',weight:11,opacity:1,interactive:false}}/>)}
        {roads.map((positions,i) => <Polyline key={i} positions={positions} pathOptions={{color:'var(--map-road)',weight:7,opacity:1,interactive:false}}/>)}
      </> : useSatellite ? <TileLayer key="satellite" url={satelliteTiles} maxNativeZoom={14}
        attribution={satelliteAttribution + ' · ' + tileAttribution}
        eventHandlers={{tileerror:() => setSatelliteError(true), tileload:() => setSatelliteError(false)}}/> :
        google.tiles ? <TileLayer key="google" url={google.tiles.url} keepBuffer={0} updateWhenIdle
        eventHandlers={{tileerror:google.fallBack}}/> :
        <TileLayer key="osm" url={tileUrl} attribution={tileAttribution} eventHandlers={{tileerror:() => setTileError(true), tileload:() => setTileError(false)}} />}
      <MapState {...{points, picking, onPick, current, demo, reportMode}} onMap={setMap} />
      <ZoomControl position="bottomright" />
      {sorted.map(route => {
        const active = route.id === selected?.id;
        const positions = route.geometry.coordinates.map(ll);
        const handlers = {click: () => !picking && onSelect?.(route.id)};
        return <Fragment key={route.id}>
          {active && <Polyline positions={positions} pathOptions={{color:'var(--map-route-halo)',weight:12,opacity:.95,interactive:false}}/>}
          <Polyline positions={positions} pathOptions={{color:active ? 'var(--map-route)' : alternatives[routes.indexOf(route) % 2],
            weight:active ? 8 : 6, opacity:active ? 1 : .85, lineCap:'round', dashArray:active ? null : '9 7'}}
            eventHandlers={handlers} />
          {active && !picking && <Polyline positions={positions} className="route-flow" interactive={false}
            pathOptions={{color:'var(--map-route-halo)',weight:2.5,lineCap:'round'}} />}
        </Fragment>;
      })}
      {[[origin,'Starting point','var(--map-route)'],[destination,'Destination','var(--map-alternate)'],[current,'Current location','#4361d2']].map(([point,label,colour]) => point &&
        <CircleMarker key={label} center={ll(point.coordinates || point)} radius={8} pathOptions={{fillColor:colour,fillOpacity:1,color:'#fff',weight:3}}>
          <Popup><strong>{point.name || label}</strong><br/>{label}</Popup></CircleMarker>)}
      {!picking && pins.map(shop => <Marker key={selected.id + ':' + shop.id} position={ll(shop.coordinates)} icon={shopIcon} alt={shop.name} title={shop.name} riseOnHover>
        <Tooltip direction="top" offset={[0,-11]} permanent={pins.length <= 5}>{shop.name}</Tooltip>
        <Popup><strong>{shop.name}</strong><br/>{shop.distance_m} m from route<br/>{shop.location_url ? <>
          {shop.opening_hours && <>Directory hours · {shop.opening_hours}<br/></>}
          <a href={shop.location_url}>{shop.location_source}</a>
        </> : <>{shopStatusLabel(shop.status)}{shop.hours && <><br/>Published hours: {shop.hours}</>}</>}</Popup>
      </Marker>)}
      {!picking && lamps.map(([lon,lat], index) => <CircleMarker key={`${lon}:${lat}:${index}`} center={ll([lon,lat])}
        radius={4} pathOptions={{color:'#754400',weight:1.5,fillColor:'#ffd262',fillOpacity:1}}>
        <Tooltip>{demo ? 'Illustrative streetlight' : 'Mapped streetlight'}</Tooltip>
        <Popup><strong>{demo ? 'Illustrative streetlight' : 'Mapped streetlight'}</strong>
          {!demo && <><br/>Operating status unverified<br/>
            <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></>}
        </Popup>
      </CircleMarker>)}
      {!picking && sample && <>
        <CircleMarker center={ll(sample.crowd.coordinates)} radius={8} className="demo-crowd-marker"
          pathOptions={{color:'#17458a',weight:2,fillColor:'#82adff',fillOpacity:1}}>
          <Tooltip>Simulated crowd checkpoint</Tooltip>
          <Popup><strong>Simulated crowd activity</strong><br/>{sample.crowd.pedestrians} pedestrians per {sample.crowd.minutes} minutes</Popup>
        </CircleMarker>
        {sample.incidents.map(incident => <CircleMarker key={incident.id} center={ll(incident.coordinates)} radius={7} className="demo-incident-marker"
          pathOptions={{color:'#72294e',weight:2,fillColor:'#ee8dbc',fillOpacity:1}}>
          <Tooltip>Fictional incident · {incident.category}</Tooltip>
          <Popup><strong>Fictional incident</strong><br/>{incident.category}<br/>{incident.age_days} days ago in the scenario</Popup>
        </CircleMarker>)}
      </>}
      {reportMode && points.map((point,i) => <CircleMarker key={i} center={ll(point)} radius={9} pathOptions={{fillColor:'var(--map-route)',fillOpacity:1,color:'#fff',weight:3}} />)}
      {reportMode && showReports && reports.filter(report => !['expired','rejected'].includes(report.status)).map(report =>
        <CircleMarker key={report.id} center={ll(report.coordinates)} radius={6} pathOptions={{fillColor:'#be741c',fillOpacity:1,color:'#fff',weight:2}}>
          <Popup><strong>{report.category}</strong><br/>{report.status === 'verified' ? 'Verified community report' : 'Unverified community report'}</Popup>
        </CircleMarker>)}
    </MapContainer>
    <div className="map-info">
      <div className="map-label"><MapPin size={16}/>{picking ? 'Click the map to place a point' : demo ? 'Illustrative district' :
        useSatellite ? 'Satellite · 2016 imagery' : google.tiles ? 'Google Maps' : 'Route map'}</div>
      {selected && !picking && <div className="map-label map-shop-count" aria-live="polite"><Store size={16}/>
        <span>{shopCount == null ? 'Mapped shop count unavailable' : shopCount + (shopCount === 1 ? ' mapped shop' : ' mapped shops')}
          {shopCount > shops.length && <small>{shops.length} mapped pins shown</small>}
          {directoryShops.length > 0 && <small>{directoryShops.length} directory {directoryShops.length === 1 ? 'shop' : 'shops'}</small>}</span>
      </div>}
      {!picking && lamps.length > 0 && <div className="map-label"><Lightbulb size={16}/>
        {lamps.length} {demo ? 'illustrative' : 'mapped'} streetlight {lamps.length === 1 ? 'pin' : 'pins'}</div>}
      {useSatellite && satelliteError && <div className="map-tile-error" role="status">Satellite imagery is temporarily unavailable.</div>}
      {!demo && !useSatellite && !google.tiles && (tileError || google.failed) && <div className="map-tile-error" role="status"><LocateFixed size={16}/>
        {tileError ? 'Base map tiles are temporarily unavailable.' : 'Google Maps unavailable. Showing OpenStreetMap.'}</div>}
    </div>
    <div className="map-tools">
      {!demo && !reportMode && <button type="button" className="map-button map-view-button" aria-pressed={useSatellite}
        onClick={() => {setSatellite(!satellite); setSatelliteError(false);}}><Satellite size={16}/> Satellite</button>}
      {reportMode && <button type="button" className="map-button" onClick={() => setLayersOpen(!layersOpen)} aria-label="Map layers" aria-expanded={layersOpen}><Layers3 size={19}/></button>}
      <button type="button" className="map-button" onClick={recenter} aria-label="Fit route bounds"><Crosshair size={19}/></button>
      <button type="button" className="map-button" onClick={fullscreen} aria-label={expanded ? 'Exit fullscreen' : 'Fullscreen map'}>{expanded ? <Minimize size={19}/> : <Maximize size={19}/>}</button>
      {reportMode && layersOpen && <div className="layer-menu"><label>
        <input type="checkbox" checked={showReports} onChange={event => setShowReports(event.target.checked)}/> Community reports
      </label></div>}
    </div>
    <div className="map-bottom">
    {routes.length > 0 && <div className="map-legend">
      <span><i className="legend-selected"></i>Selected</span><span><i className="legend-alternate"></i>Alternative</span>
      {sample && <>
        <span><i className="demo-lamp-dot"/>Streetlight</span>
        <span><i className="demo-crowd-dot"/>Simulated crowd</span>
        <span><i className="demo-incident-dot"/>Fictional incident</span>
      </>}
    </div>}
    {google.tiles && <div className="google-map-credits">
      <img src={googleMapsLogo} alt="Google Maps"/><span>{google.tiles.copyright}</span>
    </div>}
    </div>
  </div>;
}

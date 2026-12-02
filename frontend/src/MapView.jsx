import {Fragment, useEffect, useRef, useState} from 'react';
import {CircleMarker, MapContainer, Polygon, Polyline, Popup, TileLayer, useMapEvents, ZoomControl} from 'react-leaflet';
import {Crosshair, Layers3, Maximize, Minimize, LocateFixed, MapPin} from 'lucide-react';
import 'leaflet/dist/leaflet.css';
import {useGoogleBasemap} from './googleMaps';
import googleMapsLogo from './google-maps-attribution.png';

const demoCenter = [12.9778, 77.5981];
const liveCenter = [20.59, 78.96];
const ll = ([x,y]) => [y,x];
const tileUrl = import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const tileAttribution = import.meta.env.VITE_TILE_ATTRIBUTION || '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>';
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
  picking, onPick, reports = [], points = [], reportMode = false}) {
  const [map, setMap] = useState(null);
  const google = useGoogleBasemap(map, !demo);
  const [expanded, setExpanded] = useState(false);
  const [layersOpen, setLayersOpen] = useState(false);
  const [tileError, setTileError] = useState(false);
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
  return <div className={'map-frame' + (expanded ? ' expanded' : '') + (muted && !google.tiles ? ' map-muted' : '') + (picking ? ' picking' : '') +
    (google.tiles ? ' google-basemap' : '')} ref={wrap}>
    <MapContainer center={demo ? demoCenter : liveCenter} zoom={demo ? 15 : 5} zoomControl={false} scrollWheelZoom={false}
      preferCanvas={false} className={'leaflet-shell' + (demo ? ' demo-map' : '')}>
      {demo ? <>
        {greens.map((positions,i) => <Polygon key={i} positions={positions} pathOptions={{stroke:false,fillColor:'var(--map-parks)',fillOpacity:.95,interactive:false}}/>)}
        <Polyline positions={creek} pathOptions={{color:'var(--map-water)',weight:14,opacity:1,interactive:false}}/>
        {roads.map((positions,i) => <Polyline key={'base' + i} positions={positions} pathOptions={{color:'var(--map-road-edge)',weight:11,opacity:1,interactive:false}}/>)}
        {roads.map((positions,i) => <Polyline key={i} positions={positions} pathOptions={{color:'var(--map-road)',weight:7,opacity:1,interactive:false}}/>)}
      </> : google.tiles ? <TileLayer key="google" url={google.tiles.url} keepBuffer={0} updateWhenIdle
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
      {reportMode && points.map((point,i) => <CircleMarker key={i} center={ll(point)} radius={9} pathOptions={{fillColor:'var(--map-route)',fillOpacity:1,color:'#fff',weight:3}} />)}
      {reportMode && showReports && reports.filter(report => !['expired','rejected'].includes(report.status)).map(report =>
        <CircleMarker key={report.id} center={ll(report.coordinates)} radius={6} pathOptions={{fillColor:'#be741c',fillOpacity:1,color:'#fff',weight:2}}>
          <Popup><strong>{report.category}</strong><br/>{report.status === 'verified' ? 'Verified community report' : 'Unverified community report'}</Popup>
        </CircleMarker>)}
    </MapContainer>
    <div className="map-label"><MapPin size={16}/>{picking ? 'Click the map to place a point' : demo ? 'Illustrative district' : google.tiles ? 'Google Maps' : 'Route map'}</div>
    <div className="map-tools">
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
    </div>}
    {google.tiles && <div className="google-map-credits">
      <img src={googleMapsLogo} alt="Google Maps"/><span>{google.tiles.copyright}</span>
    </div>}
    </div>
    {!demo && !google.tiles && (tileError || google.failed) && <div className="map-tile-error" role="status"><LocateFixed size={16}/>
      {tileError ? 'Base map tiles are temporarily unavailable.' : 'Google Maps unavailable. Showing OpenStreetMap.'}</div>}
  </div>;
}

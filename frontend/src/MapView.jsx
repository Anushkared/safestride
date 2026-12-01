import {useEffect, useRef, useState} from 'react';
import {CircleMarker, MapContainer, Marker, Polygon, Polyline, Popup, TileLayer, Tooltip, useMap, useMapEvents, ZoomControl} from 'react-leaflet';
import {divIcon} from 'leaflet';
import {Crosshair, Layers3, Maximize, Minimize, LocateFixed, MapPin} from 'lucide-react';
import 'leaflet/dist/leaflet.css';
import {shopStatusLabel} from './shopHours';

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
const colours = ['#138974','#6e7ea0','#8594a7'];
const shopIcons = Object.fromEntries(['open','closed','unknown'].map(status => [status, divIcon({
  className:'shop-pin shop-' + status, iconSize:[26,26],iconAnchor:[13,13],popupAnchor:[0,-13],
  html:'<span aria-hidden="true"></span>',
})]));

function MapState({points, picking, onPick, onMap, current, demo, reportMode, focusedShop}) {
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
    if (focusedShop) map.setView(ll(focusedShop.coordinates), Math.max(map.getZoom(),16));
  }, [map,focusedShop]);
  useEffect(() => {
    if (!window.ResizeObserver) return;
    const observer = new ResizeObserver(() => map.invalidateSize({pan:false}));
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  return null;
}

export default function MapView({demo = false, muted = false, routes = [], selected, onSelect, origin, destination, current,
  picking, onPick, reports = [], points = [], night, reportMode = false, facilities = [], shops = [], focusedShop}) {
  const [map, setMap] = useState(null);
  const [expanded, setExpanded] = useState(false);
  const [layersOpen, setLayersOpen] = useState(false);
  const [tileError, setTileError] = useState(false);
  const [layers, setLayers] = useState({facilities:true, lamps:false, lighting:true, reports:true});
  const [shopFilter,setShopFilter] = useState('all');
  const wrap = useRef(null);
  useEffect(() => {
    if (focusedShop) setShopFilter(filter => filter === focusedShop.status ? filter : 'all');
  }, [focusedShop]);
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
  const plottedFacilities = selected?.facilities || facilities;
  const plottedShops = shops.filter(shop => shopFilter === 'all' || shopFilter === shop.status);
  return <div className={'map-frame' + (expanded ? ' expanded' : '') + (muted ? ' map-muted' : '') + (picking ? ' picking' : '')} ref={wrap}>
    <MapContainer center={demo ? demoCenter : liveCenter} zoom={demo ? 15 : 5} zoomControl={false} scrollWheelZoom={false}
      preferCanvas={false} className={'leaflet-shell' + (demo ? ' demo-map' : '')}>
      {demo ? <>
        {greens.map((positions,i) => <Polygon key={i} positions={positions} pathOptions={{stroke:false,fillColor:'#c4dfcd',fillOpacity:.95,interactive:false}}/>)}
        <Polyline positions={creek} pathOptions={{color:'#b9dadd',weight:14,opacity:1,interactive:false}}/>
        {roads.map((positions,i) => <Polyline key={'base' + i} positions={positions} pathOptions={{color:'#d2ddd2',weight:11,opacity:1,interactive:false}}/>)}
        {roads.map((positions,i) => <Polyline key={i} positions={positions} pathOptions={{color:'#f6faf4',weight:7,opacity:1,interactive:false}}/>)}
        {routes.map(route => <Polyline key={'demo-path-' + route.id} positions={route.geometry.coordinates.map(ll)}
          pathOptions={{color:'#fffffff0',weight:12,opacity:1,interactive:false}}/>)}
      </> : <TileLayer url={tileUrl} attribution={tileAttribution} eventHandlers={{tileerror:() => setTileError(true), tileload:() => setTileError(false)}} />}
      <MapState {...{points, picking, onPick, current, demo, reportMode, focusedShop}} onMap={setMap} />
      <ZoomControl position="bottomright" />
      {sorted.map(route => {
        const active = route.id === selected?.id;
        const positions = route.geometry.coordinates.map(ll);
        const handlers = {click: () => !picking && onSelect?.(route.id)};
        return <Polyline key={route.id} positions={positions} pathOptions={{color:active ? colours[0] : colours[1 + routes.indexOf(route) % 2],
          weight:active ? 8 : 6, opacity:active ? 1 : .8, lineCap:'round', dashArray:active ? null : '9 7'}}
          eventHandlers={handlers} />;
      })}
      {night && layers.lighting && selected?.segments.filter(s => s.lighting !== 'lit').map((segment,i) =>
        <Polyline key={i} positions={segment.coordinates.map(ll)} pathOptions={{color:segment.lighting === 'unlit' ? '#c66d09' : '#566275',
          dashArray:segment.lighting === 'unknown' ? '5 8' : null, weight:5, interactive:false}}/>)}
      {[[origin,'Starting point','#087e6d'],[destination,'Destination','#162b3d'],[current,'Current location','#4361d2']].map(([point,label,colour]) => point &&
        <CircleMarker key={label} center={ll(point.coordinates || point)} radius={8} pathOptions={{fillColor:colour,fillOpacity:1,color:'#fff',weight:3}}>
          <Popup><strong>{point.name || label}</strong><br/>{label}</Popup></CircleMarker>)}
      {reportMode && points.map((point,i) => <CircleMarker key={i} center={ll(point)} radius={9} pathOptions={{fillColor:'#0f766e',fillOpacity:1,color:'#fff',weight:3}} />)}
      {layers.facilities && plottedFacilities.map((item,i) => <CircleMarker key={i} center={ll(item.coordinates)} radius={6}
        pathOptions={{fillColor:item.kind === 'police' ? '#4268a2' : '#bd4e54',fillOpacity:1,color:'#fff',weight:2}}>
        <Popup><strong>{item.name}</strong><br/>{item.kind} · {item.proximity_m} m straight-line proximity<br/>Availability unverified</Popup>
      </CircleMarker>)}
      {layers.lamps && selected?.lamps.map((position,i) => <CircleMarker key={i} center={ll(position)} radius={4}
        pathOptions={{fillColor:'#ffd15f',fillOpacity:1,color:'#956215',weight:1}}><Popup>Mapped street lamp · operation unverified</Popup></CircleMarker>)}
      {plottedShops.map(shop => <Marker key={shop.id} position={ll(shop.coordinates)} icon={shopIcons[shop.status]}
        title={shop.name + ' · ' + shopStatusLabel(shop.status)} riseOnHover>
        {shop.id === focusedShop?.id && <Tooltip permanent direction="top">{shop.name}</Tooltip>}
        <Popup><strong>{shop.name}</strong><br/>{shopStatusLabel(shop.status)} · {shop.distance_m} m from route
          {shop.hours && <><br/>Published hours: {shop.hours}</>}</Popup>
      </Marker>)}
      {layers.reports && reports.filter(report => !['expired','rejected'].includes(report.status)).map(report =>
        <CircleMarker key={report.id} center={ll(report.coordinates)} radius={6} pathOptions={{fillColor:'#be741c',fillOpacity:1,color:'#fff',weight:2}}>
          <Popup><strong>{report.category}</strong><br/>{report.status === 'verified' ? 'Verified community report' : 'Unverified community report'}</Popup>
        </CircleMarker>)}
    </MapContainer>
    <div className="map-label"><MapPin size={16}/>{picking ? 'Click the map to place a point' : demo ? 'Illustrative district' : 'Route map'}</div>
    {shops.length > 0 && <button type="button" className="map-shop-filter" aria-pressed={shopFilter === 'open'}
      onClick={() => setShopFilter(shopFilter === 'open' ? 'all' : 'open')}>Open shops only</button>}
    <div className="map-tools">
      <button type="button" className="map-button" onClick={() => setLayersOpen(!layersOpen)} aria-label="Map layers" aria-expanded={layersOpen}><Layers3 size={19}/></button>
      <button type="button" className="map-button" onClick={recenter} aria-label="Fit route bounds"><Crosshair size={19}/></button>
      <button type="button" className="map-button" onClick={fullscreen} aria-label={expanded ? 'Exit fullscreen' : 'Fullscreen map'}>{expanded ? <Minimize size={19}/> : <Maximize size={19}/>}</button>
      {layersOpen && <div className="layer-menu">{shops.length > 0 && <label>Shops
        <select aria-label="Shop map filter" value={shopFilter} onChange={event => setShopFilter(event.target.value)}>
          <option value="all">All mapped</option><option value="open">Open by hours</option><option value="closed">Closed by hours</option><option value="unknown">Unknown hours</option><option value="hidden">Hide shops</option>
        </select></label>}{[['facilities','Emergency facilities'],['lamps','Mapped street lamps'],['lighting','Night lighting overlay'],['reports','Community reports']].map(([key,name]) =>
        <label key={key}><input type="checkbox" checked={layers[key]} onChange={event => setLayers({...layers,[key]:event.target.checked})}/>{name}</label>)}</div>}
    </div>
    <div className="map-legend">
      <span><i className="legend-selected"></i>Selected</span><span><i className="legend-alternate"></i>Alternative</span>
      {night && <><span><i className="legend-unlit"></i>Mapped unlit</span><span><i className="legend-unknown"></i>Unknown lighting</span></>}
      {shops.length > 0 && shopFilter !== 'hidden' && <><span><i className="legend-shop open"/>Open by hours</span><span><i className="legend-shop closed"/>Closed by hours</span><span><i className="legend-shop unknown"/>Hours unknown</span></>}
    </div>
    {tileError && !demo && <div className="map-tile-error" role="status"><LocateFixed size={16}/> Base map tiles are temporarily unavailable.</div>}
  </div>;
}

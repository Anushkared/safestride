import {useEffect, useState} from 'react';

const key = import.meta.env.VITE_GOOGLE_MAP_TILES_KEY?.trim();
const tileServer = 'https://tile.googleapis.com';
const modes = {walk:'walking', bicycle:'bicycling', motorbike:'two-wheeler', cab:'driving'};

export function googleDirectionsUrl(origin, destination, mode) {
  const params = new URLSearchParams({api:'1', origin:[...origin].reverse().join(','),
    destination:[...destination].reverse().join(','), travelmode:modes[mode] || modes.walk});
  return 'https://www.google.com/maps/dir/?' + params;
}

async function googleJson(path, params, signal, options = {}) {
  const url = tileServer + path + '?' + new URLSearchParams({...params, key});
  const response = await fetch(url, {...options, signal});
  if (!response.ok) throw new Error('Google Maps request failed');
  return response.json();
}

const wrapLongitude = longitude => ((longitude + 180) % 360 + 360) % 360 - 180;
const clampLatitude = latitude => Math.max(-90, Math.min(90, latitude));

export function useGoogleBasemap(map, enabled) {
  const [tiles, setTiles] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!map || !enabled || !key || failed) return;
    const setup = new AbortController();
    let viewportRequest;
    let session;

    const refreshAttribution = async () => {
      viewportRequest?.abort();
      const request = new AbortController();
      viewportRequest = request;
      const bounds = map.getBounds();
      const fullWorld = bounds.getEast() - bounds.getWest() >= 360;
      try {
        const {copyright} = await googleJson('/tile/v1/viewport', {
          session, zoom:map.getZoom(), north:clampLatitude(bounds.getNorth()), south:clampLatitude(bounds.getSouth()),
          east:fullWorld ? 180 : wrapLongitude(bounds.getEast()), west:fullWorld ? -180 : wrapLongitude(bounds.getWest()),
        }, AbortSignal.any([request.signal, AbortSignal.timeout(8000)]));
        if (!copyright) throw new Error('Google Maps attribution is unavailable');
        if (!request.signal.aborted) setTiles({copyright,
          url:tileServer + '/v1/2dtiles/{z}/{x}/{y}?' + new URLSearchParams({session,key})});
      } catch {
        if (!request.signal.aborted) setFailed(true);
      }
    };
    async function start() {
      try {
        const data = await googleJson('/v1/createSession', {}, AbortSignal.any([setup.signal, AbortSignal.timeout(8000)]), {
          method:'POST', headers:{'Content-Type':'application/json'},
          body:JSON.stringify({mapType:'roadmap',language:'en-IN',region:'IN'}),
        });
        if (setup.signal.aborted) return;
        if (!data.session) throw new Error('Google Maps session is unavailable');
        session = data.session;
        map.on('moveend', refreshAttribution);
        await refreshAttribution();
      } catch {
        if (!setup.signal.aborted) setFailed(true);
      }
    }
    start();
    return () => {
      setup.abort();
      viewportRequest?.abort();
      map.off('moveend', refreshAttribution);
    };
  }, [map, enabled, failed]);
  return {tiles:enabled && !failed ? tiles : null, failed:enabled && failed, fallBack:() => setFailed(true)};
}

const base = import.meta.env.VITE_API_BASE || '/api';

export async function api(path, {method = 'GET', data, signal} = {}) {
  const response = await fetch(base + path, {
    method, signal, credentials: 'include',
    headers: method === 'GET' ? {} : {'Content-Type': 'application/json', 'X-SafeStride-Request': '1'},
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result?.success) {
    const error = new Error(result?.error?.message || 'SafeStride could not reach its server. Try again.');
    error.code = result?.error?.code;
    throw error;
  }
  return result.data;
}

export const pointParams = ([lon, lat]) => new URLSearchParams({lon, lat}).toString();
export const km = (metres) => (metres / 1000).toFixed(2) + ' km';
export const mins = seconds => {
  const minutes = Math.max(1,Math.round(seconds/60));
  if (minutes < 60) return minutes + ' min';
  const remaining = minutes % 60;
  return Math.floor(minutes/60) + ' hr' + (remaining ? ' ' + remaining + ' min' : '');
};
export const percent = (value) => Math.round(value * 100) + '%';
export const ROUTE_SCORE_MAX = 79;
export const routePoints = value => value == null ? null : Math.round(Math.min(100, Math.max(0, value)) * ROUTE_SCORE_MAX / 100);
export const formatRouteScore = value => value == null ? '—' : `${routePoints(value)}/${ROUTE_SCORE_MAX}`;
export const date = (value) => value ? new Intl.DateTimeFormat('en-IN', {dateStyle: 'medium', timeStyle: 'short'}).format(new Date(value)) : 'Unavailable';
export const disclaimer = 'SafeStride provides comparative safety recommendations based on available information. It cannot guarantee personal safety. Always remain aware of your surroundings.';

export function coordinatesFromText(value) {
  const match = value.trim().match(/^([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)$/);
  if (!match) return null;
  const [lat, lon] = match.slice(1).map(Number);
  if (Math.abs(lat) > 90 || Math.abs(lon) > 180) throw new Error('Latitude must be between −90 and 90 and longitude between −180 and 180.');
  return [lon, lat];
}

export function suggestPlaces(text, places) {
  const normalise = value => value.toLowerCase().replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ').trim();
  const query = normalise(text);
  if (query.length < 2 || !/\p{L}/u.test(query)) return [];
  const words = query.split(' ');
  const matches = [];
  const seen = new Set();
  for (const place of places) {
    const name = normalise(place.name);
    const address = normalise(place.address || '');
    const key = name + '|' + place.coordinates.join(',');
    if (!seen.has(key) && words.every(word => (name + ' ' + address).includes(word))) {
      seen.add(key);
      matches.push({place, rank:name === query ? 0 : name.startsWith(query) ? 1 : 2});
    }
  }
  return matches.sort((a,b) => a.rank - b.rank).slice(0,6).map(({place}) => place);
}

export async function resolvePlaceInput(text, search, selectBest = true) {
  const query = text.trim();
  if (query.length < 2) return {error:'Enter a place name or latitude, longitude.'};
  const coordinates = coordinatesFromText(query);
  if (coordinates) return {place:{name:query, coordinates}};

  const choices = await search(query);
  if (!choices.length) return {error:'No matching places. Try adding a city or postcode.'};
  if (!selectBest) return {choices};
  if (choices.length === 1) return {place:choices[0]};

  const normalise = value => value.toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const [name, ...area] = query.split(',').map(normalise).filter(Boolean);
  const exact = choices.filter(option => normalise(option.name) === name &&
    area.every(part => normalise(option.address || '').includes(part)));
  return exact.length === 1 ? {place:exact[0]} : {choices};
}

export function kolkataDeparture(localTime) {
  if (!localTime) return undefined;
  return new Date(localTime + ':00+05:30').toISOString();
}

export function geolocate() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error('Location is unavailable here. Enter coordinates or select a point on the map.'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({coords}) => resolve([coords.longitude, coords.latitude]),
      ({code}) => reject(new Error(code === 1 ? 'Location permission was denied. Enter coordinates or select a point on the map.' :
        'Your current location could not be determined. Try again or select a point on the map.')),
      {enableHighAccuracy: false, timeout: 9000, maximumAge: 30000}
    );
  });
}

export async function copyText(text) {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return;
    } catch {
      // Try the document fallback when browser clipboard permission is blocked.
    }
  }
  const field = document.createElement('textarea');
  field.value = text;
  field.style.position = 'fixed';
  field.style.opacity = '0';
  field.setAttribute('readonly', '');
  document.body.appendChild(field);
  field.select();
  const copied = document.execCommand('copy');
  field.remove();
  if (!copied) throw new Error('Clipboard access is unavailable. Select and copy the visible summary.');
}

export async function shareText(title, text) {
  if (navigator.share) {
    try {
      await navigator.share({title, text});
      return 'Share sheet opened';
    } catch (error) {
      if (error.name === 'AbortError') return '';
    }
  }
  await copyText(text);
  return 'Copied to clipboard';
}

export function routeSummary(origin, destination, route, mode, coordinates) {
  const modeLabel = {walk:'Walking', bicycle:'Bicycle', motorbike:'Motorbike', cab:'Cab'}[route.travel_mode || 'walk'];
  return [
    mode === 'demo' ? 'SafeStride • Illustrative route snapshot' : 'SafeStride • ' + modeLabel + ' route snapshot',
    origin.name, destination.name, km(route.distance_m) + ' · about ' + mins(route.duration_s),
    coordinates ? 'Location snapshot: ' + coordinates[1].toFixed(5) + ', ' + coordinates[0].toFixed(5) : null,
  ].filter(Boolean).join('\n');
}

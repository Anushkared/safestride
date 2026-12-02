import {describe, expect, it, vi} from 'vitest';
import {districtPresets} from './districtPresets';
import {api, coordinatesFromText, formatRouteScore, geolocate, kolkataDeparture, resolvePlaceInput, routePoints, routeSummary, suggestPlaces} from './services';

describe('SafeStride client', () => {
  it('scales route scores below 80 and preserves missing scores', () => {
    expect(routePoints(100)).toBe(79);
    expect(formatRouteScore(86)).toBe('68/79');
    expect(formatRouteScore(50)).toBe('40/79');
    expect(formatRouteScore(null)).toBe('—');
  });

  it('suggests cached places by partial name and city while removing duplicate pins', () => {
    const station = {name:'Railway Station',address:'Davanagere',coordinates:[75.9195,14.4679]};
    const other = {name:'Railway Station',address:'Bengaluru',coordinates:[77.57,12.98]};
    expect(suggestPlaces('davan rail', [other, station, station])).toEqual([station]);
    expect(suggestPlaces('railway', [other, station])).toEqual([other, station]);
    expect(suggestPlaces('14.46, 75.91', [station])).toEqual([]);
  });
  it('uses typed coordinates directly and resolves unique submitted place names', async () => {
    const place = {name:'Juniper Library', address:'West Campus', coordinates:[77.5918,12.9773]};
    const search = vi.fn().mockResolvedValue([place]);
    await expect(resolvePlaceInput('12.9773, 77.5918',search)).resolves.toEqual({
      place:{name:'12.9773, 77.5918',coordinates:place.coordinates},
    });
    expect(search).not.toHaveBeenCalled();
    await expect(resolvePlaceInput('Juniper Library',search)).resolves.toEqual({place});
  });

  it('uses the typed city to distinguish names and preserves genuinely ambiguous results', async () => {
    const choices = [
      {name:'Central Library',address:'Central Library, Bengaluru',coordinates:[77.6,12.9]},
      {name:'Central Library',address:'Central Library, Mysuru',coordinates:[76.6,12.3]},
    ];
    const search = vi.fn().mockResolvedValue(choices);
    await expect(resolvePlaceInput('Central Library, Bengaluru',search)).resolves.toEqual({place:choices[0]});
    await expect(resolvePlaceInput('Central Library',search)).resolves.toEqual({choices});
    await expect(resolvePlaceInput('Central Library, Bengaluru',search,false)).resolves.toEqual({choices});
    await expect(resolvePlaceInput('Unknown',async () => [])).resolves.toHaveProperty('error');
  });
  it('parses manual coordinates in GeoJSON order and validates their range', () => {
    expect(coordinatesFromText('12.97730, 77.59180')).toEqual([77.5918, 12.9773]);
    expect(coordinatesFromText('Juniper Library')).toBeNull();
    expect(() => coordinatesFromText('90.1, 80')).toThrow(/Latitude/);
  });
  it('converts departure from India Standard Time', () => {
    expect(kolkataDeparture('2026-12-03T19:00')).toBe('2026-12-03T13:30:00.000Z');
    expect(kolkataDeparture('')).toBeUndefined();
  });
  it('labels illustrative snapshots and excludes exact current location by default', () => {
    const route = {distance_m: 1512, duration_s:960};
    const origin = {name:'Library'}, destination = {name:'Metro'};
    expect(routeSummary(origin,destination,route,'demo')).toContain('Illustrative');
    expect(routeSummary(origin,destination,route,'demo')).not.toContain('Location snapshot');
    expect(routeSummary(origin,destination,route,'real',[77,12])).toContain('12.00000, 77.00000');
  });
  it('reports denied location permission', async () => {
    vi.stubGlobal('navigator', {geolocation:{getCurrentPosition:(_success,error) => error({code:1})}});
    try { await expect(geolocate()).rejects.toThrow('permission was denied'); }
    finally { vi.unstubAllGlobals(); }
  });
  it('surfaces structured provider errors and uses the mutation header', async () => {
    const mock = vi.fn().mockResolvedValue(new Response(JSON.stringify({success:false,error:{code:'PROVIDER_UNAVAILABLE',message:'Walking provider disconnected'}}), {status:503}));
    vi.stubGlobal('fetch',mock);
    try {
      await expect(api('/routes',{method:'POST',data:{}})).rejects.toMatchObject({code:'PROVIDER_UNAVAILABLE',message:'Walking provider disconnected'});
      expect(mock.mock.calls[0][1].headers['X-SafeStride-Request']).toBe('1');
    } finally { vi.unstubAllGlobals(); }
  });
  it('provides verified Karnataka district presets with distinct coordinates', () => {
    expect(districtPresets.length).toBe(14);
    expect(new Set(districtPresets.map(item => item.id)).size).toBe(14);
    for (const item of districtPresets) {
      expect(item.origin.coordinates).toHaveLength(2);
      expect(item.destination.coordinates).toHaveLength(2);
      expect(item.origin.coordinates).not.toEqual(item.destination.coordinates);
    }
  });
});

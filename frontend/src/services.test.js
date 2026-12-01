import {describe, expect, it, vi} from 'vitest';
import {api, coordinatesFromText, geolocate, kolkataDeparture, routeSummary} from './services';

describe('SafeStride client', () => {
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
});

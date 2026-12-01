import {describe, expect, it} from 'vitest';
import {shopHoursStatus} from './shopHours';

const inBengaluru = (hours, date) => shopHoursStatus({hours,coordinates:[77.6,12.97]},new Date(date));

describe('published shop hours', () => {
  it('uses the shop time zone for simple weekly hours', () => {
    expect(inBengaluru('Mo-Sa 09:00-20:00; Su off','2026-12-01T04:30:00Z')).toBe('open');
    expect(inBengaluru('Mo-Sa 09:00-20:00; Su off','2026-12-01T14:30:00Z')).toBe('closed');
    expect(inBengaluru('Mo-Sa 09:00-20:00; Su off','2026-12-06T05:00:00Z')).toBe('closed');
  });

  it('handles overnight spans, split shifts and 24-hour shops', () => {
    expect(inBengaluru('Mo 22:00-02:00','2026-11-30T19:30:00Z')).toBe('open');
    expect(inBengaluru('Mo-Fr 09:00-13:00,14:00-18:00','2026-12-01T08:00:00Z')).toBe('closed');
    expect(inBengaluru('24/7','2026-12-06T03:00:00Z')).toBe('open');
  });

  it('preserves uncertainty for missing or unsupported rules', () => {
    expect(inBengaluru('','2026-12-01T04:30:00Z')).toBe('unknown');
    expect(inBengaluru('Mo-Fr 09:00-18:00; PH off','2026-12-01T04:30:00Z')).toBe('unknown');
    expect(inBengaluru('sunrise-sunset','2026-12-01T04:30:00Z')).toBe('unknown');
  });
});

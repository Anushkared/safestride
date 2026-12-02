import {expect, it} from 'vitest';
import {googleDirectionsUrl} from './googleMaps';

it.each([
  ['walk', 'walking'],
  ['bicycle', 'bicycling'],
  ['motorbike', 'two-wheeler'],
  ['cab', 'driving'],
])('opens %s directions with latitude before longitude', (mode, travelmode) => {
  const url = new URL(googleDirectionsUrl([75.9195682, 14.4679807], [75.9226834, 14.4671079], mode));
  expect(url.origin + url.pathname).toBe('https://www.google.com/maps/dir/');
  expect(Object.fromEntries(url.searchParams)).toEqual({
    api:'1', origin:'14.4679807,75.9195682', destination:'14.4671079,75.9226834', travelmode,
  });
});

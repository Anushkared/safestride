import {expect, it} from 'vitest';
import {sampleIndicatorsForRoute} from './routeSamples';

const route = {distance_m:980, geometry:{coordinates:[[75.918,14.468],[75.922,14.468],[75.925,14.465]]}};

it('keeps sample figures stable when the same route is recalculated or reversed', () => {
  const samples = sampleIndicatorsForRoute(route);
  const reversed = {...route, geometry:{coordinates:[...route.geometry.coordinates].reverse()}};
  expect(sampleIndicatorsForRoute(structuredClone(route))).toEqual(samples);
  expect(sampleIndicatorsForRoute(reversed)).toEqual(samples);
});

it('varies sample incident and pole counts for different paths between the same endpoints', () => {
  const [start, , end] = route.geometry.coordinates;
  const alternate = {...route, geometry:{coordinates:[start,[75.922,14.476],end]}};
  const originalSamples = sampleIndicatorsForRoute(route);
  const alternateSamples = sampleIndicatorsForRoute(alternate);
  expect(alternateSamples.lighting.value).not.toBe(originalSamples.lighting.value);
  expect(alternateSamples.incidents.value).not.toBe(originalSamples.incidents.value);
});

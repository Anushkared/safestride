// Display fixtures only. The routing API computes scores from its own evidence.
const exampleIncidents = ['blocked footpath', 'bicycle near-miss', 'minor collision', 'road obstruction'];

export function sampleIndicatorsForRoute(route) {
  const points = route.geometry.coordinates.map(point => point.map(value => value.toFixed(5)).join(','));
  const forward = points.join(';');
  const backward = points.reverse().join(';');
  const path = forward < backward ? forward : backward;
  let hash = 2166136261;
  for (const character of path) hash = Math.imul(hash ^ character.charCodeAt(0), 16777619);
  const seed = hash >>> 0;
  const metres = Math.min(route.distance_m, 2500);
  const poles = Math.max(1, Math.round(metres / (35 + seed % 40)));
  const incidents = (seed >>> 8) % Math.min(7, 3 + Math.floor(metres / 600));
  const example = exampleIncidents[(seed >>> 16) % exampleIncidents.length];
  return {
    lighting: {name:'Street lighting', value:`${poles} example ${poles === 1 ? 'pole' : 'poles'}`,
      detail:'Synthetic pole count for an example section of up to 2.5 km.'},
    incidents: {name:'Historical incidents', value:`${incidents} fictional ${incidents === 1 ? 'incident' : 'incidents'}`,
      detail:incidents ? `The sample scenario includes a ${example}.` : 'The sample scenario has no incidents.'},
    activity: {name:'Crowd activity', value:'72 pedestrians / 15 min',
      detail:'Simulated count at an example pedestrian checkpoint.'},
  };
}

import {Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts';
import {formatRouteScore, km, mins, percent, ROUTE_SCORE_MAX, routePoints} from './services';

export default function Comparison({result}) {
  const {comparison, routes} = result;
  const tick = {fontSize:11,fill:'var(--muted)'};
  const data = routes.map((route,i) => ({
    name:'Route ' + (i+1), Observed:routePoints(route.observed_score),
    Shared:routePoints(comparison.scores[route.id]), Confidence:Math.round(route.confidence * 100),
  }));
  return <div className="compare">
    <p>{routes.length < 2 ? 'Only one walking route is available for this analysis.' :
      'Shared effective evidence: ' + percent(comparison.weight) + '. ' + (comparison.weight < .5 ? 'Evidence is too limited for a reliable safety comparison.' : 'Shared scores use the same evidence weights.')}</p>
    {routes.length > 1 && <div style={{width:'100%', height:190}} aria-hidden="true"><ResponsiveContainer><BarChart data={data} margin={{top:6,right:4,left:-26,bottom:0}}>
      <CartesianGrid stroke="var(--line)" strokeDasharray="3 3" vertical={false}/>
      <XAxis dataKey="name" tick={tick} stroke="var(--muted)"/>
      <YAxis yAxisId="score" domain={[0,ROUTE_SCORE_MAX]} ticks={[0,20,40,60,ROUTE_SCORE_MAX]} tick={tick} stroke="var(--muted)"/>
      <YAxis yAxisId="confidence" orientation="right" domain={[0,100]} tickFormatter={value => `${value}%`} tick={tick} stroke="var(--muted)"/>
      <Tooltip cursor={{fill:'var(--soft)'}} contentStyle={{background:'var(--surface)',borderColor:'var(--line)'}}
        labelStyle={{color:'var(--ink)'}} itemStyle={{color:'var(--ink)'}}
        formatter={(value, name) => [name === 'Confidence' ? `${value}%` : `${value}/${ROUTE_SCORE_MAX}`, name]}/>
      <Legend wrapperStyle={{fontSize:11}}/><Bar yAxisId="score" dataKey="Observed" fill="var(--accent)" radius={[3,3,0,0]}/>
      <Bar yAxisId="score" dataKey="Shared" fill="var(--chart-shared)" radius={[3,3,0,0]}/>
      <Bar yAxisId="confidence" dataKey="Confidence" fill="var(--chart-confidence)" radius={[3,3,0,0]}/>
    </BarChart></ResponsiveContainer></div>}
    <div className="table-wrap"><table><caption className="sr-only">Walking alternatives and common indicator evidence</caption><thead><tr><th>Route</th><th>Walk</th><th>Observed</th><th>Shared</th><th>Confidence</th><th>Coverage</th></tr></thead><tbody>
      {routes.map((route,i) => <tr key={route.id}><th>Route {i+1}</th><td>{km(route.distance_m)}<br/>{mins(route.duration_s)}</td><td>{formatRouteScore(route.observed_score)}</td><td>{formatRouteScore(comparison.scores[route.id])}</td><td>{percent(route.confidence)}</td><td>{percent(route.data_coverage)}</td></tr>)}
    </tbody></table></div>
  </div>;
}

import {Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts';
import {km, mins, percent} from './services';
import {scoreLabel} from './Analysis';

export default function Comparison({result}) {
  const {comparison, routes} = result;
  const data = routes.map((route,i) => ({
    name:'Route ' + (i+1), Observed:route.observed_score,
    Shared:comparison.scores[route.id] ?? null, Confidence:Math.round(route.confidence * 100),
  }));
  return <div className="compare">
    <p>{routes.length < 2 ? 'Only one walking route is available for this analysis.' :
      'Shared effective evidence: ' + percent(comparison.weight) + '. ' + (comparison.weight < .5 ? 'Evidence is too limited for a reliable safety comparison.' : 'Shared scores use the same evidence weights.')}</p>
    {routes.length > 1 && <div style={{width:'100%', height:190}} aria-hidden="true"><ResponsiveContainer><BarChart data={data} margin={{top:6,right:4,left:-26,bottom:0}}>
      <CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="name" tick={{fontSize:11}}/><YAxis domain={[0,100]} tick={{fontSize:11}}/>
      <Tooltip/><Legend wrapperStyle={{fontSize:11}}/><Bar dataKey="Observed" fill="#138974" radius={[3,3,0,0]}/>
      <Bar dataKey="Shared" fill="#7081a8" radius={[3,3,0,0]}/><Bar dataKey="Confidence" fill="#b18130" radius={[3,3,0,0]}/>
    </BarChart></ResponsiveContainer></div>}
    <div className="table-wrap"><table><caption className="sr-only">Walking alternatives and common indicator evidence</caption><thead><tr><th>Route</th><th>Walk</th><th>Observed</th><th>Shared</th><th>Confidence</th><th>Coverage</th></tr></thead><tbody>
      {routes.map((route,i) => <tr key={route.id}><th>Route {i+1}</th><td>{km(route.distance_m)}<br/>{mins(route.duration_s)}</td><td>{scoreLabel(route.observed_score)}</td><td>{scoreLabel(comparison.scores[route.id])}</td><td>{percent(route.confidence)}</td><td>{percent(route.data_coverage)}</td></tr>)}
    </tbody></table></div>
  </div>;
}

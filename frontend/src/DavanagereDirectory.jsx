import {useState} from 'react';
import {MapPin} from 'lucide-react';

const sections = [
  ['Shops', 'Shops'], ['Named_Roads', 'Named roads'], ['Road_Summary', 'Road totals'],
  ['Bus_Transport', 'Bus transport'], ['Colleges', 'Colleges'],
];

export default function DavanagereDirectory({tables, choose, busy}) {
  const [section, setSection] = useState('Shops');
  const roads = section === 'Named_Roads' || section === 'Road_Summary';
  return <details className="explain city-directory">
    <summary><MapPin size={17}/> Davanagere directory</summary>
    <div className="city-directory-body">
      <label htmlFor="directory-section">Browse Davanagere</label>
      <select id="directory-section" value={section} onChange={event => setSection(event.target.value)}>
        {sections.map(([key, label]) => <option key={key} value={key}>{label} ({tables[key].length})</option>)}
      </select>
      {roads && <p>Published city-level lengths. Route distances come from the route map.</p>}
      {section === 'Bus_Transport' && <p>Directory listings may refer to the same station. Published hours describe the facility.</p>}
      <ul className="city-directory-list">
        {tables[section].map((row,index) => <li key={index}>
          <strong>{row.name || row.road_name || row.road_category}</strong>
          {roads ? <span>{row.road_length_km.toLocaleString('en-IN')} km</span> : <>
            <span>{row.address_or_area}</span>
            <span>{!row.opening_hours || row.opening_hours === 'Unknown' ? 'Hours unknown' : 'Directory hours · ' + row.opening_hours}</span>
          </>}
          {row.coordinates && <div className="lookup-actions">
            <button type="button" className="text-button" disabled={busy} onClick={() => choose('origin',row)}>Use as start</button>
            <button type="button" className="text-button" disabled={busy} onClick={() => choose('destination',row)}>Use as destination</button>
          </div>}
          <small>{row.source}</small>
          {row.location_url && <small>Location confirmed by <a className="inline-link" href={row.location_url}>{row.location_source}</a>.</small>}
        </li>)}
      </ul>
      <p>Streetlight locations and road lighting are unknown in the supplied tables.</p>
    </div>
  </details>;
}

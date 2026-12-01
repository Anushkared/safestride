import tzLookup from 'tz-lookup';

const days = ['Mo','Tu','We','Th','Fr','Sa','Su'];
const dayRange = /^(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?$/;
const timeRange = /^(\d{2}):(\d{2})\s*-\s*(\d{2}):(\d{2})$/;
const schedules = new Map();

function parseSchedule(hours) {
  if (hours === '24/7') return true;
  if (!hours || hours.length > 300) return null;
  const week = [];
  for (const section of hours.split(';')) {
    const match = /^(?:([A-Za-z,-]+)\s+)?(.+)$/.exec(section.trim());
    if (!match) return null;
    const selectedDays = new Set();
    for (const range of (match[1] || 'Mo-Su').split(',')) {
      const day = dayRange.exec(range);
      if (!day) return null;
      const first = days.indexOf(day[1]);
      const last = days.indexOf(day[2] || day[1]);
      for (let i = first; ; i = (i + 1) % 7) {
        selectedDays.add(i);
        if (i === last) break;
      }
    }
    const ranges = [];
    if (!/^(off|closed)$/.test(match[2])) {
      for (const range of match[2].split(',')) {
        const time = timeRange.exec(range.trim());
        if (!time) return null;
        const [startHour,startMinute,endHour,endMinute] = time.slice(1).map(Number);
        if (startHour > 23 || endHour > 24 || startMinute > 59 || endMinute > 59 || (endHour === 24 && endMinute)) return null;
        const start = startHour * 60 + startMinute;
        const end = endHour * 60 + endMinute;
        if (start === end) return null;
        ranges.push([start,end]);
      }
    }
    for (const day of selectedDays) {
      if (week[day] && ranges.length && week[day].length) return null;
      week[day] = ranges;
    }
  }
  return week;
}

const statuses = {
  open:'Open by published hours',
  closed:'Closed by published hours',
  unknown:'Hours unknown',
};
export const shopStatusLabel = status => statuses[status];

export function shopHoursStatus(shop, at = new Date()) {
  const hours = shop.hours?.trim();
  if (!hours) return 'unknown';
  if (!schedules.has(hours)) {
    if (schedules.size >= 500) schedules.clear();
    schedules.set(hours,parseSchedule(hours));
  }
  const week = schedules.get(hours);
  if (week === true) return 'open';
  if (!week) return 'unknown';
  try {
    const [lon,lat] = shop.coordinates;
    const local = new Intl.DateTimeFormat('en-GB', {timeZone:tzLookup(lat,lon), weekday:'short',
      hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(at);
    const values = Object.fromEntries(local.map(part => [part.type,part.value]));
    const day = days.indexOf(values.weekday.slice(0,2));
    const minute = 60*Number(values.hour) + Number(values.minute);
    if (day < 0 || !Number.isFinite(minute)) return 'unknown';
    if (week[day]?.length === 0) return 'closed';
    const current = week[day]?.some(([start,end]) => minute >= start && (end < start || minute < end));
    const overnight = week[(day+6)%7]?.some(([start,end]) => end < start && minute < end);
    return current || overnight ? 'open' : 'closed';
  } catch {
    return 'unknown';
  }
}

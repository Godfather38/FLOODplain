// Experimental rainfall outlook. Never contributes to road ratings.
const feed = 'https://raw.githubusercontent.com/Godfather38/FLOODplain/radar-data/radar.json';
const minute = 60000;
export function radarText(data, points, limits, now) {
  const start = Date.parse(data?.scan);
  const age = now - start;
  if (data?.version !== 1 || !Number.isFinite(age) || age < 0 || age > 15 * minute)
    return 'Recent radar unavailable.';
  if (data.status === 'no-track') return 'No reliable storm track. Rain can still develop.';
  if (data.status !== 'tracked') return 'Radar forecast unavailable.';
  const rows = [];
  for (const point of points) {
    const bins = data.points?.[point.id];
    if (!Array.isArray(bins) || bins.length !== 12 ||
        !bins.every(v => Number.isFinite(v) && v >= 0 && v <= 4)) continue;
    rows.push({name: point.short, inches: bins.reduce((a, b) => a + b, 0)});
  }
  if (!rows.length) return 'Radar forecast unavailable for these crossings.';
  const time = t => new Date(t).toLocaleTimeString('en-US', {
    timeZone: 'America/Phoenix', hour: 'numeric', minute: '2-digit'
  });
  const window = time(start) + ' to ' + time(start + 60 * minute) + ' Arizona time';
  rows.sort((a, b) => b.inches - a.inches);
  const heavy = rows.filter(r => r.inches >= limits.caution.h1);
  const top = rows[0];
  const amount = top.inches < .01 ? 'under 0.01' : top.inches.toFixed(2);
  const label = heavy.length ? (top.inches >= limits.danger.h1 ? 'Very heavy rain possible' : 'Heavy rain possible')
    : 'Highest estimated rainfall';
  const others = heavy.length > 1 ? ' Also at ' + heavy.slice(1).map(r => r.name).join(', ') + '.' : '';
  const gaps = points.length > rows.length ? ' Some crossings have no forecast.' : '';
  return label + ' near ' + top.name + ', ' + amount + ' in. from ' + window + '.' + others + gaps +
    ' Storms can change. Road conditions are separate.';
}

let snapshot;
let busy = false;
export function paintRadar(points, limits) {
  const panel = document.getElementById('radar-outlook');
  if (panel) panel.textContent = radarText(snapshot, points, limits, Date.now());
}

export async function refreshRadar(redraw) {
  if (busy) return;
  busy = true;
  try {
    const r = await fetch(feed, {cache: 'no-store', signal: AbortSignal.timeout(10000)});
    if (r.ok) snapshot = await r.json();
  } catch {
    // The previous result can only display until its original expiry.
  } finally {
    busy = false;
    redraw();
  }
}

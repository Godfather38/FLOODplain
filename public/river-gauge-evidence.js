// Presentation only. Model water levels, upstream measurements and road scoring
// remain independent. A valid reading (including 0 cfs) is not a road clearance.
const localTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Phoenix', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
});
const discharge = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
export function riverGaugeEvidence(observations, ids, names, now, staleMs) {
  const rows = new Map();
  for (const row of observations ?? []) {
    if (!Number.isFinite(row.time) || row.time > now || now - row.time > staleMs ||
        !Number.isFinite(row.cfs) || row.cfs < 0) continue;
    if (!rows.has(row.siteId) || rows.get(row.siteId).time < row.time) rows.set(row.siteId, row);
  }
  const label = id => names[id]?.name ?? id;
  const available = ids.flatMap(id => {
    const r = rows.get(id);
    return r ? [label(id) + ': ' + discharge.format(r.cfs) + ' cfs at ' + localTime.format(r.time) + ' AZ'] : [];
  });
  const missing = ids.filter(id => !rows.has(id)).map(label);
  return {
    why: available.length ? available.join(' · ') : 'No recent valid USGS discharge reading.',
    detail: [
      missing.length ? 'Missing or stale: ' + missing.join('; ') + '.' : null,
      'Measured river flow at the named gauges, not water depth or road clearance at this bridge.',
    ].filter(Boolean).join(' '),
  };
}

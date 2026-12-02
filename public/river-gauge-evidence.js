// Presentation only. Gauge discharge never implies current road clearance.
const localTime = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/Phoenix', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
});
const discharge = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

function latestValid(observations, now) {
  const rows = new Map();
  for (const row of observations ?? []) {
    if (!Number.isFinite(row.time) || row.time <= 0 || row.time > now ||
        !Number.isFinite(row.cfs) || row.cfs < 0) continue;
    if (!rows.has(row.siteId) || rows.get(row.siteId).time < row.time) rows.set(row.siteId, row);
  }
  return rows;
}

// Keep the observed time and discharge even if the scoring engine considers
// the series stale. Reject future values at the time of ingestion.
export function gaugeObservations(sites, series, now) {
  return [...latestValid(sites.flatMap((siteId, i) =>
    (series[i]?.['00060'] ?? []).map(({ t, v }) => ({ siteId, time: t, cfs: v }))
  ), now).values()];
}

export function crossingGaugeIds(fp) {
  return [...new Set([...(fp.river ?? []), ...(fp.wash?.usgs ?? [])])];
}

export function riverGaugeEvidence(observations, ids, names, now, staleMs) {
  const latest = latestValid(observations, now);
  const rows = [...new Set(ids)].map(id => {
    const r = latest.get(id);
    const name = names[id]?.name ?? id;
    const status = !r ? 'missing' : now - r.time > staleMs ? 'stale' : 'current';
    const value = !r ? 'No valid reading available' :
      (status === 'stale' ? 'Stale, last valid: ' : '') +
      discharge.format(r.cfs) + ' cfs at ' + localTime.format(r.time) + ' AZ';
    return { id, name, status, value };
  });
  return {
    rows,
    why: rows.map(r => r.name + ': ' + r.value).join(' · '),
    detail: 'Measured river flow at the named gauges, not water depth or road clearance at this crossing.',
  };
}

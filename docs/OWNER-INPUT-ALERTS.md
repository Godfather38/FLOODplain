# Experimental owner input alerts

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

Owner alerts compare fetched inputs with the configured inventory; they do not use crossing confidence, numerical ratings, `evidenceAvailable`, or lack of local instrumentation as outage criteria. No UI or rating behavior changes.

## Expected inputs

- Each of the six `USGS_SITES`: nonnegative discharge (`00060`) and a valid observation time no more than three hours old.
- Rain stations referenced by `FAILURE_POINTS.rain` (currently nine): nonnegative values for the windows used by their configured rules, including h6; timestamp no more than 24 hours old, matching existing rain evaluation. Maintenance is reported separately.
- A quiet rain gauge: the county empties a gauge's rain totals once it has gone 12 hours without a report (raw value -999). That counts as a quiet gauge, not a malformed reading. It is reported after 24 hours, or right away when a crossing has no other rain gauge reading. The scorecard's rain check already leaves an emptied gauge out and uses the crossing's other gauges.
- Midnight reports: the county feed stamps a gauge's 12:00 AM report 5:00 PM the same day until that gauge reports again. In 209 saved copies of the feed (Oct 31, 2026 to Jan 1, 2027), all 532 future stamps had exactly this form. `countyReportTime` in `public/logic.js` reads them as 12:00 AM, for the scorecard's rain and wash checks and for these alerts. Any other future time is still refused.
- Stream stations referenced by `FAILURE_POINTS.wash.alert` (currently 6443): nonnegative flow and a timestamp no more than three hours old.
- County, NWS, and both TransView event lists: valid expected structure. Empty lists are healthy. No particular event or nearby barricade is required.
- County records with a missing/unrecognized status or invalid geometry identify the affected record and field, rather than marking the whole response malformed. The Nov 5, 2026 incident was a readable response containing W Gates Pass Rd with a null Status. This remains an input gap until the county supplies a readable status; the app does not invent one. All seven official county status codes are accepted.
- Successful evaluation of every configured area.

No local pavement sensor, retired USGS gauge, bridge model, structure elevation, driver report, or site-specific flow-to-road relation is required. These are not monitored outages. In particular Sanders uses Cortaro and Trico remote measurements; its structural unknown assessment is not an owner alert.

## Delivery

Every tick attempts computation before subscriber scheduling and independently of the closure monitor. Owner email runs after subscriber delivery, including on an early return for an already-handled minute. Owner diagnostics, their persistence, and email failures cannot abort assessment or scheduled texts and pushes. The existing four-minute verdict cache is retained: alerts occur on the first actual failed check, normally within four minutes plus trigger delay. A stopped Apps Script trigger cannot report its own failure.

Messages go only through MailApp to Session.getEffectiveUser().getEmail(), the established owner destination. No public/private push topics are used. Check the trigger's effective owner and MailApp authorization before any separately approved deployment.

State is stored in individual `ownerHealth:<input>` script properties plus `ownerHealthIds`. Identical reasons are sent once; changed reasons are new incidents. A validated input recovery is sent only after a delivered problem. Unchecked inputs do not recover. Computation failure suppresses pending input recovery. Recovery describes input availability, never road conditions.

Failed delivery is retried with delays of 2, 4, 8, and 16 minutes (five total attempts per reason transition); attempts persist across runs. Delivery is marked only after MailApp returns successfully. After five failures it stays pending without further sends until the condition changes; inspect the per-input state to diagnose delivery. MailApp cannot guarantee exactly-once delivery if a process stops after acceptance but before state persistence. A ten-minute delivery lease serializes owner email attempts. The shared script lock covers only reading and updating state, never the MailApp network call. A failed final state save leaves the lease in place until it expires, after which a bounded retry may duplicate an already accepted email. This is reported in the private execution log, not claimed as exactly-once delivery.

The legacy aggregate `feed=health` response is retained for compatibility; it is not the source of the new owner alerts. The detailed inventory is persisted in script properties, not exposed as a new public endpoint.

County parsing is shared by the browser, assessment engine, Apps Script diagnostics, and Worker. Readable points survive a partial failure, while missing, malformed, and truncated responses stay distinct from a valid empty list. Closure change notifications can add a confirmed closure from a partial list, but cannot announce a reopening until county input is complete again.

## Validation

`npm test`: full repository suite, including owner-health tests for expected inventory, structural non-alerts, partial outages, stale/future/malformed/empty readings, valid empty event lists, stable deduplication, reason changes, recovery, failed sends, retry limits, compute failure, and closure-monitor isolation without subscribers. All sends are mocked.

`npm run build:gas`: rebuild the tracked WashWatch.gs bundle and parse as ES2019. No deployment or live notification is part of this work.

## Review hardening

Missing evaluator, null output, incomplete area coverage, malformed verdict fields, and malformed or stale cached verdicts produce actionable compute incidents. Only a newly computed, validated all-area result records compute recovery; reading a valid cache never clears an incident.

Reading diagnostics include the actual last observation timestamp and its age at the input check. These fields update without becoming part of the reason fingerprint, so increasing age alone does not resend an alert.

Observation and delivery state updates use a 100 ms `tryLock` and batched property writes. Contention defers observations to the next fresh input check and delivery to a later tick; it does not throw into the assessment path. Signup and report locks are unchanged. An observation older than the stored check is ignored. Email completion merges only the delivered reason into the latest state, preserving observations and recoveries that arrived during the send.

Unexpected compute exceptions retain a bounded diagnostic: error type, scrubbed message, and first function/line when available. Configured credentials, URLs, contact details, common response-body suffixes, and raw stacks are excluded. The diagnostic appears only in the existing private owner email, script properties, and execution log, never the public health feed. Details update without changing the incident's deduplication fingerprint. Logging remains best effort if properties or diagnostics themselves fail.

Computation recovery is recorded only after validated fresh output and its cache writes succeed. A current computation failure suppresses all recovery emails for that tick even if its failure could not be persisted.

Regression tests cover busy and throwing locks, property/cache quota errors, diagnostic-validator errors, SMS/push delivery under contention, subscriber-first ordering, email failures, concurrent observation and recovery writes, lease expiry after an uncertain final save, and diagnostic redaction. Tests use mocked services; no live SMS, email, or deployment is performed.

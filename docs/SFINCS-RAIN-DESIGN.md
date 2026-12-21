# Proposed SFINCS rainfall inputs

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

Design only. Keep the existing model as the control. Run the new inputs separately until the comparison is complete.

## Current operation

The coarse and three high-resolution cases use hourly HRRR rain in precip_2d.nc. Both live runners on experiment/live-sfincs initialize 45 hours before the selected HRRR cycle. Each prior hour uses the first forecast hour of its own cycle. The next 18 hours use the selected cycle. These times are relative to model cycle time. They can differ considerably from publication time. The river boundaries use National Water Model flows. High-resolution road results are sampled every 30 minutes. The experimental route display combines the resulting depth with separate radar rainfall estimates after simulation.

## Proposed operation

1. Use a single UTC cutoff. Only use inputs available by that time. Record scan time, receipt time, HRRR issue time, model start and publication time. Identify the exact version of each source.
2. Reconstruct rain up to the cutoff with NOAA MRMS precipitation estimates. Prefer quality-controlled gauge-corrected accumulations when available. Use recent radar rates for the remaining intervals. Check against Pima ALERT gauges. Never add gauges to radar totals or correct them twice. Fill gaps with HRRR and mark them.
3. Retain the entire storm grid beyond the watershed boundary. Track local motion in successive MRMS scans. Project rain rates onto the model grid in five-minute steps. Keep the full upstream rain paths, including storms moving toward the model from outside the domain. The current crossing totals alone cannot drive this calculation.
4. Start with radar where tracking is reliable. Reduce its weight as the lead time increases, reaching HRRR alone by 60 minutes in the first experiment. Blend rates with weights summing to one. Use HRRR earlier where coverage or motion is poor. Test alternate handoff times and storm decay against held-out storms. Preserve hourly precipitation totals when converting HRRR to smaller time steps.
5. Feed both runners through one precipitation writer. Verify time units, solver interpolation, coordinates, rainfall units and integrated totals with a known pulse. Keep National Water Model boundary flows for external catchments. Audit the drainage boundaries to avoid counting upstream runoff twice.
6. Trigger a short run on radar approaching the basin even when HRRR predicts no rain. Benchmark cold starts against validated saved hydraulic states. Recompute recent history after observation corrections. Test five-minute road depth output for the next two hours. Measure time from radar scan to published result. If a run arrives too late, retain the existing live forecast with its own time and keep the separate radar warning.
7. Evaluate baseline, corrected history only and corrected history plus forecast. Compare rain at withheld gauges, first road impact, peak depth, recession, missed closures and alerts on verified open roads. Score by storm and lead time. Match official closure and reopening records to the actual crossing. Do not infer safe passage from falling modeled water. Keep experimental results outside production. Avoid counting the same radar evidence twice in the risk score.

Start at Avra Valley Road and Brawley Wash. Include the August 2017 flooding and August 2021 closure. Check travel time and channel losses separately. Flooding from outside the model can still be missed when inlet flows are wrong. Unresolved bridge and culvert geometry also limits water-depth estimates.

# One-hour closure benchmark reservation

This split is fixed before training the expanded challenger. Dates are local Arizona issue dates. The base is FLOODplain 46f6bbce1905ee6b821881733271e4052e9870a4 with MRMS from 091b0c31aa62624c02bcf748858d8e1b118d3b2c.

- Development uses 2021 through 2024. Fit, calibrate and make feature decisions here. Keep years together. Fit any stacked estimate on out-of-fold predictions only.
- Comparison uses 2025-01-08 through 2026-10-07. Exclude the week on each side of this window from scoring. Evaluate the frozen challenger once against the app tree recipe, raw FLASH CREST and the previous experimental model. The old research used these years, so this is a replication on known seasons.
- Reserve 2026-10-15 onward from this entire build. Do not report model performance or tune on these storms. Earlier project versions saw late 2026. Keep July and August 2020 separate as a legacy label reserve. The original MRMS features are unavailable there, so those reports cannot by themselves validate this model.
- The first completely unseen forward benchmark starts after 2026-12-23. Preserve actual forecast issuance times and input availability. Do not count reconstructed predictions as live observations.

The primary target remains a county flood closure at an eligible barricade within 60 minutes. Use identical issue rows for each model. Compare average precision, Brier score and timely hits at equal volumes of 1,000, 5,000 and 10,000 warned point-days, with the latter primary. Also compare a deployable cutoff chosen on development data to match the tree baseline's out-of-fold warning volume. Include coverage, per-season results, route counts and block sensitivity. Do not use the retrospective budget threshold for live predictions.

Check practical latency by shifting the issuance clock to 15 minutes past the hour and using county posting timestamps. No historical SFINCS. No public rollout or promotional claim on recycled seasons. A future claim about the served routes needs evidence on those routes. Keep the independent rating and official closures unchanged.

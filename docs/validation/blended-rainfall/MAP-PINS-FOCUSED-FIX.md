# Focused numbered-pin fix

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](../../SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

Base: feddfd52eced9535931b0ce458a7b7b6a7460665. Worktree: H:/AI/Projects/FLOODplain-map-pins-fix. Branch: fix/map-numbered-pins. No push, deployment, solver run, new test workflow or test edits.

## Findings from the exact base

The original .pin.drop-pin markup (32 x 40 teardrop, white numbered glyph) and colored road stretches were present. The Map already used allRoutes for eligibility, but also expanded full route outlines, place labels, closure bounds and camera fitting. Those extra geography changes were not requested and are reverted. The base scoreAtFrame returned null when selected drawing/model samples were absent, even when a current live crossing score existed. There was no viewport/overlap culling in this 2D pin loop. The model-frame handler called drawMap, which clears the entire layer; that is incompatible with preserving popup interaction during targeted marker refresh.

## Focused changes

Both-region crossing eligibility is separate from selected-area route drawing. Existing route outlines, places, closure bounds and fit use the selected area as before. Routes scoring/filtering is untouched. No label or pin design is removed or replaced. Radar controls and the official closure score-5 fix remain unchanged.

Only existing pins and their short colored stretches refresh on move, zoom and model-frame events. The rest of the map layer is not cleared by these events. Pin display is culled by the current viewport and the actual 32 x 40 icon footprint plus 2 px shadow. Overlaps choose descending score, then stable crossing ID. Unknown ranks between watch and caution for decluttering and remains '?', never 1. No zoom threshold, bubble, cluster design or new control.

The existing route layer is restored explicitly during 2D Map synchronization when its Routes switch is on. It is not forced on when that switch is off. A valid current live crossing score is retained when a current live drawing has no associated model depth, and cannot be reduced by the current model score. The fallback applies only to the live context within 30 minutes of now (or while its drawing is loading), never a historical or future frame. Road/deck checks and existing model score thresholds remain unchanged.

## Verification and limits

JavaScript syntax checks and git diff whitespace check passed. Real configuration counts: Avra Valley 8 eligible crossing pins; Picture Rocks 16. These are source-data eligibility counts, NOT observed on-screen counts. At wide zoom/partial view fewer should be drawn due to viewport and footprint culling.

GUI remains blocked. Computer-use reports no browser providers. Native Chrome accessibility is readable, but clicking the existing FLOODplain tab failed with 'coordinate input geometry is unavailable'. Capture returned desktop wallpaper rather than Chrome. Raising Chrome then failed with 'failed to activate captured window'. Thus no usable app screenshot, observed visible per-area counts, zoom behavior or popup-close confirmation is claimed. No mock data or alternate UI automation was used. The reported CI popup failure was addressed by eliminating full-map redraw from frame/move/zoom events; that CI check has not been rerun here.

Parent correction: combined feddfd5 never went live because its existing smoke check failed. The parent reports 17c4c7a is still live. This patch is isolated for parent review and publication.

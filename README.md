# FLOODplain

> **Two angles:** [Scorecard (1–5 rating) and 1-hour predictor (percent chance of closure)](docs/SCORING.md) are two separate angles. The percent chance is not a score and does not predict the scorecard or its inputs.

**Simulated and modeled water is identified only by one dismissible acknowledgement and the wording already on screen.** SFINCS and the simulator stay where the map design puts them. See `docs/SIMULATED-CONTENT.md`.

A check of the roads between Avra Valley, AZ and I-10, either direction. It combines regional USGS stream gauges, county rain/stream observations, reported barricades and weather alerts to compare routes. Gauges are not located at every crossing; remote readings do not measure road-water depth. It's a hobby tool, not an official warning.

- `public/`: the static web app (no server). `logic.js` holds the route-rating rules and `config.js` the gauge-to-route mapping.
- `tools/`: rebuilds the route and crossing data from OpenStreetMap (via Overture Maps).
- Alerts: the app's Alerts screen gives you a free ntfy topic for the time and days you pick.
- `docs/SCOPE.md`: existing tools, legality, and limitations. `docs/PLAN.md`: what's next.
- `CHANGELOG.md`: what changed, newest first (the app's What's new page, built from `public/updates.js`).

## Run locally
```
npm test             # route-rating logic
npm run serve        # http://localhost:8080
```

## Rebuild routes
```
pip install -r tools/requirements.txt
B="-111.50 32.25 -110.98 32.56"; D=/tmp/ov; mkdir -p $D
python3 tools/fetch_overture.py 2026-10-21.0 transportation segment $B $D/segments.parquet
python3 tools/fetch_overture.py 2026-10-21.0 base water $B $D/water.parquet
python3 tools/build_routes.py $D && python3 tools/render_preview.py $D
```

## Publish free on GitHub Pages
Repo Settings → Pages → Source: **GitHub Actions**. Every push to `main` then deploys `public/`.

Data: road and water geometry © OpenStreetMap contributors (ODbL), via Overture Maps. Gauge data is from USGS and is provisional.

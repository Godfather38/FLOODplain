# Local UI pass

Base: 89ea1e849b5ed154b036b790f9389a8092f491bb. Local experiment only. No push, deployment, main merge, solver run, test harness or paid service.

Already present: Current / In 1 hour on road cards; live radar forecast feed; fresh future model-frame interpolation; stale/missing forecast rejection; no second radar contribution when the hydraulic forecast includes radar rainfall. These are reused. Experimental new local-motion output has not been published to the live feed by this UI change.

Added: one default-off Observed radar (latest) switch inside the existing layer picker. Real RainViewer past-radar tiles sit below model overlays and road indicators, with no pointer capture. Source credit and composite time are shown. Individual scan times vary; the composite timestamp is not claimed as an exact radar scan time. No slider, playback, separate view or product server. Stale/missing tiles are removed. Latest radar is hidden on saved scenarios, terrain detail and 3D, independent of model time. Existing layer defaults remain unchanged.

Official closures retain their current authoritative score; In 1 hour now says that no reopening forecast is available, instead of presenting an assumed future closure as a predicted score.

Map tab draws the complete existing route/crossing collection for both Avra Valley and Picture Rocks, regardless of area mode. Routes page still uses its existing selected-area collection and live calculations. Map crossing numbers use the selected model frame's existing road/deck comparisons and existing score thresholds; missing coverage/road elevation is unknown. Existing bridge deck samples are retained. No live score is substituted for missing historic model output. Scenario changes and frame changes refresh map markers. Map fit includes both regions.

Verification: JavaScript syntax checks and git diff whitespace check passed. The existing static preview returned HTTP 200 at http://127.0.0.1:8080/ and served observed-radar.js. The real RainViewer metadata and a real observed radar PNG tile returned HTTP 200. The returned frame path was an opaque identifier, which the implementation supports.

Blocked: computer-use reported No browser is available. Phone/desktop rendering, radar toggling, both-region visibility, mode switching and reading the card have NOT been visually verified. The preview URL is HTTP-verified only. No mock data was used.

Provider documentation: https://www.rainviewer.com/api/weather-maps-api.html and https://www.rainviewer.com/api/transition-faq.html. The client requests past radar only, Universal Blue, and provider zoom <=7 (Leaflet zoom 8 with 512px tiles and zoomOffset -1).

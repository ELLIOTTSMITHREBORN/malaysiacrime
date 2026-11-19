## Requested Change

Replace the retired Google Maps JavaScript API v2 and Google Code
`markermanager.js` scripts across `base.html`, `main/index.html`,
`crime/show.html`, `crime/create.html`, and `crime/update.html` with Leaflet
1.9 and configurable OpenStreetMap tiles, restoring interactive map pins and
serializing marker data safely with Django's `json_script`.

## Rationale

The shutdown of Google Maps v2 is the immediate cause of MalaysiaCrime's broken
report creation and editing workflow (`F01`), leaving map containers blank on
all four pages and leaving `id_lat`, `id_lng`, and `id_zoom` unpopulated. At the
same time, Stage 1 verification proved that `main/index.html:24-25` embeds
`headline` and `location` inside double-quoted JavaScript strings with HTML
escaping only (`F03c`): a naive replacement that hands those strings to Leaflet's
`bindPopup()` would immediately activate dormant stored XSS (`\x3cimg...`) and
newline `SyntaxError` crashes.

Related findings: F01, F03c, F07

## Maintenance Classification

adaptive / corrective

## Impact Analysis

Removing Google Maps v2 from `templates/base.html` directly affects all four map
templates (`index.html`, `show.html`, `create.html`, `update.html`) and removes
the global `<body onload="initialize()">` coupling (which previously caused
`ReferenceError` on `404.html` and comment pages, `F07`). As a critical security
ripple effect, replacing map popups on `main/index.html` switches on execution
of marker script code, requiring marker data to be emitted via `json_script` and
rendered using safe DOM node construction (`textContent`) rather than HTML string
concatenation.

| Location (file:line) | Impact Type (direct / ripple) | Reason | Verification Method |
|---|---|---|---|
| `templates/base.html:9-10,13` | direct | Remove dead Google Maps v2 key/script, dead `googlecode.com` `markermanager.js`, and `<body onload="initialize()">`; load Leaflet CSS/JS only on map pages via template blocks | Network tab inspection (0 requests to Google Maps / Google Code) |
| `templates/main/index.html:4-39` | direct + ripple | Replace `GMap2`/`GMarker`/`MarkerManager` loop and unsafe JS string interpolation (`F03c`) with `json_script` payload and DOM-safe Leaflet popup builder | Node/Playwright XSS check with `\x3cimg src=x onerror=alert(1)\x3e` and multi-line headlines |
| `templates/crime/show.html:5-18` | direct | Render read-only Leaflet map + marker centred at `(crime.lat, crime.lng)` and `crime.zoom` | Detail page render and Playwright check |
| `templates/crime/create.html:3-48,76` | direct | Initialise Leaflet map at `(3.0, 102.2)` zoom `9`; populate `id_lat`, `id_lng`, `id_zoom` on load, map click,marker drag, and zoom change | Playwright end-to-end report creation flow |
| `templates/crime/update.html:3-49` | direct | Initialise Leaflet map from current/bound coordinates and sync hidden `id_lat`, `id_lng`, `id_zoom` on pin move or zoom | Playwright end-to-end report update flow |
| `config/settings.py` | ripple | Expose `OSM_TILE_URL` and `OSM_TILE_ATTRIBUTION` settings to templates via context processor or view context | Template render check |

## Risks

- Restoring map popups without eliminating JS string concatenation would convert
  dormant Finding `F03c` into live stored XSS; block merge on browser XSS test
  verification (`AC7`).
- Public OpenStreetMap tile servers require attribution and light traffic; render
  attribution on every map and keep the tile URL configurable via environment
  variables.

## Acceptance Criteria

- [ ] `AC3`: Clicking the map on `/crime/create/` populates coordinates, submits cleanly, displays the marker on `/` and `/crime/show/<id>/`, and supports map updates on `/crime/update/<id>/`
- [ ] `AC7`: Headlines and locations containing `\x3cimg src=x onerror=alert(1)\x3e`, quotes, backslashes, and newlines render as inert text in Leaflet popups without `SyntaxError`
- [ ] `AC11`: Zero network requests to `maps.google.com` or `gmaps-utility-library.googlecode.com`; committed Google Maps API key removed

## Planning

- **Order / Dependencies:** Step 4 (depends on CR03; feeds into CR07 and E2E verification)
- **Estimated effort (hours):** 7.0
- **Target branch:** `adapt/leaflet-maps`

## Summary

CR04 (`adapt/leaflet-maps`) replaces the four retired Google Maps API v2 maps
with Leaflet 1.9.4 and OpenStreetMap tiles. All map coordinates and marker text
now pass to JavaScript through Django's `json_script`, closing the home-page
info-window injection (F03c). Create and update forms also display a short
location-picking hint alongside the hidden coordinate fields and show a visible
error when no point is selected.

Google shut down Maps API v2 and the committed 2009 key (`ABQIAAAA...`) no
longer loads, leaving every page calling `onload="initialize()"` against missing
globals. In addition, the 2009 home page concatenated `crime.headline` and
`crime.location` directly into a double-quoted JavaScript string; because
Django's HTML escaping leaves `\x3c` and `\x3e` intact, a headline such as
`\x3cimg src=x onerror=alert(1)\x3e` evaluated into live HTML inside the popup.

Closes #<!-- CR04 issue number -->

## Maintenance Type

- [x] Adaptive: an external API (Maps v2) was retired; the map library and tile source are replaced
- [x] Corrective: fixes F03c (stored XSS through the home-page map info window)
- [ ] Preventive
- [ ] Perfective
- [ ] Documentation / Project administration

## Impact analysis

### Method

1. **Starting impact set (SIS), before any edit.** I ran `grep` on the templates, static, app and test folders for the Maps v2 API (`GMap2`, `GLatLng`, `GEvent`, `GMarker`, `GOverlay`, `G_MAP_*`, `maps.google.com`, `markermanager`, `initialize(`, `GUnload`) and for the map element IDs (`map_index`, `map_show`, `map_create`, `map_update`). Then I added the template variables those scripts read. Result: **66 source lines in 7 files**. The `tests/test_views_forms.py` assertion on `GLatLng` only showed up through its `.pyc`, so I added it by hand (67 entries).
2. **Actual impact set (AIS), after the change.** Every existing file and line that had to change, from `git diff`, plus files that were checked but left unchanged.
3. Every AIS entry has a verification: a unit test, a black-box scenario, or the browser check.

### Impact Summary

Line numbers are **after** the change unless marked *(before)*.

| Location (file:line) | Impact Type | What changed | Verification |
|---|---|---|---|
| `templates/base.html:9` *(before)* | direct | Maps v2 `<script>` with the dead API key removed | `test_pages_load_leaflet_and_not_maps_v2` (no `maps.google.com`, `ABQIAAAA`) |
| `templates/base.html:10` *(before)* | direct | markermanager script from googlecode.com (shut down) removed | same test (`markermanager`) |
| `templates/base.html:13` *(before)* | direct | `<body onload="initialize()" onunload="GUnload()">` → `<body>`; scripts are started by `maps.js` | same test; BB07 now passes (404 page had `initialize()` undefined) |
| `templates/base.html:9` | direct | `leaflet.css` added (local, vendored) | `test_static_files_exist` |
| `templates/base.html:36-38` | direct | `{{ map_tiles\|json_script:"map-tiles" }}`, `leaflet.js`, `js/maps.js` at the end of `<body>` | `test_tile_server_comes_from_settings`, browser check C6 (no JS errors) |
| `templates/main/index.html:5-31` *(before)* | direct | inline `initialize()` with `GMap2`, `createMarker`/`bindInfoWindow` and `MarkerManager` removed | `test_pages_load_leaflet_and_not_maps_v2` |
| `templates/main/index.html:22-23` *(before)* | direct, **security (F03c)** | headline and location were placed inside a JS string literal → removed | `test_payload_is_not_inside_inline_javascript`, BB19, browser check C4 |
| `templates/main/index.html:9-10` | direct | `data-map="index"` on `#map_index`; `{{ map_markers\|json_script:"map-data" }}` | `test_index_markers_oldest_first` |
| `templates/crime/show.html:5-18` *(before)* | direct | inline `GMap2`/`GMarker` script removed | `test_pages_load_leaflet_and_not_maps_v2` |
| `templates/crime/show.html:18-19` | direct | `data-map="show"`; `{{ crime.map_point\|json_script:"map-data" }}` | `test_show_and_update_get_the_stored_point` |
| `templates/crime/create.html:3-48` *(before)* | direct | inline `GMap2` script and `CrimeMarker` `GOverlay` (marker fixed at the map centre, marker images from maps.google.com) removed | `test_pages_load_leaflet_and_not_maps_v2` |
| `templates/crime/create.html:27` | direct | `data-map="create"` on `#map_create` | browser check C2 |
| `templates/crime/create.html:31-32` | direct | map error kept; new hint "Click the map to mark where it happened." | `test_missing_hidden_fields_show_the_map_error`, `test_pages_explain_how_to_mark_the_location`, browser check C1 |
| `templates/crime/update.html:3-48` *(before)* | direct | inline Maps v2 script removed (same as create) | `test_pages_load_leaflet_and_not_maps_v2` |
| `templates/crime/update.html:27-28, 32-33` | direct | `data-map="update"`; stored point as `map-data`; hint | `test_show_and_update_get_the_stored_point`, browser check C3 |
| `static/js/maps.js` (new) | direct | one shared script for the 4 maps; popups built with `textContent` (`:53`, `:62`) and passed to `bindPopup` as a DOM node (`:79`); click or drag fills `id_lat`/`id_lng`/`id_zoom` (`:112-141`); scroll-wheel zoom off, as in 2009 (`:37`) | `test_maps_js_never_builds_html_strings`, browser checks C2-C5 |
| `static/vendor/leaflet-1.9.4/` (new) | direct | Leaflet 1.9.4 JS, CSS, marker images, licence; SRI hashes checked against the official release | `test_static_files_exist`; hashes in Evidence |
| `main/views.py:18, 22-44` | ripple | the marker data the template used to build is now built in the view (`map_markers`): oldest first as in 2009, plain text only, rows that cannot be drawn are skipped | `test_index_markers_oldest_first`, `test_non_finite_coordinates_do_not_break_the_page` |
| `crime/models.py:57` | ripple | `Crime.map_point()` returns `{lat,lng,zoom}`, or `None` for non-finite values (`json.dumps(inf)` writes `Infinity`, which `JSON.parse` rejects, so one such row would break every map) | `test_non_finite_coordinates_do_not_break_the_page` |
| `crime/context_processors.py` (new), `config/settings.py:105` | ripple | the existing `OSM_TILE_URL` / `OSM_TILE_ATTRIBUTION` settings are passed to every page | `test_tile_server_comes_from_settings` |
| `tests/test_views_forms.py:172` | ripple (test) | the `GLatLng(3.1, 101.1)` assertion is replaced; see Behavioural Changes 2 | the test itself |
| `tests/test_views_forms.py:263` | ripple (test), **missed by the SIS** | the test expected `// 2 comments` twice (list and inline popup string); the popup text is now built in the browser, so it is checked through `map_markers` | the test itself |
| `static/stylesheets/base.css:29, 53, 68, 93` | checked, unchanged | the map sizes depend on the IDs `#map_*`; the IDs are kept, so no CSS change | screenshots of the browser check (maps render at the 2009 sizes) |
| `tests/blackbox/run_blackbox.py:209-212` (BB07), BB19 | checked, unchanged | the scenarios already describe the target behaviour; they now pass | black-box run (Evidence) |
| `templates/base.html:40-48` (Google Analytics) | in SIS, **out of scope** | matched `google`, but it is not a map; left for CR07 | none |

### SIS vs AIS

| | Lines | Files (existing) |
|---|---|---|
| SIS (estimate before the change) | 67 | 8 |
| Changed, and in the SIS | 57 | 6 |
| In the SIS, unchanged | 10: `base.css` ×4 and BB07 ×2 (checked dependencies), GA ×2 (CR07), `show.html:26` and `index.html:51` (the `location` field outside the map) | 2 (`base.css`, `run_blackbox.py`) |
| Changed, **not** in the SIS | `tests/test_views_forms.py:263`, plus the new data path | 3 (`main/views.py`, `crime/models.py`, `config/settings.py`) |
| **Precision** (SIS entries that changed) | 57 / 67 = **85%** | 6 / 8 = **75%** |
| **Recall** (changes the SIS predicted) | n/a (new lines) | 6 / 9 = **67%** |

Notes on what the initial SIS missed:
- **New data-producer layer (`main/views.py`, `crime/models.py`, `config/settings.py`):** grepping for old `GMap2` symbols finds every call site being removed, but obviously won't point to the new Python side needed to feed `json_script`. In hindsight, an SIS should be seeded from both the removed symbols and the target data flow.
- **`tests/test_views_forms.py:263`:** this test asserted the rendered string `// 2 comments` twice (list + old inline JS popup), without mentioning any Google Maps symbol. Checking tests for rendered output strings of the removed block would have caught it upfront.
- **Non-finite legacy coordinates:** caught while sanity-checking `json_script`. Python's `json.dumps(float('inf'))` cheerfully writes bare `Infinity`, which breaks `JSON.parse` across the whole page. Even though Django's form rejects `inf`/`nan`, legacy rows in SQLite weren't validated, so `Crime.map_point()` drops non-finite entries before serialization.

## Evidence

- **Unit tests:** `python manage.py test tests` gives **51/51 OK**. That is 39 earlier tests (2 updated as ripples) plus 12 new tests in `tests/test_leaflet_maps.py`. `makemigrations --check` reports no changes.
- **Black-box (modern, DEBUG off, `runserver --insecure`):** **22/25** (before CR04: 20/25).
  - BB07 FAIL → PASS (no `initialize()` on the 404 page).
  - BB19 FAIL → PASS (marker text serialised safely).
  - Still failing, all owned by later CRs: BB17 (CR08 coordinate and date bounds), BB20 and BB25 (CR06 Markdown).
- **Real browser** (`scripts/verify/leaflet_browser_check.py`, Playwright and Chromium): **6/6**.

  | Check | Result |
  |---|---|
  | C1 submit without a map click | stays on `/crime/create/` with "Please mark the location of the crime on the map." |
  | C2 click the map, fill the form, submit | `id_lat`/`id_lng` empty before the click; after it `3.000642`/`102.200317`, zoom 9; **302 → `/crime/show/<id>/`** |
  | C3 update page | the marker starts at the stored point; a click moves it; the update is saved |
  | C4 headline and location = `\x3cimg src=x onerror=alert(1)\x3e`, every one of the 17 home-page popups opened | payload text visible in the popup, **0 dialogs, 0 `<img>` in popups** |
  | C5 control: the same text through a 2009-style HTML-string popup | **dialog fired** (`alert(1)`), so C4 tested a live payload |
  | C6 JavaScript errors on all pages visited | none |

- **Leaflet integrity:** `leaflet.js` `sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=`, `leaflet.css` `sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=`. Both match the published 1.9.4 values.

## Behavioural Changes

- [ ] None
- [x] Intended changes, documented here:
  1. **Picking a location.** In 2009 the marker was fixed at the map centre: you panned the map under it, and the hidden fields were pre-filled with the default centre (3.0, 102.2), so a report submitted without touching the map landed there without anyone noticing. Now you click the map (or drag the marker). On the create page the fields start empty, so a report without a location gets the visible map error (C1) instead of a made-up position.
  2. **After a failed update** (for example a wrong password), 2009 reset the hidden fields to the stored point and lost the new position. Now the position the user picked is kept. `maps.js` reads the hidden fields first and falls back to the stored point in `map-data`. Test: `test_failed_update_keeps_both_locations_in_page`.
  3. **Popups** show the same text as before (headline link, "… ago at **location**", comment count), but as text. Headlines containing HTML or `\x..` escapes are shown literally.
  4. Map tiles come from OpenStreetMap (`OSM_TILE_URL`, configurable) instead of Google.

## Follow-ups (not in this PR)

- **CR07:** a Content-Security-Policy must allow the tile host in `img-src`. Leaflet is served locally, so `script-src 'self'` is enough. The GA snippet (`base.html:40-48`) uses `document.write` and an old tracker; that is CR07's to remove.
- **CR08:** latitude/longitude/zoom bounds (BB17). `maps.js` already ignores out-of-range points, but the server still accepts them.
- The default `OSM_TILE_URL` uses the `{s}.` subdomains, which OpenStreetMap no longer recommends. `https://tile.openstreetmap.org/{z}/{x}/{y}.png` is preferred, and a real deployment should follow the OSM tile usage policy or use its own tile provider.

## Pre-Merge Checklist

- [x] Branch follows the naming convention (`adapt/leaflet-maps`)
- [ ] Linked to an issue with the corresponding maintenance label applied
- [x] Automated tests added or updated
- [x] Black-box suite run on the modern target (22/25; the 3 failures are owned by CR06 and CR08)
- [x] No credentials, API keys, or local `settings.py` files included (the 2009 Maps key is *removed*)
- [ ] Documentation and README updated where setup or behaviour changed
- [x] Diff reviewed and temporary debug code removed

## AI Assistance

- [ ] No AI assistance used
- [x] AI assistance used (logged in `docs/ai-log.md`, entry #4): used to draft the initial `static/js/maps.js` structure and Playwright browser check; SIS/AIS verification, diff review, and browser runs were executed and confirmed against the repository.

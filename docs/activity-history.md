# Activity history

## 2026-12-06 — `civic` block and INS GDP in `data/pulse.json`

Package F collector in `tools/build_pulse.py`. New top-level key `civic` (after `press`): three figure groups (leginoi, Companiile de stat, Civia; all CC BY 4.0; extra keys `licence`, `attribution`, and `version` for leginoi) and up to 5 `findings` from the RSS feeds of România Transparentă and Funky Citizens (at most 2 per project, newest first). Each group is isolated: a failed group keeps its previous figures with the older `fetched_at`; a group over 14 days old is dropped; both feeds failing keeps the old list. `--no-civic` skips all of it. Leginoi fetches the 1.46 MB CSV only when `generat` changes. Today: 841 initiatives, 113 laws, 254 blocked in 2026. File 31.1 KB.

- INS+ query item: `CON111B` (GDP, filter `{"CATEGORY":["PIB"]}`, group_by `["TIME_PERIOD"]`) is appended to `ins.items` with `"origin": "query"`. The dataset unit is million lei, so the value is 1,929,930.0 mil. lei for 2025 (the API value, not converted). A failed query keeps the previous query items.
- Population (`POP105A`) is not added. With filters AGE/SEX/RESIDENCE = Total and REF_AREA = TOTAL the API answers `unavailable: true`: AGE has 103 values and none is "Total". I spent my 8-request budget finding this. Backlog item added.
- Update: population is now added from `POP105A_judete_grupe` (county sum computed by INS+: outcome `valid_total`, 2026 = 19,041,322, 2025 = 19,043,151, change -0.01%). The spark starts in 2022 because of the census base change. The GDP item has no note: the API gives no provisional marker.
- Catalogue slugs, kinds and icons were checked against `awesome-civetch/site/data.json` and `site/img/icon/`: all five exist; Funky Citizens is kind `organizatie`, the others `proiect`. The table is hard-coded in the script.
- The owner-wait integrations (transparenta.eu, mariuscomper.uk, sondajeromania.ro, lipseste.ro, monitorsafe, monitorul.ai, romaniatransparenta.eu counts, monitorenergie.ro) are in the backlog, not built.

## 2026-12-06 — PressPay headlines and `ins.updated` in `data/pulse.json`

Package A of the gov2.ro dashboard brief. `ins.updated`: first 8 items of `recently_updated` (ro name, en name matched by code, date), from the same two INS requests. New key `press` (after `ins`): at most 12 items from `https://presspay.ro/feed/`, order top, trending, recent; one request per run; `--no-press` skips it. A failed request, fewer than 3 items or an empty title or publication keeps the old block (or `null`). File: 25.2 KB, 71 points.

- Markup (`html.parser`): the page is server-rendered HTML. Items are `<a href="https://presspay.ro/afpl/...">`. Section = last header text seen: "Top Trending" (inside the top `<a>`), "Trending", "Cele mai recente", "Feed" (both last ones map to `recent`). Title = first text of the `<a>`. Publication = the text "de la X" inside the `<a>`, or in the line right after it (Trending items). Anchors with no text (partner logo strip, 3 links) are skipped.
- Item links point to a PressPay redirect page (`presspay.ro/afpl/<token>`), not to the publisher. I kept them as given.
- The top item title carries the suffix " • Rise Project" in the source. Kept as is.
- Page today: 1 top, 5 trending, 21 recent; the 12-item cap keeps 1, 5 and 6.
- Size target is now 80 KB (was 60 KB).

## 2026-12-06 — INS headline statistics in `data/pulse.json`

`tools/build_pulse.py` now fetches `https://api-ins.gov2.ro/api/corpus/summary` (ro and en, 20 s timeout, no retry) and writes a compact copy as the top-level key `ins` (schema stays 1). Result: 12 items, file 18.4 KB with 71 history points. `--no-ins` skips the fetch. A failed fetch keeps the `ins` block of the existing file (also in `--backfill`); with no existing block, `ins` is `null`; exit stays 0.

- Decided: the digest carries a copy, because the INS+ API sends no CORS header, so the browser on gov2.ro cannot read it. Cost of the alternative: a CORS change and a deploy in another project (`tempo-ins-dump`).
- The `en` text is matched to the `ro` item by position; a mismatch of `code` or `period` falls back to the `ro` text (never seen).
- `theme` comes from the parent headline group. `change` is null when the API status is not `ok` (0 of 12 now).
- Tested offline: unresolvable host keeps the old block; no old file gives `ins: null`.

## 2026-12-06 — Pulse: history from git on every run, air tile on

**Done**
- `scheduled.yml`: the pulse step now runs `git fetch --shallow-since="32 days ago" origin main`, then `build_pulse.py --backfill 31`. If the fetch or the rebuild fails, it runs the default mode (append one point to the existing file).
- `AIR_COLORS` in `tools/build_pulse.py` holds the InfoAer legend that the scraper repair verified from the site stylesheet. The `aer_bucuresti` tile is on: 67 sensors, 31 "Rău", 15 "Foarte rău" at this reading.

**Decided**
- The git history is the source of the pulse history (owner's direction). The first design appended one point per run to `pulse.json`, because the CI checkout is shallow. That design keeps every hole: on the first day, one bug nulled 6 points and one test wiped 4 rate deltas, and both needed a manual rebuild. A rebuild on every run repairs such holes by itself and applies a fixed bug to all 31 days.
- Cost of the rebuild: measured on a depth-1 clone of this repository: the fetch brings 80 commits and `.git` grows to 58 MB; the rebuild takes 11 s and gives 75 points. Cost of the alternative (append only): no fetch, under 0.1 s, but holes stay.
- The append mode stays as the fallback, so a failed fetch does not shrink the history to one point.
- The air tile counts sensors by pin colour, not by the new `Clasa` column: the colour exists in every past commit, so the same code reads the history.

**Not checked**
- The fetch on a GitHub runner (measured on a local `file://` clone only). The first scheduled run after the push shows it in the "Pulse digest" row.

## 2026-12-06 — Scraper repair: silent failures found and fixed

Started from the truth: the log of scheduled run 47613873214 and the last commit date of each data file. Every step has `continue-on-error`, and most scripts printed an error and exited 0, so the run summary said `success`.

| Script | Symptom | Root cause | Action |
|---|---|---|---|
| `interventii-urs.py` | frozen since 2026-06-06; CI: "No tables found", exit 0 | Server (LiteSpeed) sends brotli when asked (`Accept-Encoding: br`); CI has no brotli package, so `response.text` was bytes noise. Works locally because the dev venv has `brotli`. | Dropped `br` from the header; exit 1 on failure; refuse to write fewer than half the saved rows (list is cumulative). 3957 rows now vs 3013. |
| `stare-partii-bv.py` | CI traceback `RemoteDisconnected` | `starepartii.brasovcity.ro` drops all connections (also from RO) | Rewritten for `www.brasovcity.ro/vino-la-ski/starea-partiilor-si-a-instalatiilor`. Same 3 files, same columns. |
| `instalatii-partie-bv.py` | Stare/Program empty, exit 0 | discoverpoiana.ro `/ro/instalatii` became an index page (Nov 2025) | Reads `/ro/instalatii-brasov` and `/ro/instalatii-poiana-brasov`. 11 installations. |
| `deer-incidente.py`, `deer-intreruperi.py` | stale since 2025-02 / 2023-09, not in workflow | `intreruperi.edmn.ro` no longer in DNS | Rewritten for the JSON API `outages.distributie-energie.ro/api/{incidents/Z/0, scheduled/Z/0/15}`, zones MN, TS, TN. Same columns. Added to the workflow. |
| `iasi-calitate-aer.py` | frozen since 2026-10-21; CI "status code 500", exit 0 | Portal down: 500 `DatabaseConnectionException` on every page | Exit 1 with the server message; never writes empty data. Kept in the workflow. |
| `enel-intreruperi.py` | frozen since 2026-03-27; CI "504", exit 0 | Enel ArcGIS layer gone; e-distributie.com now redirects to unrelated sites | Dead. Exit 1 added; removed from workflow and run-all-scrapers.sh. |
| `pmb-avarii.py` | `[]` since 2026-12-04 | Not a bug: the official map, same layer, is empty too | Exit 1 on HTTP/response errors only; removed a stale hardcoded session cookie. |
| `infoaer-bucuresti.py` | works, no values | — | Added `Clasa`, `Calificativ` (from pin colour) and `PM25`, `PM10`, `NO2`, `Masurat_la` (one popup GET per sensor, 0.3 s apart). |
| aerlive (2 scripts) | inactive | Old API 404; new API needs a key from the page source | Not fixed; waits for owner. |

Measured (2026-12-06, RO IP): urs page 3.3 MB, 4016 `<tr>`, 3957 records parsed; normalised 4310 rows (was 3237). DEER incidents MN 2 / TS 0 / TN 0; planned 15 days MN 98 / TS 160 / TN 35 = 293. BV slopes 4 + 6, 11 lifts, page date 25.11.2026. Poiana 1 + 10 installations. infoaer classes over 67 sensors: 1:9, 2:9, 3:2, 4:35, 5:10, 6:2; 5-popup test run 10 s.

- **Decided: workflow stays green; a new `Flag failed scrapers` step lists failed steps** (from `toJSON(steps)` via `jq`) as a warning annotation and in the run summary. Alternative was to fail the run: that would email the owner 4 times a day while Iași is down, and alert fatigue would make failures silent again.
- **Decided: PMB avarii writes an empty list** although the general rule is "never overwrite with empty". The response is a valid FeatureCollection with `totalFeatures: 0`, and the official map shows the same. Keeping the old list would show finished avarii as current.
- **Decided: Iași stays in the workflow** and fails visibly; the portal may come back. Enel is removed: its host is gone, not down.
- **Decided: Data actualizării in the BV slope files keeps `DD.MM.YYYY`**; the new page has a time too, dropped for format stability. `Stare` keeps the new source text (`Închisă`, before `Impracticabila`).
- **Decided: infoaer popups run for all sensors in CI** (about 67 GETs per run, sleep 0.3 s): this is the same request the map makes on a click. `INFOAER_MAX_POPUPS=N` limits it for tests. If more than half fail, the script exits 1 without writing.
- `sumal.yml`: every weekly run since at least 2026-10-12 is cancelled at 120 min, with no log output. Added `PYTHONUNBUFFERED=1`; the cause is not investigated (backlog).
- Wrong turn: the Enel page in Chrome redirected to an unrelated site. I stopped there and did not interact with it.
- Not checked: any repaired scraper from a non-RO IP (CI runs on GitHub). Evidence for low risk: `sesizari.brasovcity.ro`, `discoverpoiana.ro`, `infoaer.pmb.ro`, `interventiiurs.mmap.ro` and `hip.pmb.ro` already answer CI. Unknown: `www.brasovcity.ro`, `outages.distributie-energie.ro`. The first scheduled run after the push shows it.
- Test runs wrote only to the scratch dir; no repo data file changed. No commit, no push, `prometeu.db` not rebuilt.

## 2026-12-06 — `data/pulse.json` digest for gov2.ro

Added `tools/build_pulse.py` (stdlib only) and a `continue-on-error` step in `scheduled.yml`. It writes `data/pulse.json`: five tiles (frontiera, drumuri, curs, termoficare, aer_bucuresti) and a history of at most 124 points. Default run reads `data/` from disk. `--backfill N` rebuilds history from `git show` per data commit; the same tile code runs on both readers. Seeded with `--backfill 30`: 71 commits touched the sources, 72 points with the final run, 7.9 KB, 7 s.

- `categorie` in `situatia-drumurilor-points.csv`: 4 = circulație întreruptă, 5 = îngreunată, 6 = lucrări (confirmed by the point names in the CSV). Counts now: 1 / 33 / 8.
- `aer_bucuresti` is `null`. The six class names were read from infoaer.pmb.ro, but the colour of each class sits in the site CSS, which I did not fetch (request limit). I did not guess the mapping. Backlog item added.
- `curs` delta: value minus the previous different value, kept in the previous `pulse.json` tile (all six currencies, not only EUR and USD).
- `build-db.sh` lists CSV files by name or glob (`data/andnet/csv/*.csv`, etc.). It never reads `data/pulse.json`.
- Wrong turn (corrected): I first wrote that temperature history was `null` for 6 early points because the ANDNET temperature file did not exist. False. The nulls were at indexes 1, 4, 5, 7, 23 and 67. `andnet-tables.py` writes every section-8 sub-table to the same `meteo.csv`, so about 18% of commits hold a visibility table. `r["Precipitatii"]` raised KeyError and the whole `drumuri` tile became `null`. Fix: precipitation is optional (`precip: []`, `snow_counties: null`), the road counts are optional, and the tile is `null` only when `temperatura.csv` fails. After the fix the six points hold real values (index 1: median 3, min -7, restricted 34).
- Also fixed after review: `precip` is one row per county (snow first, then alphabetical, max 12); EUR/USD `delta` falls back to the history when the previous tile is missing; a malformed or wrong-schema old `pulse.json` makes a fresh start; paths resolve from the script location; `FRONT_RENAMES` removed (all 2995 historic headers of the frontier file already use the current names).
- Every scheduled run now commits, because `generated_at` always changes (about 8 KB, 4 times a day). Accepted.
- ANDNET place names are title-cased without diacritics (the source has none), for example `Bacau (BC)`.
- Not done: no commit, no push, `data/prometeu.db` not rebuilt.

## 2026-09-08 — Fix curs-valutar scraper (issue #14): namespace + WAF block, cursbnr.ro fallback

Two separate failures on `curs-valutar.py`:

1. **Issue #14** — since ~2026-07-31 BNR changed the feed namespace from
   `http://www.bnr.ro/xsd` to `https://www.bnr.ro/xsd`, so the hardcoded `ns` map
   matched nothing → `AttributeError`.
2. **WAF block** — since ~2026-09-07 the scheduled GitHub Action fails with
   `ParseError: syntax error: line 1, column 0`. BNR's F5/BIG-IP WAF now
   302-redirects *every* bnr.ro request (XML feed and HTML pages) from non-RO /
   datacenter IPs — GitHub runners included — to the homepage. Reproduced from
   the dev box: browser UA, full header set, cookie-warmed sessions, and even
   full Chrome TLS impersonation (`curl_cffi`) all still get redirected, so it's
   IP/ASN-based, not fingerprint-based. No free RO proxy available.

**Fix** — rewrote the script with two sources and automatic fallback:

- **Primary:** BNR official XML feed. Now parsed namespace-agnostically
  (`.//{*}Cube`, `{*}Rate`, Python ≥ 3.8); every lookup guarded. Honours
  `BNR_PROXY` (RO-egress proxy) for the direct feed.
- **Fallback:** scrape `https://www.cursbnr.ro/`, which republishes the same BNR
  rates and is *not* geoblocked. Parses `table.table-lg`; maps cursbnr's
  `100JPY`/`100HUF`/… labels back to the bare code BNR uses (value already
  per-100, matching the existing CSV). All 37 currencies incl. XAU/XDR/RUB/MDL
  present — no loss vs. the official feed.
- Source selection: auto (try BNR, fall back to mirror) by default;
  `CURS_SOURCE=bnr` or `=mirror` to force one. `scheduled.yml`'s step now sets
  `CURS_SOURCE=mirror` so CI skips the doomed direct attempt.
- Output sorted alphabetically by currency (matches BNR's original ordering) so
  switching sources causes no diff churn and daily diffs stay minimal.
- Fails with a one-line stderr message + `exit 1` (never a traceback); CSV only
  rewritten on success.
- `DEBUG=1` for verbose progress on stderr.

Verified all three modes locally: auto (BNR blocked here → mirror, 37 rates),
`CURS_SOURCE=bnr` (clean exit 1, CSV untouched), `CURS_SOURCE=mirror`. Diff vs.
the committed (stale, ~2026-07-30) CSV is value-only, same rows, same order.
Namespace parsing verified against fixtures for both old and new namespace URIs.
CSV format (`Currency,Rate`) unchanged.

## 2026-04-26 — DEER slider on intreruperi-energie

Added `energie_deer_slider(con, days=90)` query and DEER section to `intreruperi_energie.py`. DEER has 440 distinct days of history via `_commit` FK (no `_version` table — each row is tied to the commit that scraped it). Slider navigates last 90 days; hero (total, județe, fără dată finalizare) and top-județe bar chart update on each step. Enel section unchanged (still snapshot-only, 1 commit in DB).

## 2026-04-25 — v1.2 Time sliders + individual-points bear map

### What landed

- **Shared slider component** — `sitegen/charts.py::time_slider(page_id)` emits a namespaced HTML slider (‹/›/▶ + range + date label). CSS in `docs/assets/app.css`: `.time-slider-wrap` is `position: sticky; top: 0; z-index: 1000` so it floats at the viewport top while scrolling. Box-shadow separates it visually from the content below.

- **Chart.js `expose` param** — `_inline(cid, cfg, expose=True)` stores the Chart instance in `window._charts[cid]` for external updates. Threaded through `doughnut_chart`, `bar_chart`, `line_chart`.

- **New slider queries** in `sitegen/queries.py`:
  - `trafic_map_slider(con, days=60)` — bulk point-in-time reconstruction; indexed format `{dates, cx:[{n,lat,lng}], snaps:[[cx_idx,wait_min,status_int]]}`. 0.28 s, 29 KB.
  - `cmteb_slider(con, days=90)` — sparse encoding (only non-functionale nodes in each snap dict). 0.06 s, 93 KB.
  - `aer_buc_slider(con, days=60)` — per-station `[pm25, pm10]` per day. 0.09 s, 96 KB.

- **trafic-frontiere** — slider drives hero stats (avg wait, longest, red count), status doughnut, and Leaflet crossing markers (color + radius). Markers stored in `window._trafic_markers[ci]`.

- **cmteb** — slider drives hero stats (pct funcționale, deficiente, avarii count), status doughnut, and Leaflet node markers. Hero rebuilt from nodes + last_snap instead of `cmteb_summary` query.

- **calitate-aer** — București section fully slider-driven (hero stats, sensor map, top-10 bar chart with live re-ranking by PM2.5). Iași section remains static (no version table). Sensor markers stored in `window._aer_buc_markers[i]`.

- **interventii-urs** — individual-points Leaflet map below choropleth. All 2153 events with GPS coords, colored by event type, radius fixed at 5px. Year-filter buttons (Toți/2021–2025); undated events always hidden when a year filter is active. Markers in `L.layerGroup()` per year + undated group.

- New query `urs_events_with_coords(con)` in `sitegen/queries.py`.

### Non-obvious decisions

- Bulk PIT reconstruction: single SQL query fetches all versions across all days, then Python-side `_lookup()` bisects by `_version` for each day. Avoids 60+ round trips (was 3.9 s / 706 KB → 0.28 s / 29 KB for trafic).
- Slider is `position: sticky` not `position: fixed` — it stays in normal flow until scrolled past, then locks at top. No JS needed for scroll detection.
- CMTEB hero is now computed from slider nodes + last_snap rather than from the live `cmteb_summary` query — ensures hero and slider start in sync.
- Bear points JSON (~387 KB) is inline in the page — acceptable for a static site, gzip brings it to ~120 KB.

## 2026-04-25 — v1.1 Trends over time + county choropleth

### What landed

- **New trend queries** in `sitegen/queries.py`:
  - `trafic_daily_avg(con, days)` — daily avg wait minutes from `trafic_frontiere_version`
  - `trafic_hour_dow_heatmap(con)` — 7×24 avg wait matrix (DOW × hour), all available data
  - `cmteb_status_over_time(con, days)` — per-day count per status from `cmteb_version`, pivoted
  - `aer_bucuresti_trend(con, days)` — daily avg PM2.5 from `aerlive_bucuresti_version`
  - All use namespace-specific `max(commit_at)` as reference instead of `'now'` so queries return data regardless of DB staleness.

- **trafic-frontiere** — new "Tendințe" section: 60-day daily avg wait line chart + hour×DOW heatmap SVG (reuses existing `heatmap_svg()` helper).

- **cmteb** — fixed bug: status keys were `nefunctionale`/`remediere` but DB uses `avarii`/`deficiente`. Corrected `STATUS_COLOR`, `STATUS_LABEL`, and `_hero()`. Added 90-day status-over-time stacked bar chart.

- **calitate-aer** — added Bucharest PM2.5 60-day trend line chart in a new "Tendințe" section. Iași skipped (no `calitate_aer_iasi_version` table).

- **interventii-urs** — added county choropleth Leaflet map (`romania-counties.geojson` loaded via `fetch()`). Diacritic normalization done in both Python (for the JSON lookup dict) and JS (`charCodeAt` range 768–879 filter, avoids regex escape issues in f-strings). Opacity scaled by `sqrt(n/max)`.

- **intreruperi-energie** — snapshot-only disclaimer added to page header.

### Non-obvious decisions

- Queries use `SELECT date(max(c2.commit_at), '-N day') FROM commits WHERE c2.id IN (SELECT _commit FROM <ns>_version)` — per-namespace reference date. Global `max(commits.commit_at)` would have been 2026-03-27 (interventii_urs), leaving CMTEB (2023-11) and aerlive_bucuresti (2025-10) with empty results.
- JS diacritic stripping uses `charCodeAt` range check (U+0300–U+036F) instead of a regex — avoids `\d` / `{N}` escape conflicts inside Python f-strings.
- CMTEB status bug was discovered during this work; corrected as a side effect.

## 2026-04-23 — Stand up Prometeu static site (v1)

Built the first version of the Prometeu dashboards from scratch. Sibling design to Monitorul Prețurilor, distinguished by a deep-teal accent (`#1e5b6b`).

### What landed

- **Design system.** Ported Monitorul Prețurilor's `app.css` (Fraunces + IBM Plex Sans + IBM Plex Mono, paper/ink palette) with the teal accent swapped into slot 1 of the chart palette. Added page-level hooks (`.hero`, `.tool-grid`, `.page-head`, `.stat-value`, `.tbl`, `.prose`, `.grid-2`) to the bottom of `docs/assets/app.css`. `docs/assets/charts.js` sets Chart.js defaults to match (paper/ink tooltips, no animation, bottom legend).
- **Generator.** Static, dep-free, f-string templates. Entry point: `generate_site.py` (`--page <slug>` for fast iteration). Reads `data/prometeu.db`, writes `docs/<slug>.html`. Shared shell in `sitegen/templates.py`, Chart.js/Leaflet/heatmap helpers in `sitegen/charts.py`, analytical queries in `sitegen/queries.py`.
- **All 9 pages live with real data, not stubs:**
  - `index.html` — portal with 6 dataset cards.
  - `interventii-urs.html` — 6-stat hero, type doughnut, top-10 județe stacked bar (by event type), multi-year seasonal line, recent-events table.
  - `trafic-frontiere.html` — 4-stat hero, Leaflet map sized by wait/coloured by status, status doughnut, worst-week leaderboard (empty on stale DB — acknowledged).
  - `andnet.html` — 4-stat hero, top-DN-by-events bar, top-causes bar, recent-events table.
  - `cmteb.html` — 4-stat hero, Leaflet dot map coloured by status, status doughnut, flakiest-nodes bar (by transition count).
  - `intreruperi-energie.html` — 3-stat hero, Leaflet cluster sized by customers, top-județe bar, cause doughnut (current DB has 8 rows — genuinely snapshot-only).
  - `calitate-aer.html` — Iași + București sections, both with hero stats, Leaflet sensor map coloured by PM2.5, worst-sensor bar.
  - `despre.html`, `date-deschise.html` — static prose pages.
- **Dev server** running on `http://localhost:8787/` (Python `http.server`).

### Non-obvious decisions

- **Package name `sitegen/`, not `site/`.** Python stdlib has a `site` module that's auto-imported at interpreter startup; a local `site/` package shadows it and breaks imports (`ImportError: cannot import name 'dbutil' from 'site'`). Renamed after hitting this. Recorded in `CLAUDE.md`.
- **Chart.js can't parse `var(--foo)`** — all CSS-variable colours pass through a runtime walker (`sitegen/charts.py::_inline`) that resolves them via `getComputedStyle` before instantiating the chart. Keeps design tokens as the single source of truth.
- **Bear seasonal chart uses row-level `data` column** (≈14% populated) rather than commit history, because all 2 987 rows arrived in a single commit (bulk git-history load). The seasonal shape is real and striking despite the sparsity.
- **Trend charts were left out of v1 on purpose.** v1 targeted "legible snapshots fast"; v1.1 will add time-series across 10 of 13 trend-capable namespaces. See `docs/BACKLOG.md` and `~/.claude/plans/let-s-build-a-elegant-wilkes.md` (v1.1 section).
- **Local DB is from 2026-03-27** — three weeks stale. Several 7-day trend queries look empty until `bash build-db.sh` is re-run. Acknowledged in BACKLOG.

### Key files

- `generate_site.py` — orchestrator CLI.
- `sitegen/templates.py`, `sitegen/charts.py`, `sitegen/queries.py`, `sitegen/dbutil.py`.
- `sitegen/pages/{index,interventii_urs,trafic_frontiere,andnet,cmteb,intreruperi_energie,calitate_aer,despre,date_deschise,_stub}.py`.
- `docs/assets/app.css`, `docs/assets/charts.js`.
- `docs/*.html` (9 generated pages).
- `CLAUDE.md` (site generator + DB schema + env quirks sections).

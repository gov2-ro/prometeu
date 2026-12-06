# Brief: `data/pulse.json`, a small digest for gov2.ro

Date: 2026-12-06. Author: Fable (design). Builder: Sonnet. Reviewer: Opus.

## Goal

The gov2.ro home page will show a live strip "Acum, în România" and a page `/azi/`.
Both read one small JSON file from this repository:
`https://raw.githubusercontent.com/gov2-ro/prometeu/main/data/pulse.json`
(GitHub serves it with `Access-Control-Allow-Origin: *` and `max-age=300`).

Build the script that writes this file, and add it to the scheduled workflow.

## Scope

Work only in `/Users/pax/devbox/gov2/prometeu`. Do not edit `../gov2.ro` (an Opus agent builds the front end at the same time, against the contract below).
Do not commit, do not push. Leave the changes in the working tree.
Activate the venv before Python: `source ~/devbox/envs/240826/bin/activate`. Use the stdlib only.

## Deliverables

1. `tools/build_pulse.py`
   - Default run: read the current files in `data/`, read the existing `data/pulse.json` (when present), append one history point, trim, write `data/pulse.json`.
   - `--backfill DAYS`: rebuild the history from the git history (`git log` + `git show <commit>:<path>`), one point per data commit, for the last DAYS days. Use it once to seed 30 days. CI has a shallow clone, so the default run must not need git.
   - `--debug` (or `DEBUG=1`, as `curs-valutar.py` does): verbose log on stderr.
   - One tile fails (file missing, columns changed): log it, set that tile to `null`, keep the other tiles, keep the previous history values as `null` for that point. Exit 0. Exit 1 only when no tile can be built; then do not rewrite the file.
   - Write compact but stable JSON (sorted keys or fixed order, `ensure_ascii=False`), so the diffs stay small. Target size: under 40 KB.
   - Do not append a history point when the newest point is less than 60 minutes old (replace it instead). This keeps manual reruns from adding duplicates.
2. `.github/workflows/scheduled.yml`: one step `python tools/build_pulse.py` (`continue-on-error: true`, with an `id` and a line in the summary table) after the last scraper and before "Commit and push". `git add data/` already includes the file.
3. `data/pulse.json`, built with `--backfill 30` from the local history, then one default run.
4. Check that `build-db.sh` ignores `data/pulse.json` (read the script; do not rebuild the 135 MB database). Report what you found.
5. `README.md`: one short Romanian paragraph about `data/pulse.json` (what it is, who reads it).
6. `docs/BACKLOG.md` and `docs/activity-history.md` entries (project rules in `CLAUDE.md`). Add these backlog items when you confirm them:
   - Bear interventions: the CSV has not changed since 2026-06-06. Find out if the source stopped or the scraper fails silently (`continue-on-error` hides failures).
   - Iași air quality: no change since 2026-10-21. Same question.
   - Enel outages: no change since 2026-03-27. Same question.

## Contract (schema 1)

The front end is built against this. Do not rename keys. If the data forces a change, stop and report it; do not change it silently.
All text values stay as the source gives them, except place names from ANDNET: convert `MIERCUREA CIUC (HR)` to `Miercurea Ciuc (HR)` (title case, county code kept).

```json
{
  "schema": 1,
  "generated_at": "2026-12-06T05:40:00Z",
  "repo": "https://github.com/gov2-ro/prometeu",
  "tiles": {
    "frontiera": {
      "crossings": 27,
      "red": 6, "orange": 11, "green": 55,
      "avg_trucks": 45, "avg_cars": 12,
      "max": {"name": "Galați", "minutes": 120, "vehicle": "Camioane", "direction": "Ieșire", "status": "red"},
      "top": [ {"name": "...", "minutes": 120, "vehicle": "...", "direction": "...", "status": "red"} ]
    },
    "drumuri": {
      "as_of": "2026-12-06T07:30:41",
      "stations": 115,
      "temp_min": {"value": -9, "place": "Miercurea Ciuc (HR)"},
      "temp_max": {"value": 6, "place": "Mangalia (CT)"},
      "temp_median": -2,
      "closed": 1, "restricted": 33, "works": 8,
      "precip": [ {"county": "Bacău (BC)", "what": "Ninsoare", "note": "Localitatea: BACAU"} ],
      "snow_counties": 5
    },
    "curs": {
      "rates": {
        "EUR": {"value": 5.0912, "delta": 0.0012},
        "USD": {"value": 4.3721, "delta": -0.0100},
        "GBP": {}, "CHF": {}, "MDL": {}, "XAU": {}
      }
    },
    "termoficare": {"total": 951, "ok": 908, "deficient": 41, "down": 2, "pct_ok": 95.5},
    "aer_bucuresti": {"sensors": 67, "classes": [ {"key": "bun", "label": "Bun", "color": "#87CEEB", "n": 40} ]}
  },
  "history": {
    "t": ["2026-11-06T06:10:00Z", "..."],
    "frontiera_max": [120, 90],
    "frontiera_avg_trucks": [45, 30],
    "frontiera_red": [6, 2],
    "temp_median": [-2, 1],
    "temp_min": [-9, -4],
    "drumuri_restricted": [33, 30],
    "eur": [5.0912, 5.09],
    "usd": [4.3721, 4.38],
    "termo_pct_ok": [95.5, 96.1],
    "termo_down": [2, 3]
  }
}
```

Rules:

- `generated_at`: UTC time of the run. In `--backfill`, each `history.t` value is the commit time (UTC).
- `history`: column arrays, all of the same length as `t`, oldest first, `null` for a missing value. Keep at most 124 points (31 days at 4 runs each day).
- `frontiera`: source `data/politia-de-frontiera/trafic-frontiere-map.csv` (one row per crossing, vehicle type and direction). `crossings` = distinct names. `top` = the 5 longest waits. `avg_*` = mean of `Timp` in minutes, rounded.
- `drumuri`: sources `data/andnet/csv/temperatura.csv`, `meteo.csv`, `situatia-drumurilor-points.csv`. `as_of` = the newest "Data actualizarii" (local Romanian time, no zone). `precip`: at most 12 rows. `snow_counties` = distinct counties whose precipitation text names snow (`nins`, `ning`, `lapovi`, `viscol`).
  - **Verify, do not assume:** the meaning of `categorie` 4, 5, 6 in the points file. My reading is 4 = circulație întreruptă, 5 = circulație îngreunată, 6 = lucrări. Confirm it from `andnet-harta.py`, `andnet-tables.py` and the table CSV names ("4-…întreruptă", "5-…îngreunată", "6-…lucrări"). If you cannot confirm it, set the three counts to `null` and report.
  - Several `andnet` table files stopped changing in April and May 2026 (`circulatie intrerupta.csv`, `lucrari.csv`). Do not use them. Check that `situatia-drumurilor-points.csv` is live (last commit 2026-12-05) and that its date columns are plausible.
- `curs`: source `data/financiar/curs-valutar.csv` (values per 1 unit, but JPY, HUF and some others are per 100; we do not show those). `delta` = value minus the previous different history value; `null` when unknown. The file has no date, so the tile has no date; the front end shows `generated_at`.
- `termoficare`: source `data/cmteb/status-sistem-termoficare-bucuresti.csv`, column `status` (`functionale`, `deficiente`, `avarii`).
- `aer_bucuresti`: source `data/local/B/infoaer-bucuresti.json`. The file holds no measured value; the quality class is only in the fill colour of the SVG in `Icon` (base64). **Verify the colour legend** from `infoaer-bucuresti.py` and, if needed, from the legend of https://infoaer.pmb.ro/ (one or two requests at most). If you cannot map the colours to the official class names, set the tile to `null` and report. Do not guess labels.
- A tile that cannot be built is `null`. The front end hides a `null` tile.

## Checks before you report

- Run the default mode twice in a row: the second run replaces the newest point (no duplicate).
- Run with one source file renamed away (then restore it): the other tiles still build.
- `python -c "import json;d=json.load(open('data/pulse.json'));h=d['history'];assert all(len(v)==len(h['t']) for v in h.values())"`.
- Compare three numbers by hand against the CSV files and give them in the report.
- `git status` shows only the files named above.

## Report

Say what you built, what you measured (file size, number of history points, run time, the three hand checks), what you assumed, and every place where the data differs from this brief.

## Addition (2026-12-06, owner request): INS headline statistics

The owner wants INS statistics on gov2.ro next to the Prometeu readings. The INS+ API (project `tempo-ins-dump`, https://api-ins.gov2.ro) already serves curated headline indicators with sparklines:
`GET https://api-ins.gov2.ro/api/corpus/summary?lang=ro` and `?lang=en` (key `headlines[].indicators[]`; 12 indicators on 2026-12-06).
The API sends no `Access-Control-Allow-Origin` header, so the browser on gov2.ro cannot read it. `build_pulse.py` reads it and puts a compact copy in `pulse.json`. Do not edit `tempo-ins-dump`.

Contract (additive; `schema` stays 1). A new top-level key `ins`, after `tiles`:

```json
"ins": {
  "fetched_at": "2026-12-06T08:00:00Z",
  "site": "https://ins.gov2.ro",
  "items": [
    {
      "code": "FOM106F",
      "theme": "labour",
      "label": {"ro": "Salariul mediu net", "en": "Avg. net salary"},
      "unit": {"ro": "lei/lună", "en": "RON/month"},
      "format": "currency",
      "period": "2024",
      "value": 4959.0,
      "change": {"value": 12.4, "unit": "percent", "basis": "yoy", "from_period": "2023", "to_period": "2024"},
      "spark": [1579.0, 1697.0],
      "spark_periods": ["2013", "2014"]
    }
  ]
}
```

Rules:

- Keep every indicator the API returns, in the API order. Copy values as given; compute nothing. `change` is the API `change` object without `status` and `reason`; it is `null` when `status` is not `ok`.
- Match the `en` label and unit to the `ro` item by position and check that `code` and `period` agree; if they do not, use the `ro` text for both and log it.
- `code` is the API `code` (it can carry a split suffix such as `POP201A_judete`; the same code can appear twice with different labels, for example `SCL103A`).
- Two requests for each run (ro, en), 20 s timeout, a generic browser User-Agent, no other header. On 429 or any error: no retry loop.
- The fetch fails, or the answer has no indicators: keep the `ins` block of the existing `data/pulse.json` (also in `--backfill` mode, where the history is rebuilt but `ins` is read from the existing file). No existing block: `ins` is `null`. The run still exits 0. `--no-ins` skips the fetch (for tests and offline runs) and keeps the existing block.
- No history for `ins`: the API gives the sparkline.
- The size target of the file grows to 60 KB.

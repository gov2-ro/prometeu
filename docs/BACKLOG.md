# Backlog

## Dashboards / site

- [x] **v1.1 — add trends over time on every trend-capable page.** Delivered: trafic (60d daily avg wait line + hour×DOW heatmap), cmteb (90d status-over-time stacked bar, also fixed wrong status key bug), calitate-aer (60d daily PM2.5 line for Bucharest), urs (YTD vs prior years already present + new choropleth map), energie (snapshot-only disclaimer). andnet skipped — no `_version` table exists for andnet namespaces; calitate-aer Iași skipped — no `calitate_aer_iasi_version` table.
- [x] **Drop in `docs/geo/judete.geojson`** and enable choropleths — GeoJSON files added by user to `docs/geo/`; bear-events-per-județ choropleth implemented on interventii-urs page using `romania-counties.geojson` with diacritic-normalized matching. andnet + energie choropleths remain as future work.
- [ ] **Wire site build into `.github/workflows/scheduled.yml`** after the last scraper step: `bash build-db.sh && python generate_site.py`, extend `git add` to include `docs/`. (Task #2.)
- [ ] **Polish pass + local verification** (Task #9): mobile check at 375px, console check for Chart.js warnings, last-updated footer sanity.
- [ ] **Andnet + energie choropleths** — andnet restrictions per județ, energie outages per județ (geo files now available).
- [ ] **Calitate-aer Iași trend** — needs `calitate_aer_iasi_version` table to be populated in DB rebuild.
- [ ] **Regenerate `data/prometeu.db`** from git history before the next build — local copy is from 2026-03-27; some 7-day trend queries return empty as a result.
- [ ] **Per-page CSV exports** to `docs/data/<slug>.csv` so the "download data" links actually resolve.


## Scrapers

- [x] **Bear interventions CSV frozen since 2026-06-06.** Silent failure: the server answers in brotli, CI has no brotli decoder. Fixed 2026-12-06 (see activity history).
- [ ] **Iași air quality (`calitate-aer-is.csv`) unchanged since 2026-10-21.** Source down: opendata.oras.digital answers 500 `DatabaseConnectionException` on every page (checked 2026-12-06). The script now fails visibly. Check again in January; if still down, move it to *Verified limits*.
- [-] **Enel outages (`data/distributie-energie/`) unchanged since 2026-03-27.** Source dead, see *Verified limits*. Successor below.
- [ ] **New scraper for Rețele Electrice outages (Enel successor).** `https://www.reteleelectrice.ro/intreruperi/programate/` and `/intreruperi/` exist (200). The list renders client-side (no table in the HTML); read its XHR in a browser first. New source and new columns: needs an owner decision on the output file (`intreruperi-enel.csv` columns came from the Enel ArcGIS layer and cannot be kept).
- [ ] **Waits for owner: aerlive (București, Cluj).** The old API `apps.roiot.ro/aerlive/api-v2/data.php` answers 404 (and its TLS cert is for another host). The aerlive.ro frontend now calls `GET https://aerlive.ro/wp-json/api/v1/data?city=<code>` with an `X-API-KEY` header taken from the page source. I did not call it: using a key from the page is the owner's decision (ask aerlive for access, or accept it).
- [ ] **SUMAL weekly run hits `timeout-minutes: 120` every week** (all runs since at least 2026-10-12 end `cancelled`). The `if: always()` commit step still commits partial data, so `data/sumal` changes. The cancelled step logged nothing (stdout buffered); `PYTHONUNBUFFERED=1` added 2026-12-06 so the next log shows progress. Then decide: raise the timeout, or make `--recent` smaller.
- [ ] **`build-db.sh` uses `--id code` for `infoaer-bucuresti.csv`, but the CSV has no `code` column** (columns: `Id,Type,Lon,Lat,Icon,Name` + new value columns). Probably `--id Id`. Not checked by a DB rebuild.
- [ ] **`interventii-urs.json` is not valid JSON**: `utils/common.save_json_to_file` writes Python `None` (and prints `err: <class 'NoneType'>` per value). Pre-existing; the CSV is fine.
- [ ] **`judet` in `deer-intreruperi.csv` is empty since the 2026-12-06 rewrite.** The new DEER API returns `judet: null` for planned outages; the old value was the dropdown branch name. `SUCURSALA` (city of the branch) is filled. Map sucursală to județ if a dashboard needs it.
- [ ] **Waits for owner: transparenta.eu figures (budget revenue, spending, deficit, interest) for `civic`.** Its Terms reserve text-and-data mining of API results and require written consent from contact@transparenta.eu. Recipe: POST https://api.transparenta.eu/api/v1/graphql, items mfin.bgc.revenue.total / expenditure.total / balance.surplus_deficit / expenditure.interest.
- [ ] Waits for owner: mariuscomper.uk `budget-romania.json` as a fallback for the annual budget. No licence stated.
- [ ] Waits for owner: sondajeromania.ro poll averages. The owner decides whether polls belong on the home page.
- [ ] Waits for owner: lipseste.ro figures. The licence is not set yet.
- [ ] Waits for owner: monitorsafe.ro, monitorul.ai and romaniatransparenta.eu home counts. They need HTML parsing of a third party; each host needs a yes.
- [ ] monitorenergie.ro prices: the Markdown price page works, the JSON API needs a key. Not built.
- [x] **INS population figure in `ins.items`.** Done: `POP105A` has no national Total age row (`unavailable`), so the digest uses `POP105A_judete_grupe` (county sum by INS+, `valid_total`, `sum_partition`). Spark starts in 2022 (census break).
- [ ] Check the leginoi wording of "Au devenit lege" and "Blocate («la sertar»)" on https://leginoi.ro/. The saved samples had no site text, so the labels come from the brief.
- [ ] Report to the tempo-ins-dump owner: api-ins.gov2.ro sends no Access-Control-Allow-Origin; with it, gov2.ro could read /api/corpus/summary directly; headline list has no inflation and no population indicator.
- [ ] **`andnet-tables.py` overwrites `meteo.csv` with whichever section-8 sub-table comes last, and drops tables with one row or fewer.** About 18% of commits hold a visibility or `Localitate,Stare` table instead of precipitation. Fix: one file per sub-table. This also changes what `prometeu.db` sees, so it needs a decision. `tools/build_pulse.py` tolerates the bad file (`snow_counties: null`).
- [ ] **Note: every scheduled run now commits**, because `data/pulse.json` `generated_at` always changes (about 8 KB, 4 times a day). Accepted.
- [x] **Pulse: Bucharest air tile is `null`.** Done 2026-12-06: `AIR_COLORS` filled from the verified legend below. Verify the infoaer map colours (`#87CEEB #50C878 #FFD700 #FF8C00 #DC2626 #581C87`) against the legend in the site CSS (`.marker-1` to `.marker-6`; classes: Bun, Acceptabil, Moderat, Rău, Foarte rău, Extrem de rău). Then fill `AIR_COLORS` in `tools/build_pulse.py`.
  - Verified 2026-12-06 (scraper repair): site CSS `build/assets/shared/app-WYxC_ouM.css` has `.marker-1 #50c878`, `.marker-2 #87ceeb`, `.marker-3 gold (#FFD700)`, `.marker-4 #ff8c00`, `.marker-5 #dc2626`, `.marker-6 #581c87`. So 1 Bun = #50C878 (green), 2 Acceptabil = #87CEEB (sky blue), 3 Moderat = #FFD700, 4 Rău = #FF8C00, 5 Foarte rău = #DC2626, 6 Extrem de rău = #581C87. The pin colour is the worst sub-index class in the sensor popup (checked on 7 sensors: Ids 45–49, 75, 83). `infoaer-bucuresti.json` now also carries `Clasa` and `Calificativ`, so `build_pulse.py` can read them directly.

- [ ] **`curs-valutar.py` runs off the cursbnr.ro mirror in CI, not the BNR feed.**
  BNR's F5/BIG-IP WAF 302-redirects every `bnr.ro` request from non-RO /
  datacenter IPs (GitHub runners included), so `scheduled.yml` sets
  `CURS_SOURCE=mirror` and scrapes `www.cursbnr.ro` instead. This works and keeps
  all 37 currencies, but: (a) it's a scrape of a third-party HTML table — will
  break if cursbnr.ro redesigns (guarded: fails loudly if `table.table-lg` or
  <30 rows); (b) it's one step removed from the authoritative source. Better
  long-term fix if it ever matters: a `BNR_PROXY` secret pointing at an HTTP(S)
  proxy with a RO egress IP (script already honors it, `CURS_SOURCE=bnr` to force
  the official feed), or a self-hosted runner in RO. Verify with
  `DEBUG=1 python curs-valutar.py`.

- [ ] **Pulse digest: add more feeds to `civic.findings` ("Publicate recent de proiecte" on gov2.ro).** Today `tools/build_pulse.py` reads only two RSS feeds (România Transparentă, Funky Citizens), so the list on the gov2.ro home page is narrow, and nobody selects the titles (a recipe-style item appeared on 2026-12-02). To do: (1) list the catalogued civic projects and publications that have an RSS or Atom feed and a clear reuse licence (start from the "Analize & investigații" entries of `awesome-civetch`); (2) add each as one row of the feed table in the script, with its CivTech slug; (3) keep the cap of 2 items per project, and raise the total from 5 only if the home page design allows it; (4) consider a title filter or an allow-list of feed categories, so that off-topic posts do not reach the home page. No HTML parsing of a third-party site without the owner's yes for that host.

## Verified limits

- [-] **`enel-intreruperi.py` — source dead (checked 2026-12-06).** The ArcGIS layer `ineuportalgis.enel.com/.../ROM_Outages_Map_Layer_view/FeatureServer/0/query` answers 504 in CI and times out from a RO IP; the service catalogue also times out. `www.e-distributie.com` now resolves to Cloudflare, answers a block page for an unrelated domain (nortezh.com), and in Chrome redirects to reddragonbrewery.com. Data last changed 2026-03-27. Removed from the workflow; README link removed. Successor item above.
- [-] **`intreruperi.edmn.ro` (old DEER host) — gone.** The host does not resolve in DNS (2026-12-06). DEER now publishes a JSON API at `outages.distributie-energie.ro`; both DEER scripts use it.
- [-] **`starepartii.brasovcity.ro` — drops every connection** (http and https, also from a RO IP; 2026-12-06). The same data is on `www.brasovcity.ro/vino-la-ski/starea-partiilor-si-a-instalatiilor`; `stare-partii-bv.py` uses it.
- [-] **PMB avarii empty is not a scraper bug.** On 2026-12-06 the WFS layer `pca:v_hip_avarii` returns a valid empty FeatureCollection, and the official map (hip.pmb.ro, same layer GUID `61a90ddf…`) also shows no avarii. History: 17 of 2852 versions were empty. The script writes the empty state and fails only on HTTP or response errors.

## Misc
- [ ] add derogări vânătoare, see derogarivanatoare* in [pax/python-toolbench](https://github.com/pax/python-toolbench/tree/master/scraping)

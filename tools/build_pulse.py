#!/usr/bin/env python3
"""Build data/pulse.json: a small digest of the live datasets, read by gov2.ro.

Default run : read data/ from disk, append one history point, write the file.
--backfill N: rebuild the history from git (one point per data commit, last N days).
Stdlib only. Run from the repository root. Verbose log: --debug or DEBUG=1.
"""
import argparse
import base64
import csv
import io
import json
import os
import re
import statistics
import subprocess
import sys
import gzip
import time
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data/pulse.json")
REPO = "https://github.com/gov2-ro/prometeu"
MAX_POINTS = 124          # 31 days at 4 runs a day
MIN_GAP_MIN = 60          # a newer point replaces the last one inside this gap
F_FRONT = "data/politia-de-frontiera/trafic-frontiere-map.csv"
F_TEMP = "data/andnet/csv/temperatura.csv"
F_METEO = "data/andnet/csv/meteo.csv"
F_POINTS = "data/andnet/csv/situatia-drumurilor-points.csv"
F_CURS = "data/financiar/curs-valutar.csv"
F_TERMO = "data/cmteb/status-sistem-termoficare-bucuresti.csv"
F_AIR = "data/local/B/infoaer-bucuresti.json"
SOURCES = [F_FRONT, F_TEMP, F_METEO, F_POINTS, F_CURS, F_TERMO, F_AIR]
CURRENCIES = ["EUR", "USD", "GBP", "CHF", "MDL", "XAU"]
# Infoaer classes (verified on https://infoaer.pmb.ro/): 1 Bun, 2 Acceptabil, 3 Moderat,
# 4 Rău, 5 Foarte rău, 6 Extrem de rău. The map colour -> class is NOT verified (the
# legend colours sit in the site CSS). Fill {"#RRGGBB": (key, label)} once checked.
# Legend from the infoaer.pmb.ro stylesheet (verified 2026-12-06); the pin colour is the worst class of the sensor.
AIR_COLORS = {
    "#50C878": ("bun", "Bun"), "#87CEEB": ("acceptabil", "Acceptabil"), "#FFD700": ("moderat", "Moderat"),
    "#FF8C00": ("rau", "Rău"), "#DC2626": ("foarte_rau", "Foarte rău"), "#581C87": ("extrem_rau", "Extrem de rău"),
}
INS_URL = "https://api-ins.gov2.ro/api/corpus/summary?lang="
INS_SITE = "https://ins.gov2.ro"
PRESS_URL = "https://presspay.ro/feed/"
PRESS_MAX = 12
PRESS_SECTIONS = ["top", "trending", "recent"]
CIVTECH = "https://civtech.gov2.ro/"
CIVIC_MAX_AGE = timedelta(days=14)
# Catalogue entries checked in awesome-civetch/site/data.json (kind and slug) and img/icon/<slug>.webp.
PROJECTS = {
    "leginoi": ("leginoi", "https://leginoi.ro/", "proiect"),
    "companii-de-stat": ("Companiile de stat", "https://companiidestat.ro/", "proiect"),
    "civia": ("Civia", "https://civia.ro/", "proiect"),
    "romania-transparenta": ("România Transparentă", "https://romaniatransparenta.eu/", "proiect"),
    "funky-citizens": ("Funky Citizens", "https://funky.ong/", "organizatie"),
}
FEEDS = [("romania-transparenta", "https://romaniatransparenta.eu/ghiduri/feed.xml"),
         ("funky-citizens", "https://funky.ong/feed/")]
# INS+ query items (dataset API, see llms.txt). Optional keys: outcome (required aggregation outcome),
# from_period (series break: spark starts here), period_note, note.
INS_QUERIES = [
    {"code": "CON111B", "theme": "economy", "filters": {"CATEGORY": ["PIB"]},
     "label": {"ro": "Produs intern brut", "en": "Gross domestic product"},
     "unit": {"ro": "milioane lei", "en": "million lei"}, "format": "currency"},
    {"code": "POP105A_judete_grupe", "theme": "demography", "filters": {}, "outcome": "valid_total",
     "label": {"ro": "Populație rezidentă", "en": "Resident population"},
     "unit": {"ro": "persoane", "en": "people"}, "format": "number",
     "from_period": "2022",  # census base change between 2021 and 2022 breaks the series
     "period_note": {"ro": "1 ianuarie", "en": "1 January"},
     "note": {"ro": "sumă pe județe calculată de INS+ din date INS; 2025–2026 pot fi revizuite",
              "en": "county sum computed by INS+ from INS data; 2025–2026 may be revised"}},
]
SNOW = re.compile(r"nins|ning|lapovi|viscol", re.I)

DEBUG = False


def log(msg):
    if DEBUG:
        print(f"build_pulse: {msg}", file=sys.stderr)


# ---------- readers: name -> text or None ----------

def read_disk(path):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        log(f"cannot read {path}: {e}")
        return None


def git_reader(commit):
    def read(path):
        r = subprocess.run(["git", "show", f"{commit}:{path}"], capture_output=True, cwd=ROOT)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    return read


def rows(read, path):
    text = read(path)
    if text is None:
        raise FileNotFoundError(path)
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        out.append({k: v for k, v in r.items() if k is not None})
    if not out:
        raise ValueError(f"{path} is empty")
    return out


def title(place):
    """MIERCUREA CIUC (HR) -> Miercurea Ciuc (HR)."""
    m = re.match(r"^(.*?)\s*(\([A-Z]{1,2}\))?$", place.strip())
    return (m.group(1).title() + (" " + m.group(2) if m.group(2) else "")).strip()


# ---------- tiles ----------

def tile_frontiera(read, _prev):
    rs = rows(read, F_FRONT)
    for r in rs:
        r["_t"] = int(float(r["Timp"]))

    def entry(r):
        return {"name": r["Denumire"], "minutes": r["_t"], "vehicle": r["Tip vehicul"],
                "direction": r["Sens"], "status": r["Status"]}

    def avg(vehicle):
        v = [r["_t"] for r in rs if r["Tip vehicul"] == vehicle]
        return round(sum(v) / len(v)) if v else None

    top = sorted(rs, key=lambda r: -r["_t"])[:5]
    count = lambda s: sum(r["Status"] == s for r in rs)
    return {"crossings": len({r["Denumire"] for r in rs}),
            "red": count("red"), "orange": count("orange"), "green": count("green"),
            "avg_trucks": avg("Camioane"), "avg_cars": avg("Autoturisme"),
            "max": entry(top[0]), "top": [entry(r) for r in top]}


def tile_drumuri(read, _prev):
    temps = []
    for r in rows(read, F_TEMP):
        m = re.match(r"^\s*(-?\d+(?:[.,]\d+)?)", r["Temperatura"])
        if m:
            temps.append((float(m.group(1).replace(",", ".")), r["Localitate"], r["Data actualizarii"]))
    tmin, tmax = min(temps), max(temps)
    dates = [t[2] for t in temps]
    # meteo.csv sometimes holds another section-8 table (andnet-tables.py overwrites it):
    # then precipitation is unknown (None), not "no snow".
    precip, snow_n = [], None
    try:
        meteo = rows(read, F_METEO)
        snow = {r["Judet"] for r in meteo if SNOW.search(r["Precipitatii"])}
        by_county = {}
        for r in meteo:
            if r["Precipitatii"].strip():
                by_county.setdefault(r["Judet"], r)
        precip = [{"county": title(r["Judet"]), "what": r["Precipitatii"], "note": r["Observatii"]}
                  for j, r in sorted(by_county.items(), key=lambda kv: (kv[0] not in snow, kv[0]))][:12]
        snow_n = len(snow)
        dates += [r["Data actualizarii"] for r in meteo]
    except (KeyError, ValueError, OSError) as e:
        log(f"precipitation unavailable: {type(e).__name__}: {e}")
    try:
        cats = [int(float(r["categorie"])) for r in rows(read, F_POINTS)]
        roads = {"closed": cats.count(4), "restricted": cats.count(5), "works": cats.count(6)}
    except (KeyError, ValueError, OSError) as e:
        log(f"road points unavailable: {type(e).__name__}: {e}")
        roads = {"closed": None, "restricted": None, "works": None}
    num = lambda v: int(v) if v == int(v) else v
    return {"as_of": max(dates).replace(" ", "T"), "stations": len(temps),
            "temp_min": {"value": num(tmin[0]), "place": title(tmin[1])},
            "temp_max": {"value": num(tmax[0]), "place": title(tmax[1])},
            "temp_median": round(statistics.median(t[0] for t in temps)),
            # categorie: 4 circulatie intrerupta, 5 circulatie ingreunata, 6 lucrari
            # (names in the "Circulatie intrerupta/ingreunata ..." and "Lucrari ..." point titles)
            **roads, "precip": precip, "snow_counties": snow_n}


def tile_curs(read, prev):
    rates = {r["Currency"]: float(r["Rate"]) for r in rows(read, F_CURS)}
    old = (prev or {}).get("rates", {})
    out = {}
    for c in CURRENCIES:
        if c not in rates:
            out[c] = {}
            continue
        v, o = rates[c], old.get(c) or {}
        if o.get("value") is None:
            delta = None
        elif round(v - o["value"], 4) != 0:
            delta = round(v - o["value"], 4)
        else:
            delta = o.get("delta")        # unchanged: keep the last known change
        out[c] = {"value": v, "delta": delta}
    return {"rates": out}


def tile_termoficare(read, _prev):
    rs = rows(read, F_TERMO)
    n = lambda s: sum(r["status"] == s for r in rs)
    ok, bad, down = n("functionale"), n("deficiente"), n("avarii")
    if ok + bad + down != len(rs):
        raise ValueError("unknown status value")
    return {"total": len(rs), "ok": ok, "deficient": bad, "down": down,
            "pct_ok": round(100 * ok / len(rs), 1)}


def tile_aer(read, _prev):
    if not AIR_COLORS:
        raise ValueError("colour legend not verified")
    text = read(F_AIR)
    if text is None:
        raise FileNotFoundError(F_AIR)
    count = {}
    items = json.loads(text)
    for it in items:
        svg = base64.b64decode(it["Icon"].split(",", 1)[1]).decode()
        color = re.search(r'fill="(#[0-9A-Fa-f]{6})"', svg).group(1).upper()
        count[color] = count.get(color, 0) + 1
    return {"sensors": len(items),
            "classes": [{"key": k, "label": l, "color": c, "n": count.get(c, 0)}
                        for c, (k, l) in AIR_COLORS.items()]}


TILES = {"frontiera": tile_frontiera, "drumuri": tile_drumuri, "curs": tile_curs,
         "termoficare": tile_termoficare, "aer_bucuresti": tile_aer}


def build_tiles(read, prev_tiles):
    tiles = {}
    for name, fn in TILES.items():
        try:
            tiles[name] = fn(read, prev_tiles.get(name))
        except Exception as e:  # one broken source must not stop the others
            log(f"tile {name} failed: {type(e).__name__}: {e}")
            tiles[name] = None
    return tiles


# ---------- history ----------

def fill_deltas(tiles, hist):
    """EUR/USD without a delta (no previous tile): use the last different history value."""
    for code in ("EUR", "USD"):
        r = ((tiles.get("curs") or {}).get("rates") or {}).get(code)
        if r and r.get("delta") is None:
            old = [v for v in hist.get(code.lower(), []) if v is not None and v != r["value"]]
            if old:
                r["delta"] = round(r["value"] - old[-1], 4)


def point(tiles):
    g = lambda *path: _get(tiles, path)
    return {"frontiera_max": g("frontiera", "max", "minutes"),
            "frontiera_avg_trucks": g("frontiera", "avg_trucks"),
            "frontiera_red": g("frontiera", "red"),
            "temp_median": g("drumuri", "temp_median"),
            "temp_min": g("drumuri", "temp_min", "value"),
            "drumuri_restricted": g("drumuri", "restricted"),
            "eur": g("curs", "rates", "EUR", "value"),
            "usd": g("curs", "rates", "USD", "value"),
            "termo_pct_ok": g("termoficare", "pct_ok"),
            "termo_down": g("termoficare", "down")}


def _get(d, path):
    for p in path:
        d = d.get(p) if isinstance(d, dict) else None
    return d


def add_point(hist, t, values, now):
    """Append a point; replace the last one if it is less than MIN_GAP_MIN old."""
    keys = list(values)
    hist = {"t": hist.get("t", []), **{k: hist.get(k) or [None] * len(hist.get("t", [])) for k in keys}}
    if hist["t"] and now - parse_t(hist["t"][-1]) < timedelta(minutes=MIN_GAP_MIN):
        for k in hist:
            hist[k].pop()
        log("newest point is under 60 minutes old: replaced")
    hist["t"].append(t)
    for k in keys:
        hist[k].append(values[k])
    return {k: v[-MAX_POINTS:] for k, v in hist.items()}


def parse_t(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def fmt_t(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def backfill(days):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    out = subprocess.run(["git", "log", "--reverse", f"--since={since}", "--format=%H %cI", "--"] + SOURCES,
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout.split("\n")
    hist, prev = {}, {}
    for line in filter(None, out):
        sha, when = line.split()
        dt = datetime.fromisoformat(when).astimezone(timezone.utc)
        tiles = build_tiles(git_reader(sha), prev)
        fill_deltas(tiles, hist)
        prev.update({k: v for k, v in tiles.items() if v})  # a failed tile keeps its old state
        # the 60 minute rule would drop real commits here: compare against dt, not wall clock
        hist = add_point(hist, fmt_t(dt), point(tiles), dt)
        log(f"{sha[:8]} {when} {point(tiles)}")
    return hist, prev


# ---------- INS headline indicators (the API sends no CORS header, so the digest carries a copy) ----------

def ins_get(lang):
    """Return (indicators, themes, recently_updated) of the INS+ summary."""
    req = urllib.request.Request(INS_URL + lang, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    inds = [i for h in data["headlines"] for i in h["indicators"]]
    themes = [h["theme"] for h in data["headlines"] for _ in h["indicators"]]
    return inds, themes, data.get("recently_updated") or []


def fetch_ins(now):
    """Return the `ins` block, or None when the fetch fails (the caller keeps the old block)."""
    try:
        ro, themes, upd_ro = ins_get("ro")
        en, _, upd_en = ins_get("en")
        if not ro:
            raise ValueError("no indicators")
        items = []
        for i, (a, theme) in enumerate(zip(ro, themes)):
            b = en[i] if i < len(en) else {}
            same = b.get("code") == a["code"] and b.get("period") == a["period"]
            if not same:
                log(f"ins item {i} {a['code']}: en answer does not match, using ro text")
            ch = a.get("change") or {}
            items.append({
                "code": a["code"], "theme": theme,
                "label": {"ro": a["label"], "en": b["label"] if same else a["label"]},
                "unit": {"ro": a.get("unit"), "en": b.get("unit") if same else a.get("unit")},
                "format": a.get("format"), "period": a["period"], "value": a["value"],
                "change": {k: v for k, v in ch.items() if k not in ("status", "reason")} if ch.get("status") == "ok" else None,
                "spark": a.get("sparkline"), "spark_periods": a.get("sparkline_periods")})
        en_name = {u.get("matrix_code"): u.get("matrix_name") for u in upd_en}
        updated = [{"code": u["matrix_code"],
                    "name": {"ro": u["matrix_name"], "en": en_name.get(u["matrix_code"]) or u["matrix_name"]},
                    "updated": u["ultima_actualizare"]} for u in upd_ro[:8]]
        return {"fetched_at": fmt_t(now), "site": INS_SITE, "items": items, "updated": updated}
    except Exception as e:  # any network or shape error: keep the old block
        log(f"ins fetch failed: {type(e).__name__}: {e}")
        return None


def old_block(key):
    try:
        b = json.load(open(OUT, encoding="utf-8")).get(key)
        return b if isinstance(b, dict) and (b.get("items") or b.get("groups")) else None
    except (OSError, ValueError, AttributeError):
        return None


def fetch_ins_queries(now):
    """Extra INS+ items from the dataset API; None when any query fails (caller keeps the old ones)."""
    items = []
    try:
        for q in INS_QUERIES:
            url = (f"https://api-ins.gov2.ro/api/datasets/{q['code']}/data?filters="
                   f"{urllib.parse.quote(json.dumps(q['filters']))}&group_by={urllib.parse.quote(json.dumps(['TIME_PERIOD']))}")
            d = json.loads(http_get(url))
            agg = d.get("aggregation") or {}
            if (d.get("unavailable") or d.get("truncated") or d.get("time_windowed") or agg.get("time_windowed")
                    or not d.get("rows") or agg.get("outcome") != q.get("outcome", agg.get("outcome"))):
                raise ValueError(f"{q['code']} not accepted: outcome {agg.get('outcome')}")
            rs = [r for r in sorted(d["rows"]) if r[0] >= q.get("from_period", "")][-12:]
            (p0, v0), (p1, v1) = rs[-2], rs[-1]
            pct = (v1 / v0 - 1) * 100
            item = {"code": q["code"], "theme": q["theme"], "label": q["label"], "unit": q["unit"],
                    "format": q["format"], "period": p1, "value": v1,
                    "change": {"value": round(pct, 1) or round(pct, 2), "unit": "percent", "basis": "yoy",
                               "from_period": p0, "to_period": p1},
                    "spark": [r[1] for r in rs], "spark_periods": [r[0] for r in rs], "origin": "query"}
            for k in ("period_note", "note"):
                if k in q:
                    item[k] = q[k]
            items.append(item)
        return items
    except Exception as e:
        log(f"ins query failed: {type(e).__name__}: {e}")
        return None


# ---------- PressPay feed (HTML page: no RSS, no CORS) ----------

class PressParser(HTMLParser):
    """Items are <a href="https://presspay.ro/afpl/..."> blocks. The section comes from the
    last header text seen: "Top Trending" (inside the top <a>), "Trending", "Cele mai recente", "Feed".
    Title = first text of the <a>. Publication = text "de la X" inside the <a>, or right after it."""
    HEADERS = {"Top Trending": "top", "Trending": "trending", "Cele mai recente": "recent", "Feed": "recent"}

    def __init__(self):
        super().__init__()
        self.items, self.section, self.cur, self.last = [], None, None, None

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href") or ""
        if tag == "a" and href.startswith("https://presspay.ro/afpl/"):
            self.cur = {"url": href, "texts": [], "section": self.section}

    def handle_endtag(self, tag):
        if tag == "a" and self.cur is not None:
            c, self.cur = self.cur, None
            if c["section"] and c["texts"]:  # logo-only links (partner strip) have no text
                self.last = {"title": c["texts"][0] if c["texts"] else "", "publication": next(
                    (t[6:].strip() for t in c["texts"] if t.startswith("de la ")), ""),
                    "url": c["url"], "section": c["section"]}
                self.items.append(self.last)

    def handle_data(self, data):
        t = " ".join(data.split())
        if not t:
            return
        if t in self.HEADERS:
            self.section = self.HEADERS[t]
            if self.cur is not None:
                self.cur["section"] = self.section  # "Top Trending" sits inside the top <a>
            else:
                self.last = None
            return
        if self.cur is not None:
            self.cur["texts"].append(t)
        elif self.last is not None and not self.last["publication"] and t.startswith("de la "):
            self.last["publication"] = t[6:].strip()  # Trending items: author line follows the <a>


def fetch_press(now):
    """Return the `press` block, or None when the fetch or the parse fails."""
    try:
        req = urllib.request.Request(PRESS_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            p = PressParser()
            p.feed(r.read().decode("utf-8", "replace"))
        seen, items = set(), []
        for sec in PRESS_SECTIONS:
            for it in p.items:
                if it["section"] == sec and it["url"] not in seen:
                    seen.add(it["url"])
                    items.append(it)
        items = items[:PRESS_MAX]
        if len(items) < 3 or not all(i["title"] and i["publication"] for i in items):
            raise ValueError(f"unusable parse: {len(items)} items")
        return {"fetched_at": fmt_t(now), "source": PRESS_URL, "items": items}
    except Exception as e:
        log(f"press fetch failed: {type(e).__name__}: {e}")
        return None


# ---------- civic figures from CivTech projects (all CC BY 4.0) ----------

def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def project(slug, full=True):
    name, url, kind = PROJECTS[slug]
    if not full:
        return {"slug": slug, "name": name}
    return {"slug": slug, "name": name, "url": url, "catalog_url": f"{CIVTECH}{kind}/{slug}/",
            "icon": f"{CIVTECH}img/icon/{slug}.webp"}


def fig(label, value, unit, period, source, note, url):
    return {"label": label, "value": value, "unit": unit, "period": period, "source": source, "note": note, "url": url}


def civic_leginoi(now, old):
    base = "https://leginoi.ro/wp-content/uploads/leginoi-date/"
    generat = json.loads(http_get(base + "index.json"))["generat"]
    year = str(now.year)
    if old and old.get("version") == generat and old["figures"] and old["figures"][0]["period"] == year:
        log("leginoi: unchanged, CSV not fetched")
        return {**old, "fetched_at": fmt_t(now)}
    rs = [r for r in csv.DictReader(io.StringIO(gzip.decompress(http_get(base + "initiative.csv.gz", 60)).decode("utf-8")))
          if r["year"] == year]
    if not rs:
        raise ValueError(f"no initiatives for {year}")
    n = lambda fate: sum(r["fate"] == fate for r in rs)
    note, src, url = f"generat {generat[:10]}", "senat.ro / cdep.ro", "https://leginoi.ro/"
    return {"project": project("leginoi"), "fetched_at": fmt_t(now), "version": generat, "licence": "CC BY 4.0",
            "attribution": "Sursa: leginoi.ro, din fișele oficiale senat.ro / cdep.ro",
            "figures": [fig("Inițiative legislative înregistrate", len(rs), "inițiative", year, src, note, url),
                        fig("Au devenit lege", n("lege"), "legi", year, src, note, url),
                        fig("Blocate («la sertar»)", n("blocat"), "inițiative", year, src, note, url)]}


def civic_companii(now, _old):
    j = json.loads(http_get("https://companiidestat.ro/date/v1/mfin_stats.json"))
    year = max(j["years"])
    y, h = j["years"][year], j["years"][year]["hero"]
    cover = f"{h['cu_bilant']} din {h['universe']} companii au bilanț"
    src, url = "MFin, situații financiare anuale", "https://companiidestat.ro/"
    return {"project": project("companii-de-stat"), "fetched_at": fmt_t(now), "licence": "CC BY 4.0",
            "attribution": "Sursa: Ministerul Finanțelor, situații financiare anuale, data.gov.ro, via companiidestat.ro",
            "figures": [fig("Cifră de afaceri cumulată", y["ca_total_mld"], "mld. lei", year, src, cover, url),
                        fig("Profit", y["profit_total_mld"], "mld. lei", year, src, cover, url),
                        fig("Pierderi", y["pierderi_total_mld"], "mld. lei", year, src, cover, url),
                        fig("Companii pe pierdere", h["n_loss"], "companii", year, src,
                            f"din {h['cu_bilant']} cu bilanț, {h['universe']} în total", url)]}


def civic_civia(now, _old):
    j = json.loads(http_get("https://civia.ro/api/v1/stats"))
    d = j["data"]
    got = (j.get("meta") or {}).get("generated_at")
    at = fmt_t(datetime.fromisoformat(got.replace("Z", "+00:00"))) if got else fmt_t(now)
    note, url = f"{len(d['by_county'])} județe", "https://civia.ro/"
    return {"project": project("civia"), "fetched_at": at, "licence": "CC BY 4.0", "attribution": "Sursa: Civia.ro, CC BY 4.0",
            "figures": [fig("Sesizări", d["total"], "sesizări", None, "Civia", note, url),
                        fig("Marcate rezolvate", d["resolved"], "sesizări", None, "Civia", note, url),
                        fig("În lucru", d["in_progress"], "sesizări", None, "Civia", note, url)]}


def civic_findings():
    """Newest items of the two RSS feeds, at most 2 per project, 5 in all. None when both feeds fail."""
    found, ok = [], 0
    for slug, url in FEEDS:
        try:
            root = ET.fromstring(http_get(url))
            for it in root.iter("item"):
                link = (it.findtext("link") or "").strip()
                title_ = (it.findtext("title") or "").strip()
                when = parsedate_to_datetime(it.findtext("pubDate"))
                if link.startswith("https://") and title_:
                    found.append((when, slug, title_, link))
            ok += 1
        except Exception as e:  # a failing feed contributes nothing
            log(f"feed {url} failed: {type(e).__name__}: {e}")
    if not ok:
        return None
    out, per = [], {}
    for when, slug, title_, link in sorted(found, reverse=True):
        if per.get(slug, 0) < 2 and len(out) < 5:
            per[slug] = per.get(slug, 0) + 1
            out.append({"title": title_, "project": project(slug, False), "date": when.strftime("%Y-%m-%d"), "url": link})
    return out


def fetch_civic(now, old):
    """Return the `civic` block. A failed group keeps its previous figures; a group over 14 days old is dropped."""
    old = old or {}
    old_groups = {g["project"]["slug"]: g for g in old.get("groups", [])}
    groups = []
    for slug, fn in (("leginoi", civic_leginoi), ("companii-de-stat", civic_companii), ("civia", civic_civia)):
        try:
            g = fn(now, old_groups.get(slug))
        except Exception as e:
            log(f"civic {slug} failed: {type(e).__name__}: {e}")
            g = old_groups.get(slug)
        try:
            if g and now - parse_t(g["fetched_at"]) <= CIVIC_MAX_AGE:
                groups.append(g)
        except (ValueError, KeyError):
            pass
    findings = civic_findings()
    if findings is None:
        findings = old.get("findings") or []
    return {"fetched_at": fmt_t(now), "groups": groups, "findings": findings} if groups or findings else None


# ---------- output ----------

def write(doc):
    head = json.dumps({k: v for k, v in doc.items() if k != "history"}, ensure_ascii=False, indent=1)
    lines = [f' {json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}'
             for k, v in doc["history"].items()]
    text = head[:-2] + ',\n "history":{\n' + ",\n".join(" " + l for l in lines) + "\n }\n}\n"
    json.loads(text)  # sanity check
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    return len(text.encode())


def main():
    global DEBUG
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--backfill", type=int, metavar="DAYS", help="rebuild history from git")
    ap.add_argument("--no-ins", action="store_true", help="skip the INS fetch, keep the existing block")
    ap.add_argument("--no-press", action="store_true", help="skip the PressPay fetch, keep the existing block")
    ap.add_argument("--no-civic", action="store_true", help="skip the civic fetches, keep the existing block")
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    DEBUG = args.debug or os.environ.get("DEBUG", "").lower() in ("1", "true", "yes")
    t0 = time.time()

    ins, press, civic = old_block("ins"), old_block("press"), old_block("civic")
    hist, prev = {}, {}
    if os.path.exists(OUT) and not args.backfill:
        try:
            old = json.load(open(OUT, encoding="utf-8"))
            hist, tiles0 = old["history"], old["tiles"]
            n = len(hist["t"])
            assert old["schema"] == 1 and isinstance(tiles0, dict)
            assert all(isinstance(v, list) and len(v) == n for v in hist.values())
            if n:
                parse_t(hist["t"][-1])
            prev = {k: v for k, v in tiles0.items() if v}
        except (ValueError, KeyError, TypeError, AssertionError, AttributeError) as e:
            log(f"existing {OUT} unusable, starting fresh: {type(e).__name__}: {e}")
            hist, prev = {}, {}
    if args.backfill:
        hist, prev = backfill(args.backfill)

    now = datetime.now(timezone.utc).replace(microsecond=0)
    tiles = build_tiles(read_disk, prev)
    fill_deltas(tiles, hist)
    if not any(tiles.values()):
        print("build_pulse: no tile could be built, file not written", file=sys.stderr)
        return 1
    if not args.no_ins:
        ins = fetch_ins(now) or ins
        if ins:
            q = fetch_ins_queries(now) or [i for i in ins["items"] if i.get("origin") == "query"]
            ins["items"] = [i for i in ins["items"] if i.get("origin") != "query"] + q
    if not args.no_press:
        press = fetch_press(now) or press
    if not args.no_civic:
        civic = fetch_civic(now, civic) or civic
    hist = add_point(hist, fmt_t(now), point(tiles), now)
    size = write({"schema": 1, "generated_at": fmt_t(now), "repo": REPO, "tiles": tiles, "ins": ins, "press": press, "civic": civic, "history": hist})
    print(f"build_pulse: {OUT} {size} bytes, {len(hist['t'])} points, "
          f"tiles ok: {[k for k, v in tiles.items() if v]}, ins items: {len((ins or {}).get('items', []))}, press items: {len((press or {}).get('items', []))}, civic groups: {len((civic or {}).get('groups', []))}, {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

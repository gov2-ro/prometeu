"""
infoaer.pmb.ro air quality sensors scraper.

Uses a requests.Session to obtain fresh Laravel session cookies
(XSRF-TOKEN + session cookie) before hitting the API, so no
hardcoded / expiring cookies are needed.
"""
import csv
import base64
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

BASE_URL = "https://infoaer.pmb.ro"
API_URL = f"{BASE_URL}/api/infosensors"
TARGET = Path("data/local/B/infoaer-bucuresti")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": BASE_URL,
    "Referer": f"{BASE_URL}/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}


def get_session_cookies(session):
    """GET the homepage to receive fresh Laravel session + XSRF cookies."""
    resp = session.get(BASE_URL, headers={**HEADERS, "Accept": "text/html"}, timeout=20)
    resp.raise_for_status()
    return resp.cookies


def fetch_sensors(session):
    """POST to the API using the session's current cookies."""
    # Laravel expects the XSRF token both as a cookie and as a header
    xsrf = session.cookies.get("XSRF-TOKEN", "")
    # The cookie value is URL-encoded; requests stores it decoded
    headers = {
        **HEADERS,
        "Content-Type": "application/json",
        "X-XSRF-TOKEN": xsrf,
    }
    resp = session.post(API_URL, headers=headers, json={"sensor_node": None}, timeout=30)
    resp.raise_for_status()
    return resp.json()


DEBUG = bool(os.environ.get("DEBUG"))
CLASSES = {  # icon fill -> (class, label); class 1 is green, 2 is sky blue
    "#50C878": (1, "Bun"), "#87CEEB": (2, "Acceptabil"), "#FFD700": (3, "Moderat"),
    "#FF8C00": (4, "Rău"), "#DC2626": (5, "Foarte rău"), "#581C87": (6, "Extrem de rău"),
}
NEW_COLS = ["Clasa", "Calificativ", "PM25", "PM10", "NO2", "Masurat_la"]
LABELS = {"PM2.5": "PM25", "PM10": "PM10", "NO2": "NO2"}
ROW_RE = re.compile(r"<li\b[^>]*>(.*?)</li>", re.S)
TS_RE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
NUM_RE = re.compile(r"-?\d+(?:[.,]\d+)?")


def log(msg):
    if DEBUG:
        print(msg, file=sys.stderr)


def icon_class(icon):
    """Return (class, label) from the pin fill in the base64 SVG icon, or (None, '')."""
    try:
        svg = base64.b64decode(str(icon).split(",", 1)[1]).decode("utf-8", "replace")
    except Exception:
        return None, ""
    for fill in re.findall(r'fill\s*=\s*"(#[0-9a-fA-F]{6})"', svg):
        if fill.upper() in CLASSES:
            return CLASSES[fill.upper()]
    return None, ""


def parse_popup(html_text):
    """Return dict with PM25, PM10, NO2 (float), Masurat_la, and worst marker class."""
    out = {}
    for li in ROW_RE.findall(html_text):
        text = html.unescape(re.sub(r"<[^>]+>", " ", li))
        label, sep, rest = text.partition("\u2013")
        key = LABELS.get(re.sub(r"\s+", "", label))
        m = NUM_RE.search(rest)
        if sep and key and m and key not in out:
            out[key] = float(m.group().replace(",", "."))
    ts = TS_RE.findall(html.unescape(re.sub(r"<[^>]+>", " ", html_text)))
    out["Masurat_la"] = ts[-1] if ts else ""
    marks = [int(n) for n in re.findall(r"marker-(\d)", html_text)]
    out["_worst"] = max(marks) if marks else None
    if not any(k in out for k in LABELS.values()) and not ts:
        raise ValueError("no pollutant rows or timestamp")
    return out


def fetch_popup(session, item):
    xsrf = session.cookies.get("XSRF-TOKEN", "")
    headers = {**HEADERS, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest",
               "X-XSRF-TOKEN": xsrf}
    resp = session.get(f"{API_URL}/{item['Id']}/popup", params={"type": item["Type"]},
                       headers=headers, timeout=20)
    resp.raise_for_status()
    return parse_popup(resp.json()["html"])


def flatten_item(item):
    """Flatten one sensor item into a flat dict.

    Handles all observed API response shapes for Desc:
    list-of-dicts, list-of-strings, plain string, dict, or absent.
    """
    entry = {}

    # Copy all top-level scalar fields
    for k, v in item.items():
        if k == "Desc":
            continue
        if isinstance(v, (str, int, float, bool, type(None))):
            entry[k] = v

    # Unpack Desc
    raw_desc = item.get("Desc")
    if isinstance(raw_desc, list):
        for elem in raw_desc:
            if isinstance(elem, dict):
                entry.update(elem)
            elif isinstance(elem, str):
                entry.setdefault("description", elem)
    elif isinstance(raw_desc, dict):
        entry.update(raw_desc)
    elif isinstance(raw_desc, str):
        entry["description"] = raw_desc

    return entry


def main():
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    session = requests.Session()

    try:
        get_session_cookies(session)
    except Exception as e:
        print(f"Failed to load homepage (cannot get fresh cookies): {e}")
        sys.exit(1)

    try:
        data = fetch_sensors(session)
    except Exception as e:
        print(f"API request failed: {e}")
        sys.exit(1)

    items = data.get("data", [])
    if not items:
        print("No sensor data returned.")
        sys.exit(1)

    limit = os.environ.get("INFOAER_MAX_POPUPS")
    limit = int(limit) if limit else None
    ok = failed = 0
    class_counts = {}
    for n, item in enumerate(items):
        item["Clasa"], item["Calificativ"] = icon_class(item.get("Icon"))
        item["Clasa"] = "" if item["Clasa"] is None else item["Clasa"]
        class_counts[item["Clasa"]] = class_counts.get(item["Clasa"], 0) + 1
        for c in NEW_COLS[2:]:
            item[c] = ""
        if limit is not None and n >= limit:
            continue
        if n:
            time.sleep(0.3)
        try:
            vals = fetch_popup(session, item)
            for c in NEW_COLS[2:]:
                item[c] = vals.get(c, "")
            ok += 1
            log(f"[{n + 1}/{len(items)}] {item['Id']} {item['Type']} clasa={item['Clasa']} "
                f"worst={vals['_worst']} {vals}")
        except Exception as e:
            failed += 1
            log(f"[{n + 1}/{len(items)}] {item['Id']} {item['Type']} popup failed: {e}")
    if failed > (ok + failed) / 2:
        print(f"Popups failed for {failed} of {ok + failed} sensors; site changed?", file=sys.stderr)
        sys.exit(1)

    rows = [flatten_item(item) for item in items]

    # Save JSON
    with open(str(TARGET) + ".json", "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

    # Save CSV
    fieldnames = [k for k in rows[0] if k not in NEW_COLS] + NEW_COLS
    with open(str(TARGET) + ".csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(rows)} sensors saved to {TARGET}.csv "
          f"(popups: {ok} ok, {failed} failed; classes: {dict(sorted(class_counts.items(), key=str))})")


if __name__ == "__main__":
    main()

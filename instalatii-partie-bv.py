import os
import re
import sys

import pandas as pd
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry

data_root = 'data/local/BV/stare-partii/'
out_csv = 'poiana-bv-instalatii.csv'
PAGES = [
    ('Brașov', 'https://www.discoverpoiana.ro/ro/instalatii-brasov'),
    ('Poiana', 'https://www.discoverpoiana.ro/ro/instalatii-poiana-brasov'),
]
DEBUG = os.environ.get('DEBUG') == '1'


class ScrapeError(Exception):
    pass


def log(msg):
    if DEBUG:
        print(f"instalatii-partie-bv: {msg}", file=sys.stderr)


def clean(text):
    return re.sub(r'\s+', ' ', text.replace('\xa0', ' ')).strip()


def after_label(text, label):
    """Text after `label`, minus a leading ':' (the colon may sit inside or outside the span)."""
    return clean(text.split(label, 1)[1]).lstrip(':').strip()


def parse_page(html):
    """Return [[instalatie, stare, program], ...] for boxes that have a 'Stare teleferic' line."""
    soup = BeautifulSoup(html, 'html.parser')
    rows = []
    for box in soup.find_all("div", class_="installation-box"):
        h3 = box.find("h3")
        paragraphs = [clean(p.get_text()) for p in box.find_all("p")]
        stare = program = None
        lines = []
        for i, t in enumerate(paragraphs):
            if t.startswith("Stare teleferic"):
                stare = after_label(t, "Stare teleferic")
            elif t.startswith("Orar de funcționare"):
                program = after_label(t, "Orar de funcționare").rstrip('; ').strip()
            elif t.startswith("Program") and program is None:
                # "Program:" form: the following <p> lines hold the day ranges
                lines = [l.rstrip('; ').strip() for l in paragraphs[i + 1:]]
                program = "; ".join(l for l in lines if l)
        if stare is None or not h3:
            continue
        rows.append([clean(h3.get_text()), stare, program or ""])
    return rows


def fetch(session, url):
    try:
        r = session.get(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'
        }, timeout=30)
        r.raise_for_status()
    except requests.RequestException as e:
        raise ScrapeError(f"{url}: {type(e).__name__}: {e}")
    return r.content


def scrape_data():
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    session.mount('http://', HTTPAdapter(max_retries=retries))
    session.mount('https://', HTTPAdapter(max_retries=retries))

    data, counts = [], []
    for name, url in PAGES:
        log(f"GET {url}")
        rows = parse_page(fetch(session, url))
        log(f"{name}: {len(rows)} installations")
        if not rows:
            raise ScrapeError(f"0 installations with 'Stare teleferic' on {url} (page layout changed?)")
        for r in rows:
            log(f"  {r}")
        data += rows
        counts.append(f"{len(rows)} {name}")
    return data, counts


def save_to_csv(data, file_name):
    df = pd.DataFrame(data, columns=["Instalatie", "Stare", "Program"])
    df.to_csv(file_name, index=False, encoding='utf-8-sig')


if __name__ == "__main__":
    try:
        data, counts = scrape_data()
        path = data_root + out_csv
        save_to_csv(data, path)
    except (ScrapeError, OSError) as e:
        print(f"instalatii-partie-bv: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"instalatii-partie-bv: {len(data)} installations ({', '.join(counts)}) -> {path}")

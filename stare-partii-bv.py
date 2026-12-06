data_root = 'data/local/BV/stare-partii/'
URL = 'https://www.brasovcity.ro/vino-la-ski/starea-partiilor-si-a-instalatiilor'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')

import os
import sys
from datetime import datetime

import requests
from bs4 import BeautifulSoup
import pandas as pd

DEBUG = os.environ.get('DEBUG') == '1'
SLOPE_COLS = ['Pârtie', 'Stare', 'Strat zăpadă', 'Temperatură', 'Starea zăpezii', 'Observații', 'Data actualizării']
LIFT_COLS = ['Tip transport', 'Funcțional', 'Observații', 'Data actualizării']


class ScrapeError(Exception):
    pass


def dbg(msg):
    if DEBUG:
        print(f'stare-partii-bv: {msg}', file=sys.stderr)


def txt(el):
    return el.get_text(' ', strip=True) if el else ''


def find_card(soup, title):
    for sec in soup.select('section.card'):
        h2 = sec.find('h2')
        if h2 and txt(h2) == title:
            return sec
    raise ScrapeError(f'section "{title}" not found')


def card_date(sec):
    """Card timestamp 'YYYY-MM-DD HH:MM:SS' -> 'DD.MM.YYYY'."""
    badge = sec.select_one('.card-header span.badge')
    raw = txt(badge)
    try:
        return datetime.strptime(raw[:10], '%Y-%m-%d').strftime('%d.%m.%Y')
    except ValueError:
        raise ScrapeError(f'bad timestamp "{raw}" in "{txt(sec.find("h2"))}"')


def field(box, label):
    """Value after '<strong>Label:</strong>' inside box."""
    for strong in box.find_all('strong'):
        if txt(strong).rstrip(':').strip() == label:
            return txt(strong.parent).replace(txt(strong), '', 1).strip()
    return ''


def parse_slopes(soup, title):
    sec = find_card(soup, title)
    date = card_date(sec)
    rows = []
    for box in sec.select('div.border.rounded-3'):
        h4 = box.find('h4')
        status = box.select_one('span.badge')
        if not h4 or not status:
            continue
        details = box.select_one('div.col-md-8')
        obs = ''
        if details:
            obs = ' '.join(t for t in (txt(c) for c in details.children if getattr(c, 'name', None) and c.name != 'h4') if t)
        rows.append([txt(h4), txt(status), field(box, 'Zăpadă'), field(box, 'Temperatură'), '', obs, date])
    if not rows:
        raise ScrapeError(f'0 rows in "{title}"')
    dbg(f'{title}: {len(rows)} slopes, date {date}')
    return pd.DataFrame(rows, columns=SLOPE_COLS)


def parse_lifts(soup):
    sec = find_card(soup, 'Starea instalațiilor de transport')
    date = card_date(sec)
    rows = []
    for item in sec.select('div[role=listitem]'):
        name, badge = txt(item.find('h3')), txt(item.select_one('span.badge'))
        if not name or not badge:
            continue
        ok = {'Funcționează': 'DA', 'Nu funcționează': 'NU'}.get(badge, badge)
        rows.append([name, ok, '', date])
    if not rows:
        raise ScrapeError('0 rows in "Starea instalațiilor de transport"')
    dbg(f'instalatii: {len(rows)} items, date {date}')
    return pd.DataFrame(rows, columns=LIFT_COLS)


def scrape(html):
    soup = BeautifulSoup(html, 'html.parser')
    return (parse_slopes(soup, 'Zona superioară'),
            parse_slopes(soup, 'Zona inferioară'),
            parse_lifts(soup))


def fetch(url):
    dbg(f'GET {url}')
    try:
        r = requests.get(url, headers={'User-Agent': UA}, timeout=30)
        r.raise_for_status()
    except requests.RequestException as e:
        raise ScrapeError(f'{type(e).__name__}: {str(e)[:150]}')
    dbg(f'HTTP {r.status_code}, {len(r.content)} bytes')
    return r.content


def main(url=URL):
    try:
        sup, inf, lifts = scrape(fetch(url))
    except ScrapeError as e:
        print(f'stare-partii-bv: {e}', file=sys.stderr)
        sys.exit(1)
    # All three parsed: now write.
    sup.to_csv(data_root + 'bv-zona_superioara.csv', index=False)
    inf.to_csv(data_root + 'bv-zona_inferioara.csv', index=False)
    lifts.to_csv(data_root + 'bv-instalatii_transport.csv', index=False)
    print(f'stare-partii-bv: {len(sup)}+{len(inf)} slopes, {len(lifts)} installations, '
          f'updated {lifts["Data actualizării"].iloc[0]}')


if __name__ == "__main__":
    main()

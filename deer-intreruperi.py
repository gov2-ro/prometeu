"""DEER planned outages (next 15 days) -> data/distributie-energie/deer-intreruperi.{csv,json}.
Source: public JSON API of the DEER outage map. DEBUG=1 prints progress on stderr."""
import os
import re
import sys

import pandas as pd
import requests

NAME = 'deer-intreruperi'
API = os.environ.get('DEER_API', 'https://outages.distributie-energie.ro/api')
ZONES = ['MN', 'TS', 'TN']
OUT = 'data/distributie-energie/deer-intreruperi'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Accept': 'application/json',
    'Origin': 'https://www.distributie-energie.ro',
    'Referer': 'https://www.distributie-energie.ro/',
}
DEBUG = bool(os.environ.get('DEBUG'))


def fail(reason):
    print(f'{NAME}: {reason}', file=sys.stderr)
    sys.exit(1)


def fetch(zona):
    url = f'{API}/scheduled/{zona}/0/15'
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        if r.status_code != 200:
            fail(f'{zona}: HTTP {r.status_code}')
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        fail(f'{zona}: {type(e).__name__}: {str(e)[:150]}')
    if not isinstance(data, list):
        fail(f'{zona}: response is not a list')
    if DEBUG:
        print(f'{NAME}: {url} -> {len(data)} items', file=sys.stderr)
    return data


rows = []
for zona in ZONES:
    for d in fetch(zona):
        rows.append({
            'NUMAR LUCRARE': d.get('id'),
            'SUCURSALA': d.get('sucursala') or '',
            'ADRESA': re.sub(r'\s*<br\s*/?>\s*', '; ', d.get('ansambluFunctional') or '').strip('; ').strip(),
            'DATA ÎNCEPERE': d.get('dataProgramareStart') or '',
            'DATA FINALIZARE': d.get('dataProgramareStop') or '',
            'DURATA': d.get('durataProgramare') or '',
            'zona': zona,
            'judet': d.get('judet') or '',
        })

if not rows:
    fail('0 rows in all zones, keeping old file')
cols = ['NUMAR LUCRARE', 'SUCURSALA', 'ADRESA', 'DATA ÎNCEPERE', 'DATA FINALIZARE', 'DURATA', 'zona', 'judet']
df = pd.DataFrame(rows, columns=cols)
df['_n'] = pd.to_numeric(df['NUMAR LUCRARE'], errors='coerce')
df = df.sort_values(['zona', '_n', 'NUMAR LUCRARE']).drop(columns='_n')
df.to_csv(OUT + '.csv', encoding='utf-8', index=False)
df.to_json(OUT + '.json', orient='records', lines=True)
counts = ', '.join(f'{z} {(df.zona == z).sum()}' for z in ZONES)
print(f'{NAME}: {len(df)} planned outages ({counts}) -> {OUT}.csv')

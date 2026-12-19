"""Erzeugt hinweise.txt: hilfreiche Hinweise für „Wer bin ich?“ – wofür eine Person bekannt ist.

Für jede Person aus personen.txt, bibliothek.txt und saisons.txt (deutscher Wikipedia-Artikel) wird bei Wikidata gesucht:
  * bekannte Werke: Songs/Alben (Interpret), Filme/Serien (Darsteller), Bücher (Autor), Regie, Komposition,
    Sendungen (Moderation), Sprechrollen, „bekannt für“ – sortiert nach Bekanntheit (Wikipedia-Sprachversionen)
  * Sportart, Vereine (die bekanntesten), Band/Gruppe
Nur Dinge mit deutschem Wikipedia-Artikel, damit die Namen auf Deutsch sind.
Jede Zeile: Artikel | Art:Titel; Art:Titel; … (Arten: musik, film, buch, regie, komp, sendung, stimme, werk, sport, verein, band)
Läuft als GitHub Action (siehe .github/workflows/hinweise.yml).
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict

UA = 'WerBinIchQuiz/1.0 (https://github.com/axelmundle/Quiz)'
PREFIX = '''PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX schema: <http://schema.org/>
'''
START = time.time()
BUDGET = 150 * 60


def fetch(url, timeout, q=None):
    data = None
    if q is not None:
        enc = urllib.parse.quote(q)
        if len(url) + len(enc) < 6000:
            url += ('&' if '?' in url else '?') + 'query=' + enc
        else:
            data = urllib.parse.urlencode({'query': q}).encode()
    hdr = {'User-Agent': UA, 'Accept': 'application/sparql-results+json'}
    if data:
        hdr['Content-Type'] = 'application/x-www-form-urlencoded'
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr), timeout=timeout) as r:
        return json.load(r)['results']['bindings']


def query(q):
    err = None
    for attempt in range(3):
        try:
            return fetch('https://qlever.cs.uni-freiburg.de/api/wikidata', 180, PREFIX + q)
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(8 * (attempt + 1))
    try:
        return fetch('https://query.wikidata.org/sparql?format=json', 90, PREFIX + q)
    except Exception as e:  # noqa: BLE001
        print('  Abfrage fehlgeschlagen:', err, e, flush=True)
        return []


def api(params, tries=5):
    url = 'https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({**params, 'format': 'json'})
    for a in range(tries):
        try:
            time.sleep(0.1)
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print('  API:', e, flush=True)
            time.sleep(4 * (a + 1))
    return {}


def titel_sammeln():
    out = []
    for f in ('personen.txt', 'bibliothek.txt', 'saisons.txt'):
        try:
            for raw in open(f, encoding='utf-8'):
                m = re.search(r'\bde:([^|\]]+)', raw)
                if m and not raw.lstrip().startswith('#'):
                    out.append(m.group(1).strip())
        except FileNotFoundError:
            pass
    seen, res = set(), []
    for t in out:
        if t not in seen:
            seen.add(t)
            res.append(t)
    return res


def qids(titel):
    """deutscher Artikeltitel -> Wikidata-ID (50 pro Anfrage)."""
    t2q = {}
    for i in range(0, len(titel), 50):
        teil = titel[i:i + 50]
        j = api({'action': 'wbgetentities', 'sites': 'dewiki', 'titles': '|'.join(teil), 'props': 'sitelinks', 'sitefilter': 'dewiki'})
        for q, ent in j.get('entities', {}).items():
            st = ent.get('sitelinks', {}).get('dewiki', {}).get('title')
            if st and q.startswith('Q'):
                t2q[st] = q
        if i % 2000 == 0:
            print(f'  IDs: {i}/{len(titel)}', flush=True)
    return t2q


ART = '?a schema:about ?w . ?a schema:isPartOf <https://de.wikipedia.org/> . ?a schema:name ?t . ?w wikibase:sitelinks ?sl .'
TEILE = [
    ('musik', '?w wdt:P175 ?p .'), ('film', '?w wdt:P161 ?p .'), ('sport', '?p wdt:P641 ?w .'), ('verein', '?p wdt:P54 ?w .'),
    ('sendung', '?w wdt:P371 ?p .'), ('buch', '?w wdt:P50 ?p .'), ('werk', '?p wdt:P800 ?w .'), ('band', '?p wdt:P463 ?w .'),
    ('stimme', '?w wdt:P725 ?p .'), ('regie', '?w wdt:P57 ?p .'), ('komp', '?w wdt:P86 ?p .'),
]


def main():
    titel = titel_sammeln()
    print(len(titel), 'Personen', flush=True)
    t2q = qids(titel)
    q2t = {q: t for t, q in t2q.items()}
    print(len(q2t), 'mit Wikidata-ID', flush=True)
    found = defaultdict(lambda: defaultdict(list))  # q -> art -> [(sl, titel)]
    ids = list(q2t)
    for art, muster in TEILE:
        for i in range(0, len(ids), 250):
            if time.time() - START > BUDGET:
                print('Zeit abgelaufen – schreibe, was da ist', flush=True)
                break
            werte = ' '.join('wd:' + q for q in ids[i:i + 250])
            rows = query(f'SELECT ?p ?t ?sl WHERE {{ VALUES ?p {{ {werte} }} {muster} {ART} }}')
            for b in rows:
                q = b['p']['value'].rsplit('/', 1)[-1]
                t = re.sub(r'\s*\([^)]*\)$', '', b['t']['value']).strip()
                found[q][art].append((int(b['sl']['value']), t))
            time.sleep(1)
        print(art, 'fertig', flush=True)
    lines = ['# Automatisch erzeugt von tools/hinweise.py (Daten: Wikidata). Artikel | Art:Titel; …', '']
    for q, arten in found.items():
        teile = []
        for art, lst in arten.items():
            lst = sorted(set(lst), reverse=True)
            n = 1 if art in ('sport', 'band') else 3 if art == 'verein' else 5
            teile += [f'{art}:{t}' for _, t in lst[:n]]
        if teile:
            lines.append(f'{q2t[q]} | ' + '; '.join(x.replace(';', ',').replace('|', '/') for x in teile))
    if len(lines) < 500:
        print('Zu wenige Ergebnisse – Datei bleibt unverändert.')
        sys.exit(1)
    with open('hinweise.txt', 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    print(len(lines) - 2, 'Personen mit Hinweisen geschrieben')


if __name__ == '__main__':
    main()

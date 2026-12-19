"""Erzeugt silhouetten.txt: echte Silhouetten mit deutschem Namen.

Quellen:
  * Tiere: PhyloPic (nur gemeinfreie Silhouetten), zugeordnet über die GBIF-Nummer der Tiere aus gegenstaende.txt
  * Bauwerke und Dinge: Silhouetten-Grafiken (SVG) von Wikimedia Commons

Vorgehen:
  1. Dateien aus den Silhouetten-Kategorien von Commons sammeln (Unterkategorien bis Tiefe 4)
  2. Über die strukturierten Daten („zeigt“, P180) herausfinden, was abgebildet ist (Wikidata-Objekt)
  3. Den deutschen Namen von Wikidata holen; Personen, Logos und Karten werden ausgelassen
Jede Zeile: Name | Commons-Datei | Wikidata-ID | Bekanntheit (Wikipedia-Sprachversionen)
Läuft als GitHub Action (siehe .github/workflows/silhouetten.yml).
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import deque

UA = 'WerBinIchQuiz/1.0 (https://github.com/axelmundle/Quiz)'
COMMONS = 'https://commons.wikimedia.org/w/api.php'
WIKIDATA = 'https://www.wikidata.org/w/api.php'
WURZELN = ['Silhouettes', 'Animal silhouettes', 'Silhouettes of animals', 'Silhouettes of objects', 'Silhouettes of vehicles',
           'Silhouettes of aircraft', 'Silhouettes of ships', 'Silhouettes of buildings', 'Silhouettes of plants', 'Silhouettes of tools',
           'Silhouettes of musical instruments', 'Silhouettes of birds', 'Silhouettes of insects', 'Silhouettes of dinosaurs', 'Silhouettes of fish']
NAME_SCHLECHT = {'Symbol', 'Logo', 'Diagramm', 'Piktogramm', 'Verkehrsschild', 'Pflanzen', 'Fahrzeug', 'Fischen', 'Blüte', 'Kuppel', 'Pyramide', 'Drache', 'Sunna',
                 'Goldener Bär', 'Goldener Löwe', 'David di Donatello', 'Golden Globe Award', 'Oscar', 'Telegatto', 'Compasso d’Oro', 'Bambi', 'Grammy Award'}
PREIS = re.compile(r'award|preis|trophäe|trophy|statuette|medaille', re.I)
SCHLECHT = re.compile(r'comparison|scale|size|diagram|profiles|symbol|sign|road|highway|mutcd|ornament|logo|map|karte|flag|wappen|coat.of.arms|icon.set|sprite|collage|people|person|man\b|woman|girl|boy|human|face|portrait|kiss|couple|dance|silhouettes', re.I)
SKIP_KAT = re.compile(r'people|persons|humans|men\b|women|children|faces|portraits|dancers|soldiers|sports|athletes|by artist|logos|maps|cities|skylines', re.I)
MAX_DATEIEN = 25000


def api(url, params, tries=6):
    qs = urllib.parse.urlencode({**params, 'format': 'json'})
    for a in range(tries):
        try:
            time.sleep(0.15)
            req = urllib.request.Request(url + '?' + qs, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print('  Wiederholung:', e, flush=True)
            time.sleep(5 * (a + 1))
    return {}


def sammeln():
    dateien, gesehen = {}, set()
    q = deque((w, 0) for w in WURZELN)
    while q and len(dateien) < MAX_DATEIEN:
        kat, tiefe = q.popleft()
        if kat in gesehen:
            continue
        gesehen.add(kat)
        cont = {}
        for _ in range(40):
            j = api(COMMONS, {'action': 'query', 'list': 'categorymembers', 'cmtitle': 'Category:' + kat, 'cmtype': 'file|subcat',
                              'cmlimit': 500, 'cmprop': 'ids|title|type', **cont})
            for m in j.get('query', {}).get('categorymembers', []):
                t = m['title']
                if m.get('type') == 'subcat':
                    name = t.split(':', 1)[1]
                    if tiefe < 4 and not SKIP_KAT.search(name):
                        q.append((name, tiefe + 1))
                elif t.lower().endswith('.svg') and 'silhouette' in t.lower() and not SCHLECHT.search(t):
                    dateien[m['pageid']] = t.split(':', 1)[1]
            if 'continue' not in j:
                break
            cont = j['continue']
    print(len(dateien), 'Dateien gesammelt aus', len(gesehen), 'Kategorien', flush=True)
    return dateien


def zeigt(dateien):
    """Datei -> Wikidata-ID über die strukturierten Daten (P180 „zeigt“)."""
    ids = list(dateien)
    out = {}
    for i in range(0, len(ids), 50):
        j = api(COMMONS, {'action': 'wbgetentities', 'ids': '|'.join('M%d' % p for p in ids[i:i + 50]), 'props': 'claims'})
        for mid, ent in j.get('entities', {}).items():
            st = (ent.get('statements') or ent.get('claims') or {}).get('P180', [])
            if len(st) != 1:  # genau ein abgebildetes Ding, sonst ist es eine Sammlung
                continue
            v = st[0].get('mainsnak', {}).get('datavalue', {}).get('value', {})
            if v.get('id'):
                out[int(mid[1:])] = v['id']
    print(len(out), 'Dateien mit genau einem abgebildeten Objekt', flush=True)
    return out


def namen(qids):
    info = {}
    qids = sorted(set(qids))
    for i in range(0, len(qids), 50):
        j = api(WIKIDATA, {'action': 'wbgetentities', 'ids': '|'.join(qids[i:i + 50]), 'props': 'labels|claims|sitelinks', 'languages': 'de'})
        for q, ent in j.get('entities', {}).items():
            lab = ent.get('labels', {}).get('de', {}).get('value', '')
            p31 = [s.get('mainsnak', {}).get('datavalue', {}).get('value', {}).get('id') for s in ent.get('claims', {}).get('P31', [])]
            if not lab or 'Q5' in p31 or 'dewiki' not in ent.get('sitelinks', {}):
                continue
            info[q] = (lab, len(ent.get('sitelinks', {})))
    return info


def phylopic():
    """Tiere aus gegenstaende.txt -> GBIF-Nummer (Wikidata P846) -> gemeinfreie PhyloPic-Silhouette."""
    tiere = []
    try:
        for raw in open('gegenstaende.txt', encoding='utf-8'):
            p = [x.strip() for x in raw.split('|')]
            if raw.startswith('#') or len(p) < 5:
                continue
            if p[1] in ('Säugetiere', 'Vögel', 'Fische', 'Insekten', 'Reptilien & Amphibien'):
                tiere.append((p[0], p[4], int(p[3]) if p[3].isdigit() else 5))
    except FileNotFoundError:
        return {}
    tiere.sort(key=lambda t: t[2])
    tiere = tiere[:2500]
    gbif = {}
    for i in range(0, len(tiere), 50):
        j = api(WIKIDATA, {'action': 'wbgetentities', 'ids': '|'.join(t[1] for t in tiere[i:i + 50]), 'props': 'claims|sitelinks'})
        for q, ent in j.get('entities', {}).items():
            st = ent.get('claims', {}).get('P846', [])
            v = st[0].get('mainsnak', {}).get('datavalue', {}).get('value') if st else None
            if v:
                gbif[q] = (str(v), len(ent.get('sitelinks', {})))
    print(len(gbif), 'Tiere mit GBIF-Nummer', flush=True)
    try:
        with urllib.request.urlopen(urllib.request.Request('https://api.phylopic.org/', headers={'User-Agent': UA}), timeout=60) as r:
            build = json.load(r).get('build')
    except Exception as e:  # noqa: BLE001
        print('PhyloPic nicht erreichbar:', e, flush=True)
        return {}
    out, fehler = {}, 0
    for name, q, stufe in tiere:
        if q not in gbif:
            continue
        g, sl = gbif[q]
        url = f'https://api.phylopic.org/resolve/gbif.org/species/{g}?build={build}&embed_primaryImage=true'
        try:
            time.sleep(0.2)
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30) as r:
                node = json.load(r)
            img = (node.get('_embedded') or {}).get('primaryImage')
            if not img:
                href = (node.get('_links', {}).get('primaryImage') or {}).get('href')
                if not href:
                    continue
                with urllib.request.urlopen(urllib.request.Request('https://api.phylopic.org' + href + ('&' if '?' in href else '?') + f'build={build}', headers={'User-Agent': UA}), timeout=30) as r:
                    img = json.load(r)
            lic = (img.get('_links', {}).get('license') or {}).get('href', '')
            if 'publicdomain' not in lic:
                continue
            files = img.get('_links', {}).get('rasterFiles') or []
            best = None
            for f in files:
                try:
                    w = int(str(f.get('sizes', '0x0')).split('x')[0])
                except ValueError:
                    w = 0
                if w <= 1100 and (best is None or w > best[0]):
                    best = (w, f.get('href'))
            if best and best[1]:
                out[q] = (name, best[1], sl)
        except Exception as e:  # noqa: BLE001
            fehler += 1
            if fehler <= 5:
                print('  PhyloPic:', name, e, flush=True)
    print(len(out), 'gemeinfreie Tier-Silhouetten von PhyloPic', flush=True)
    return out


def main():
    tiere = phylopic()
    dateien = sammeln()
    d2q = zeigt(dateien) if dateien else {}
    info = namen(d2q.values())
    beste = dict(tiere)
    for pid, q in d2q.items():
        if q not in info:
            continue
        name, sl = info[q]
        if re.search(r'\d', name) or len(name) > 30 or name in NAME_SCHLECHT or PREIS.search(name) or name.lower() in ('silhouette', 'schattenriss', 'umriss') or sl < 25:
            continue
        f = dateien[pid]
        alt = beste.get(q)
        if alt is None or (not alt[1].startswith('http') and len(f) < len(alt[1])):  # kürzerer Dateiname = meist die schlichtere Grafik
            beste[q] = (name, f, sl)
    zeilen = sorted(beste.items(), key=lambda kv: -kv[1][2])
    if len(zeilen) < 40:
        print(len(zeilen), 'Silhouetten – zu wenige, Datei bleibt unverändert.')
        sys.exit(1)
    with open('silhouetten.txt', 'w', encoding='utf-8') as fh:
        fh.write('# Automatisch erzeugt von tools/silhouetten.py (Grafiken: Wikimedia Commons, Lizenz je Datei; Namen: Wikidata).\n')
        fh.write('# Name | Commons-Datei | Wikidata-ID | Bekanntheit\n')
        for q, (name, f, sl) in zeilen:
            fh.write(f'{name} | {f} | {q} | {sl}\n')
    print(len(zeilen), 'Silhouetten geschrieben')


if __name__ == '__main__':
    main()

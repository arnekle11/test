#!/usr/bin/env python3
"""Seznam vseh hišnih številk v občini Idrija iz GURS Registra prostorskih enot
(zrcalo https://github.com/stefanb/gurs-rpe, CC-BY 4.0, Geodetska uprava RS).

HS.csv ima nove identifikatorje (EID), poligoni/ulice pa stare (MID), zato:
  - občina, naselje, pošta: točka hišne številke v poligonu,
  - ime ulice: za vsak EID_ULICA glasovanje "najbližja ulica v istem naselju" čez vse njegove hišne številke.

Uporaba: python3 naslovi_iz_gurs.py <pot/do/gurs-rpe/data> > naslovi.csv
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

from shapely.geometry import Point, shape
from shapely.strtree import STRtree

OBCINA = 'Idrija'


def geo(pot):
    with open(pot, encoding='utf-8-sig') as f:
        return json.load(f)['features']


def main(data):
    ob = next(f for f in geo(os.path.join(data, 'OB.geojson')) if f['properties']['OB_UIME'] == OBCINA)
    obpol = shape(ob['geometry'])
    ob_mid = ob['properties']['OB_MID']

    naselja = [(shape(f['geometry']), f['properties']) for f in geo(os.path.join(data, 'NA.geojson'))
               if f['properties']['OB_MID'] == ob_mid]
    poste = [(shape(f['geometry']), f['properties']) for f in geo(os.path.join(data, 'PT.geojson'))]
    poste = [(g, p) for g, p in poste if g.intersects(obpol)]
    ulice = [(shape(f['geometry']), f['properties']) for f in geo(os.path.join(data, 'UL.geojson'))
             if f['properties']['OB_MID'] == ob_mid]
    ul_po_naselju = defaultdict(list)
    for g, p in ulice:
        ul_po_naselju[p['NA_MID']].append((g, p))

    minx, miny, maxx, maxy = obpol.bounds
    hs = []
    with open(os.path.join(data, 'HS.csv'), encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            x, y = float(r['X']), float(r['Y'])
            if not (minx <= x <= maxx and miny <= y <= maxy):
                continue
            pt = Point(x, y)
            if not obpol.contains(pt):
                continue
            na = next((p for g, p in naselja if g.contains(pt)), None)
            pt_ = next((p for g, p in poste if g.contains(pt)), None)
            hs.append((r, pt, na, pt_))

    # EID_ULICA -> ime ulice (glasovanje najbližje ulice v istem naselju)
    glasovi = defaultdict(Counter)
    for r, pt, na, _ in hs:
        if r['EID_ULICA'] and na and ul_po_naselju.get(na['NA_MID']):
            g, p = min(ul_po_naselju[na['NA_MID']], key=lambda u: u[0].distance(pt))
            glasovi[r['EID_ULICA']][p['UL_UIME']] += 1
    ime_ulice = {eid: c.most_common(1)[0][0] for eid, c in glasovi.items()}

    vrstice = []
    for r, pt, na, po in hs:
        stevilka = r['HS_STEVILKA'] + (r['HS_DODATEK'] or '')
        naselje = na['NA_UIME'] if na else ''
        ulica = ime_ulice.get(r['EID_ULICA'], '') if r['EID_ULICA'] else ''
        posta = f"{po['PT_ID']} {po['PT_UIME']}" if po else ''
        naslov = f"{ulica or naselje} {stevilka}, {posta or naselje}"
        vrstice.append([naslov, ulica, stevilka, naselje, posta, f'{pt.y:.7f}', f'{pt.x:.7f}', r['EID_HISNA_STEVILKA']])

    vrstice.sort(key=lambda v: (v[3], v[1], int(''.join(c for c in v[2] if c.isdigit()) or 0), v[2]))
    w = csv.writer(sys.stdout)
    w.writerow(['naslov', 'ulica', 'hisna_stevilka', 'naselje', 'posta', 'lat', 'lon', 'eid'])
    w.writerows(vrstice)
    print(f'{len(vrstice)} hišnih številk, {len(naselja)} naselij, {len(ime_ulice)} ulic', file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1])

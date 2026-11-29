#!/usr/bin/env python3
"""Iz izvlečka OpenStreetMap (slovenia.osm.pbf) izlušči vse hišne številke v občini Idrija.

Uporaba: python3 naslovi_iz_osm.py slovenia.osm.pbf > naslovi.csv
Izhod: CSV z naslov,ulica,hisna_stevilka,posta,kraj,lat,lon,osm_id
"""
import csv
import sys

import osmium
from osmium.geom import WKBFactory  # noqa: F401  (preveri, da je geom na voljo)

OBCINA = 'Občina Idrija'


class Meja(osmium.SimpleHandler):
    """Najprej poišče mejo občine (relacija admin_level=8)."""
    def __init__(self):
        super().__init__()
        self.wkb = None
        self.fab = osmium.geom.WKBFactory()

    def area(self, a):
        t = a.tags
        if t.get('boundary') == 'administrative' and t.get('name') in (OBCINA, 'Idrija') and t.get('admin_level') == '8':
            self.wkb = self.fab.create_multipolygon(a)


class Naslovi(osmium.SimpleHandler):
    def __init__(self, poligon):
        super().__init__()
        self.pol = poligon
        self.out = {}

    def _dodaj(self, oid, tags, lat, lon):
        hs = tags.get('addr:housenumber')
        if not hs:
            return
        from shapely.geometry import Point
        if not self.pol.contains(Point(lon, lat)):
            return
        ulica = tags.get('addr:street') or tags.get('addr:place') or ''
        kraj = tags.get('addr:city') or tags.get('addr:place') or ''
        posta = tags.get('addr:postcode') or ''
        kos = f'{ulica} {hs}'.strip()
        konec = ' '.join(x for x in (posta, kraj) if x)
        naslov = f'{kos}, {konec}' if konec and konec != ulica else f'{kos}, Idrija'
        self.out.setdefault(naslov, [naslov, ulica, hs, posta, kraj, f'{lat:.6f}', f'{lon:.6f}', oid])

    def node(self, n):
        if 'addr:housenumber' in n.tags and n.location.valid():
            self._dodaj(f'n{n.id}', n.tags, n.location.lat, n.location.lon)

    def area(self, a):
        if 'addr:housenumber' not in a.tags:
            return
        try:
            from shapely import wkb
            c = wkb.loads(osmium.geom.WKBFactory().create_multipolygon(a), hex=True).representative_point()
        except Exception:
            return
        self._dodaj(('w' if a.from_way() else 'r') + str(a.orig_id()), a.tags, c.y, c.x)


def main(pbf):
    from shapely import wkb
    m = Meja()
    m.apply_file(pbf, locations=True)
    if not m.wkb:
        sys.exit('Meje občine Idrija ni v datoteki.')
    pol = wkb.loads(m.wkb, hex=True)
    h = Naslovi(pol)
    h.apply_file(pbf, locations=True)
    w = csv.writer(sys.stdout)
    w.writerow(['naslov', 'ulica', 'hisna_stevilka', 'posta', 'kraj', 'lat', 'lon', 'osm_id'])
    for r in sorted(h.out.values(), key=lambda r: (r[4], r[1], int(''.join(c for c in r[2] if c.isdigit()) or 0), r[2])):
        w.writerow(r)
    print(f'{len(h.out)} naslovov', file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1])

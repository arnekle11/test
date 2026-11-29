#!/usr/bin/env python3
"""Množični zagon barve fasade za vse naslove v naslovi.csv.

- obdeluje po paketih (privzeto 25 naslovov), po vsakem paketu doda vrstice v barve.csv in naredi commit + push,
- ob ponovnem zagonu preskoči že obdelane naslove,
- ustavi se, ko zaporedoma pade N naslovov (Google zavrača) ali ko preteče --minut.

Uporaba: python3 idrija/pozeni.py [--paket 25] [--minut 110] [--brez-push]
"""
import argparse
import csv
import os
import subprocess
import sys
import time

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPA = os.path.join(KOREN, 'idrija')
NASLOVI = os.path.join(MAPA, 'naslovi.csv')
BARVE = os.path.join(MAPA, 'barve.csv')
REZ = os.path.join(KOREN, 'rezultati')
REZ_CSV = os.path.join(REZ, 'rezultati.csv')
POLJA = ['naslov', 'hex', 'zanesljivo', 'opis', 'lat', 'lon', 'street_view', 'cas']


def preberi(pot):
    if not os.path.exists(pot):
        return []
    with open(pot, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def sv_povezave():
    return {r['naslov']: r for r in preberi(REZ_CSV)}


def git(*a):
    return subprocess.run(['git', '-C', KOREN, *a], capture_output=True, text=True)


def push(sporocilo, brez_push):
    git('add', 'idrija/barve.csv')
    if git('diff', '--cached', '--quiet').returncode == 0:
        return
    git('commit', '-q', '-m', sporocilo + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n'
        'Claude-Session: https://claude.ai/code/session_01Hc4U2CAj4ZWLna5NHbr2dk')
    if brez_push:
        return
    veja = git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
    for i in range(4):
        if git('push', '-q', '-u', 'origin', veja).returncode == 0:
            return
        time.sleep(2 ** (i + 1))
    print('  ! push ni uspel (poskusim ob naslednjem paketu)', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--paket', type=int, default=25)
    ap.add_argument('--minut', type=float, default=110)
    ap.add_argument('--max-napak', type=int, default=15)
    ap.add_argument('--brez-push', action='store_true')
    o = ap.parse_args()

    vsi = preberi(NASLOVI)
    koord = {r['naslov']: r for r in vsi}
    ze = {r['naslov'] for r in preberi(BARVE)}
    ostali = [r['naslov'] for r in vsi if r['naslov'] not in ze]
    print(f'{len(vsi)} naslovov, obdelanih {len(ze)}, ostane {len(ostali)}', flush=True)
    if not os.path.exists(BARVE):
        with open(BARVE, 'w', newline='', encoding='utf-8') as f:
            csv.writer(f).writerow(POLJA)

    zacetek = time.time()
    zaporedne_napake = 0
    env = dict(os.environ)
    ukaz = ['node', os.path.join(KOREN, 'fasada.js'), '--tiho']
    if sys.platform.startswith('linux') and not env.get('DISPLAY'):
        ukaz = ['xvfb-run', '-a', '-s', '-screen 0 1920x1080x24', *ukaz]

    for i in range(0, len(ostali), o.paket):
        if (time.time() - zacetek) / 60 > o.minut:
            print('čas potekel – nadaljuj z novim zagonom', flush=True)
            return
        paket = ostali[i:i + o.paket]
        t0 = time.time()
        vhod = [f"{n}|{koord[n]['lat']}|{koord[n]['lon']}" for n in paket]
        p = subprocess.run([*ukaz, *vhod], capture_output=True, text=True, cwd=KOREN, timeout=60 * 60)
        sv = sv_povezave()
        vrstice, ok = [], 0
        rezultat = {}
        for line in p.stdout.splitlines():
            if ': ' in line:
                n, h = line.rsplit(': ', 1)
                rezultat[n] = h.strip()
        for n in paket:
            h = rezultat.get(n, 'napaka')
            r = sv.get(n, {})
            k = koord.get(n, {})
            zan = 'da' if (h.startswith('#') and 'fasade' in r.get('opis', '')) else ('ne' if h.startswith('#') else '')
            vrstice.append([n, h, zan, r.get('opis', ''), k.get('lat', ''), k.get('lon', ''), r.get('street_view', ''),
                            time.strftime('%Y-%m-%d %H:%M')])
            if h.startswith('#'):
                ok += 1
                zaporedne_napake = 0
            else:
                zaporedne_napake += 1
        with open(BARVE, 'a', newline='', encoding='utf-8') as f:
            csv.writer(f).writerows(vrstice)
        # posnetki zasedajo prostor – obdrži samo CSV
        for fn in os.listdir(REZ) if os.path.isdir(REZ) else []:
            if fn.endswith('.png'):
                os.remove(os.path.join(REZ, fn))
        skupaj = len(ze) + i + len(paket)
        print(f'{time.strftime("%H:%M")} paket {i // o.paket + 1}: {ok}/{len(paket)} uspešnih, '
              f'{(time.time() - t0) / len(paket):.0f} s/naslov, skupaj {skupaj}/{len(vsi)}', flush=True)
        push(f'Idrija: barve fasad {skupaj}/{len(vsi)}', o.brez_push)
        if zaporedne_napake >= o.max_napak:
            print(f'USTAVLJENO: {zaporedne_napake} zaporednih napak – Google verjetno zavrača zahteve.', flush=True)
            # zadnje neuspele odstrani, da se ob naslednjem zagonu ponovijo
            vse = preberi(BARVE)
            while vse and not vse[-1]['hex'].startswith('#'):
                vse.pop()
            with open(BARVE, 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=POLJA)
                w.writeheader()
                w.writerows(vse)
            push(f'Idrija: ustavljeno pri {len(vse)}/{len(vsi)} (Google zavrača)', o.brez_push)
            sys.exit(3)
    print('KONEC', flush=True)


if __name__ == '__main__':
    main()

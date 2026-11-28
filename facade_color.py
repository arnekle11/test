#!/usr/bin/env python3
"""Vrne barvo fasade hiše (hex) iz Google Street View.

Uporaba:
    export GOOGLE_MAPS_API_KEY=...
    python facade_color.py "Slovenska cesta 1, Ljubljana"
    python facade_color.py -f naslovi.txt -o rezultati.csv

Postopek:
  1. Geocoding API: naslov -> koordinate hiše.
  2. Street View metadata: najbližja panorama (pozicija kamere).
  3. Izračun smeri (heading) od kamere proti hiši, da slika gleda naravnost v fasado.
  4. Street View Static API: prenos slike.
  5. Iz osrednjega dela slike odstrani nebo, rastlinje, ceste in temne sence/okna,
     nato s k-means poišče prevladujočo barvo -> hex.
"""

import argparse
import csv
import math
import os
import re
import sys
from io import BytesIO

import numpy as np
import requests
from PIL import Image

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
META_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"
IMAGE_URL = "https://maps.googleapis.com/maps/api/streetview"


# ---------------------------------------------------------------- Google API

def geocode(address, key):
    r = requests.get(GEOCODE_URL, params={"address": address, "key": key}, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get("status") != "OK":
        raise RuntimeError(f"Geocoding ni uspel: {data.get('status')} {data.get('error_message', '')}")
    res = data["results"][0]
    loc = res["geometry"]["location"]
    return loc["lat"], loc["lng"], res.get("formatted_address", address)


def streetview_metadata(lat, lng, key, radius=60):
    r = requests.get(
        META_URL,
        params={"location": f"{lat},{lng}", "radius": radius, "source": "outdoor", "key": key},
        timeout=20,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("status") != "OK":
        raise RuntimeError(f"Ni Street View panorame v bližini: {data.get('status')}")
    loc = data["location"]
    return loc["lat"], loc["lng"], data.get("pano_id"), data.get("date")


def bearing(lat1, lng1, lat2, lng2):
    """Smer (0-360°, 0 = sever) od točke 1 proti točki 2."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lng2 - lng1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def fetch_image(pano_id, heading, key, fov=60, pitch=8, size="640x640"):
    r = requests.get(
        IMAGE_URL,
        params={
            "pano": pano_id,
            "heading": f"{heading:.1f}",
            "fov": fov,
            "pitch": pitch,
            "size": size,
            "key": key,
        },
        timeout=30,
    )
    r.raise_for_status()
    return Image.open(BytesIO(r.content)).convert("RGB")


# ---------------------------------------------------------- analiza barve

def _rgb_to_hsv(arr):
    """arr: (N,3) float 0-1 -> (N,3) h[0-360), s, v."""
    r, g, b = arr[:, 0], arr[:, 1], arr[:, 2]
    mx, mn = arr.max(1), arr.min(1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rm = m & (mx == r)
    gm = m & (mx == g) & ~rm
    bm = m & ~rm & ~gm
    h[rm] = (60 * ((g[rm] - b[rm]) / d[rm])) % 360
    h[gm] = 60 * ((b[gm] - r[gm]) / d[gm]) + 120
    h[bm] = 60 * ((r[bm] - g[bm]) / d[bm]) + 240
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return np.stack([h, s, mx], 1)


def _kmeans(x, k, iters=25, seed=0):
    rng = np.random.default_rng(seed)
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(iters):
        lab = ((x[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        new = np.array([x[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
        if np.allclose(new, c):
            break
        c = new
    return c, lab


def facade_color(img, k=5):
    """Vrne (hex, delež) prevladujoče barve fasade na sliki."""
    w, h = img.size
    # osrednji del: fasada je praviloma v sredini, nad cesto in pod nebom
    crop = img.crop((int(w * 0.2), int(h * 0.15), int(w * 0.8), int(h * 0.7)))
    crop.thumbnail((200, 200))
    px = np.asarray(crop, dtype=np.float64).reshape(-1, 3) / 255.0
    hsv = _rgb_to_hsv(px)
    H, S, V = hsv[:, 0], hsv[:, 1], hsv[:, 2]

    sky = (H > 180) & (H < 250) & (S > 0.12) & (V > 0.55)       # modro nebo
    overcast = (S < 0.06) & (V > 0.93)                          # belo/oblačno nebo
    veg = (H > 65) & (H < 165) & (S > 0.18) & (V > 0.12)        # zelenje
    dark = V < 0.18                                             # okna, sence
    keep = ~(sky | veg | dark | overcast)
    if keep.sum() < 50:            # premalo pikslov -> uporabi vse razen temnih
        keep = ~dark
    sel = px[keep]

    k = min(k, len(sel))
    centers, lab = _kmeans(sel, k)
    counts = np.bincount(lab, minlength=k)
    best = counts.argmax()
    # mediana v izbranem gruči je robustnejša od povprečja
    rgb = np.median(sel[lab == best], axis=0)
    rgb = np.clip(np.round(rgb * 255), 0, 255).astype(int)
    hexcol = "#{:02X}{:02X}{:02X}".format(*rgb)
    return hexcol, counts[best] / counts.sum()


# ---------------------------------------------------------------- glavno

def process(address, key, save_dir=None):
    lat, lng, formatted = geocode(address, key)
    plat, plng, pano, date = streetview_metadata(lat, lng, key)
    heading = bearing(plat, plng, lat, lng)
    img = fetch_image(pano, heading, key)
    hexcol, share = facade_color(img)
    path = None
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        slug = re.sub(r"[^\w]+", "_", address).strip("_")[:60]
        path = os.path.join(save_dir, f"{slug}.jpg")
        img.save(path, quality=90)
    return {
        "naslov": address,
        "najden_naslov": formatted,
        "hex": hexcol,
        "zanesljivost": f"{share:.0%}",
        "datum_posnetka": date or "",
        "heading": f"{heading:.0f}",
        "slika": path or "",
    }


def main():
    ap = argparse.ArgumentParser(description="Barva fasade iz Google Street View (hex).")
    ap.add_argument("naslov", nargs="*", help="naslov hiše (lahko več)")
    ap.add_argument("-f", "--file", help="datoteka z naslovi, en na vrstico")
    ap.add_argument("-o", "--out", help="zapiši rezultate v CSV")
    ap.add_argument("--key", default=os.environ.get("GOOGLE_MAPS_API_KEY"), help="Google Maps API ključ")
    ap.add_argument("--slike", default="slike", help="mapa za shranjene posnetke (za preverjanje)")
    a = ap.parse_args()

    if not a.key:
        sys.exit("Manjka API ključ: nastavi GOOGLE_MAPS_API_KEY ali uporabi --key.")
    addrs = list(a.naslov)
    if a.file:
        with open(a.file, encoding="utf-8") as fh:
            addrs += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if not addrs:
        ap.error("podaj vsaj en naslov")

    rows = []
    for ad in addrs:
        try:
            r = process(ad, a.key, a.slike)
            print(f"{r['hex']}  {ad}  (zanesljivost {r['zanesljivost']}, posnetek {r['datum_posnetka']}, slika: {r['slika']})")
        except Exception as e:  # noqa: BLE001
            r = {"naslov": ad, "hex": "", "napaka": str(e)}
            print(f"NAPAKA  {ad}: {e}", file=sys.stderr)
        rows.append(r)

    if a.out:
        fields = ["naslov", "najden_naslov", "hex", "zanesljivost", "datum_posnetka", "heading", "slika", "napaka"]
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"Rezultati zapisani v {a.out}")


if __name__ == "__main__":
    main()

# Barva fasade – samodejno

Program `fasada.js` naredi korake iz vmesnika **Barva fasade** (`vmesnik/index.html`, kopija artefakta) namesto tebe:

1. naslov vpiše v polje **Naslov** v vmesniku in vzame povezavo »Odpri na Google Maps«,
2. odpre Google Maps, na kartici naslova klikne **Street View** (Google kamero sam obrne proti hiši),
3. posname sredino pogleda (fasado) in posnetek naloži v vmesnik,
4. prebere barvo, ki jo izračuna vmesnik, in klikne **Shrani**.

## Namestitev (enkrat)

```
npm install
npx playwright install chromium
```

## Za agente (minimalni izpis)

```
node barva.js "Trubarjeva cesta 10, Ljubljana" "Glavni trg 1, Maribor"
```
```
Trubarjeva cesta 10, Ljubljana: #B6A892
Glavni trg 1, Maribor: #8D7C67
```

Ena vrstica na naslov, nič drugega (pri neuspehu `naslov: napaka`, izhodna koda 1).
Naslove sprejme tudi po vrsticah na standardnem vhodu. Na Linuxu brez zaslona sam uporabi `xvfb-run`.

## Uporaba (podroben izpis)

```
node fasada.js "Slovenska cesta 50, Ljubljana"
node fasada.js -f naslovi.txt                  # več naslovov, eden na vrstico
node fasada.js --slika moj_posnetek.png "naslov"         # brez Google Maps, s svojo sliko
```

Izpis:

```
▶ Slovenska cesta 50, Ljubljana
  1. vpisano v vmesnik, povezava: https://www.google.com/maps/search/?api=1&query=...
  2. hiša na 46.0553892, 14.5052244
  3. Street View: 15 m od hiše, smer 93° → rezultati/Slovenska_cesta_50_Ljubljana_streetview.png
  4. BARVA FASADE: #......  (Prevladujoča barva, .. % fasade)
     preveri sam: https://www.google.com/maps/@...,3a,...
```

## Kako preveriš, da deluje

V mapi `rezultati/` za vsak naslov:

- `*_streetview.png` – izrez, iz katerega je izračunana barva,
- `*_streetview_cel.png` – cel pogled Street View,
- `*_vmesnik.png` – vmesnik z vzorcem barve in hex kodo,
- `rezultati.csv` – naslov, hex, opis in **povezava na isti Street View pogled**.

Odpri povezavo, poglej fasado, nato posnetek (`*_streetview.png`) ročno prilepi v vmesnik
(artefakt): dobiti moraš isto hex kodo, ki jo je izpisal program.

## Opombe

- Brskalnik se odpre **z oknom**: Google brskalniku brez okna (headless) ne da panorame in pogled ostane črn.
  Na strežniku brez zaslona zaženi z `xvfb-run -a node fasada.js "naslov"`.
- Upoštevajo se samo Googlovi Street View posnetki, ne 360° fotografije uporabnikov (npr. notranjost lokalov).
- Če fasado zakrivajo drevesa ali avto, je barva lahko napačna – zato je v `rezultati/` vedno posnetek in povezava za preverjanje;
  v vmesniku lahko klikneš drugo barvo iz palete ali na sliko.

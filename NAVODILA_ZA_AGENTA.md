# Navodila za agenta: barva fasade iz naslova

Tvoja naloga: za podani naslov ugotovi barvo fasade s programom `barva.js` iz repozitorija
`arnekle11/test` (veja `claude/festive-volta-lgp8a8`). Uporabniku odgovori **samo** z izpisom
programa, npr. `Trubarjeva cesta 10, Ljubljana: #B6A892`, brez razlage.

## 1. Pridobi program
```
git clone -b claude/festive-volta-lgp8a8 https://github.com/arnekle11/test barva-fasade
cd barva-fasade
```
Če je repozitorij že v sessionu: `git fetch origin claude/festive-volta-lgp8a8 && git checkout claude/festive-volta-lgp8a8`.
Če dostopa ni, ga dodaj (v Claude Code oblaku: orodje `add_repo`, owner `arnekle11`, repo `test`).

## 2. Zaženi
```
node barva.js "NASLOV"
```
Več naslovov: `node barva.js "naslov 1" "naslov 2"`. En klic traja ~30 s na naslov.
Izpis je ena vrstica na naslov: `naslov: #HEX` ali `naslov: napaka`. Izhodna koda 0 = vse uspelo.

## 3. Če ne dela
- `Cannot find module 'playwright'` → `npm install && npx playwright install chromium`, nato ponovi.
  (V Claude Code oblaku je Playwright že nameščen – tam NE poganjaj `npx playwright install`.)
- Vedno `napaka` → najverjetneje omrežje blokira Google. Preveri:
  `curl -s -o /dev/null -w '%{http_code}\n' https://www.google.com/maps` (mora biti 200 ali 302).
  V Claude Code oblaku session zaženi v okolju **test (Google Maps)**, ali pa okolju dovoli te strežnike:
  ```
  www.google.com consent.google.com maps.gstatic.com www.gstatic.com fonts.gstatic.com
  maps.googleapis.com streetviewpixels-pa.googleapis.com streetviewpixels-pa.clients6.google.com
  khms0.googleapis.com khms1.googleapis.com lh3.googleusercontent.com lh5.googleusercontent.com
  geo0.ggpht.com geo1.ggpht.com geo2.ggpht.com geo3.ggpht.com apis.google.com ogs.google.com play.google.com
  ```
- Na Linuxu brez zaslona program sam uporabi `xvfb-run` (mora biti nameščen). Ne zaganjaj z
  `--skrito`/headless: Google brskalniku brez okna ne da Street View slike.
- Za razlog napake zaženi podrobno različico: `node fasada.js "NASLOV"`.

## Kako deluje (za razumevanje, ne za izpis)
Program naslov vpiše v vmesnik `vmesnik/index.html`, odpre Google Maps, klikne »Street View«
(kamera je obrnjena proti hiši), posname sredino pogleda in iz posnetka vmesnik izračuna
prevladujočo barvo fasade (izloči nebo, rastlinje in temne dele). Posnetki za ročno preverjanje
so v mapi `rezultati/` (`*_streetview.png`, `*_vmesnik.png`, `rezultati.csv` s povezavo na Street View).
Če fasado zakrivajo drevesa, je barva lahko napačna.

# Barva fasade iz Street View

## Brez API ključa: `fasada.html`
Odpri `fasada.html` v brskalniku (dvoklik na datoteko).
1. Vpiši naslov in klikni **Odpri Street View**. Naslov se poišče na OpenStreetMap, nato se odpre Google Street View na tem mestu.
2. Posnemi del fasade (Win+Shift+S / Cmd+Ctrl+Shift+4), se vrni na stran in pritisni Ctrl+V.
3. Prikaže se prevladujoča barva v hex. S klikom na sliko odčitaš barvo na točno določenem mestu.
4. **Shrani** jo doda na seznam, ki ga lahko preneseš kot CSV.

## S ključem (samodejno): `facade_color.py`

Vpišeš naslov, program poišče hišo na Google Street View, obrne kamero proti njej in vrne barvo fasade v hex.

## Namestitev
```
pip install -r requirements.txt
export GOOGLE_MAPS_API_KEY=tvoj_kljuc
```
V Google Cloud Console vklopi **Geocoding API** in **Street View Static API** (za to je potreben račun z vklopljenim obračunavanjem; mesečni brezplačni kredit pokrije veliko poizvedb).

## Uporaba
```
python facade_color.py "Prešernov trg 1, Ljubljana"
python facade_color.py -f naslovi.txt -o rezultati.csv
```
Vsak posnetek se shrani v mapo `slike/`, da lahko preveriš, ali je kamera res gledala pravo hišo.

## Omejitve
- Barva na fotografiji je odvisna od svetlobe (sonce/senca, čas dneva), zato je rezultat približek.
- Če je pred hišo drevo, avto ali ograja, ali če geokodiranje zgreši hišo, je barva lahko napačna – poglej shranjeno sliko.

## Na claude.ai
Različica za claude.ai (artifact) je v `artifact-barva-fasade.html`: https://claude.ai/artifact/7fXDrUMWHMT68oqRscnAUk

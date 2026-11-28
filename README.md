# Barva fasade iz Street View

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

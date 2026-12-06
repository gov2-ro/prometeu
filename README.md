gov.ro open data curator

# _Grebla lu' Prometeu_

Arhivare automată de date publice din România, folosind [Git scraping](https://simonwillison.net/2020/Oct/9/git-scraping/).

Datele se colectează la fiecare 6 ore prin GitHub Actions și se commitează direct pe `main`. Istoricul modificărilor e vizibil în git.

[flatgithub.com/gov2-ro/prometeu](https://flatgithub.com/gov2-ro/prometeu) (Flat Data viewer)

Derivative works: [@mariuscomper](http://github.com/mariuscomper)'s [Prometeu](https://mariuscomper.uk/prometeu/) &amp; [Azi, aici](https://mariuscomper.uk/azi-aici/).

[Recunoscător pentru **recomandări**](https://github.com/gov2-ro/prometeu/discussions/) de alte feed-uri ce-ar merita monitorizate. 😽

---

## Surse de date

| Sursă | Date | Frecvență |
|-------|------|-----------|
| [ANDNET](https://dispecerat.andnet.ro/) | Situația drumurilor — meteo, temperatură, lucrări, circulație | 6h |
| [Poliția de Frontieră](https://www.politiadefrontiera.ro/ro/traficonline) | Timp așteptare puncte trecere frontieră | 6h |
| [MMAP](https://interventiiurs.mmap.ro/centralizator/) | Intervenții urs — alungare, relocare, eutanasiere, împușcare | 6h |
| [BNR](https://www.bnr.ro) | Curs valutar | 6h |
| [CMTEB](https://www.cmteb.ro/) | Stare sistem termoficare București | 6h |
| [InfoAer PMB](https://infoaer.pmb.ro/) | Calitate aer București (senzori) | 6h |
| [Iași Open Data](https://opendata.oras.digital/) | Calitate aer Iași | 6h |
| [DEER](https://www.distributie-energie.ro/intreruperi-deer/) | Întreruperi energie: incidente + programate (15 zile), zonele MN, TS, TN | 6h |
| [Brașov City](https://www.brasovcity.ro/vino-la-ski/starea-partiilor-si-a-instalatiilor) + [Discover Poiana](https://www.discoverpoiana.ro/ro/instalatii) | Stare pârtii + instalații Poiana Brașov | 6h |
| [Brașov Sesizări](https://sesizari.brasovcity.ro/) | Sesizări cetățeni Brașov | 6h |
| [PMB Avarii](https://www.pmb.ro/) | Avarii apă/termoficare București | 6h |
| [Inspectorul Pădurii](https://inspectorulpadurii.ro/) | SUMAL — avize transport material lemnos | săptămânal |
| [SITUR / turism.gov.ro](https://se.situr.gov.ro/) | Structuri autorizate turism — hoteluri, pensiuni, agenții, ghizi | 6h |

### Inactive / probleme server

- **aerlive-bucuresti.py**, **aerlive-cj.py** — API-ul vechi (`apps.roiot.ro`) răspunde 404. Site-ul folosește acum un API cu cheie. Decizia aparține proprietarului.
- **enel-intreruperi.py** — sursă moartă: harta ArcGIS Enel nu mai răspunde (504) din 2026-03. Domeniul e-distributie.com redirecționează acum către site-uri fără legătură cu operatorul. Succesor: Rețele Electrice (reteleelectrice.ro), de implementat.
- **iasi-calitate-aer.py** — portalul opendata.oras.digital răspunde 500 (eroare de bază de date) din 2026-10-21. Pasul rulează în continuare și eșuează vizibil.

### WIP / neintegrate

- **posturi-fetch-index.py**, **posturi-fetch-details.py**, **posturi-fetch-index-check-changes.py** — posturi.gov.ro, dezactivat temporar, dataset mare (~1MB)

---

## Vizualizare

Datele se pot vizualiza cu [Datasette](https://datasette.io/) + [datasette-dashboards](https://github.com/rclement/datasette-dashboards):

```bash
./build-db.sh                # construiește baza SQLite din istoricul git
datasette data/prometeu.db --metadata utils/datasette/metadata.json
```

Dashboard-uri disponibile: trafic frontieră, termoficare, calitate aer, curs valutar, intervenții urs, SUMAL, sesizări Brașov.

---

## Rezumat pentru gov2.ro

`data/pulse.json` este un rezumat mic (sub 80 KB) al datelor curente: frontiere, drumuri și vreme, curs valutar, termoficare. Conține și istoricul ultimelor 31 de zile. Se reconstruiește la fiecare rulare cu `python tools/build_pulse.py`. Pagina principală și pagina `/azi/` de pe gov2.ro îl citesc direct de pe GitHub. Conține și o copie a indicatorilor principali INS (`ins`), preluată din api-ins.gov2.ro, care nu trimite antet CORS. Conține și titlurile de știri din pagina presspay.ro/feed (`press`), citite cu acordul PressPay. Mai conține cifre publicate de proiecte civice (`civic`: leginoi, Companiile de stat, Civia, sub CC BY 4.0) și ultimele analize din fluxurile România Transparentă și Funky Citizens.

## Rulare locală

```bash
pip install -r requirements.txt
bash run-all-scrapers.sh      # rulează toate scraperele, log în data/_reports/
```

-----

Copyright (c) 2026 [gov2.ro](https://gov2.ro)
Date reutilizabile conform [EUPL v1.2](https://joinup.ec.europa.eu/collection/eupl/eupl-text-eupl-12) (the "Licence")


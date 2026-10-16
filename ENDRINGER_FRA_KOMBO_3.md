# Endringer fra kombo 3 til kombo 4

kombo 4 bygger på kombo 3 (grenen `kombo-3`). Den gjør tre ting:

- Rapporten kan endre capex per teknologi, levetiden til hver investering og diskonteringsrenten.
- Lusebehandlingene kan redigeres uke for uke og kjøres som eget scenario.
- Modellen kjøres igjen for alle de 8 kombinasjonene av lokalitet og syklus fra kombo 2:
  - Naveide 4 og 5
  - Kåholmen 4 og 5
  - Rundreimstranda 5 og 6
  - Skarvberget 3 og 4

Beslutningene er tatt av Aksel 15.10.2026.

Biologien, vekst- og FCR-tabellen, optimeringsrutenettet og EAV-definisjonen er uendret. Ved grunnverdiene gir kombo 4 samme optimale regler som kombo 2 og 3.

| | kombo 3 | kombo 4 |
|---|---|---|
| Lokaliteter og sykluser | Naveide 5 | Alle 8 |
| Capex | Én bryter for all kapital | Egen bryter for åpen merd, nedsenkbar merd, semi-lukket enhet og lokalitet |
| Levetider | Faste | Velges per investeringskomponent i en tabell |
| Diskonteringsrente | Fast 7 % | Velges fra 3 til 12 % |
| Lusebehandlinger | Vises | Kan redigeres per uke og strategi, og kjøres som eget scenario |

---

## 1. Regnskapet bygges opp igjen fra et økonomisk skjelett

Rente og levetid endrer ikke kostnadene med en fast faktor. De påvirker annuitetene, lisenskostnaden (MTB-pris × rente) og diskonteringen av hver uke. Derfor lagres et *økonomisk skjelett* for hver tillatt regel (`src/economics/skeleton.py`), med det som ikke avhenger av priser, rente eller levetider:

- variable kostnader per uke ved grunnprisene (fôr, smolt, behandling, slakt, annen drift, overføring)
- kg sløyd per uke
- stående biomasse som det betales lisens for, per uke
- for hvert anlegg: teknologi, antall merder, og hvilke uker anlegget er i bruk og i produksjon

`skeleton.price` bygger regnskapet opp igjen fra skjelettet, og rapporten gjør det samme i nettleseren.

**Kontroll:**
- `tests/test_skeleton.py` sjekker at skjelettet gir nøyaktig samme regnskap som den fulle modellen (`cashflows.ledger`). Det gjelder også med annen rente, andre levetider og andre investeringer.
- Optimeringen stopper hvis de to noen gang er forskjellige.
- Nettleseren gir samme EAV og LCOP som Python, med seks desimaler.

## 2. Nye justeringer i rapporten

**Glidebrytere (50–150 %), 13 faktorer:**
- fôr
- smolt
- lusebehandling
- slakt og frakt
- annen drift og forsikring
- lønn
- **capex åpen merd**
- **capex nedsenkbar merd**
- **capex semi-lukket enhet**
- **capex lokalitet** (fôrflåte og arbeidsbåt)
- vedlikehold og energi
- lisens
- overføring

Kommentarer:
- Vedlikehold er en andel av investeringen. Det følger derfor både capex for teknologien og bryteren for vedlikehold og energi.
- Capex for nedsenkbar merd gjelder hele merden, også delene den har felles med åpen merd.
- Under hver bryter står grunnverdien og andelen av kostnadene.

**Levetider:** én rullegardin per investeringskomponent:

| Komponent | Grunnverdi |
|---|---|
| Fôrflåte | 10 år |
| Arbeidsbåt | 10 år |
| Ring og fortøyning | 8 år |
| Not | 3 år |
| Utstyr | 3 år |
| Nedsenkingsutstyr | 10 år |
| Semi-lukket enhet | 15 år |

Tabellen viser også kapitalkostnaden per år.

**Diskonteringsrente:** 3–12 % (grunnverdi 7 %). Renten brukes til:
- diskontering
- annuiteter
- lisenskostnaden
- EAV

**Hva som oppdateres:** for hver endring regnes alle tillatte regler på nytt, og rapporten velger optimal regel med høyest EAV. Hvis justeringene endrer regelen, står det i tabellen. Knappen «Tilbakestill alt til grunnverdiene» setter alt tilbake.

**Monte Carlo** trekker nå de 13 faktorene, også capex for hver teknologi, ved grunnverdiene for rente og levetider. Vedlikehold skalerer med produktet av to faktorer og kan derfor variere fra 25 til 225 %, men blir aldri negativt.

## 3. Rediger lusebehandlingene

En ny seksjon i rapporten viser hver uke fra utsett som en rute, for den strategien som er valgt:

- **Farger:** grønn = ingen behandling, rød = behandling. Bokstaven viser typen (M, T, F, H, L, U).
- **To-fase-strategier:** egen rad for fase 1 og fase 2.
- **Markeringer:** slakteuken (S) og overføringsuken (O) for den optimale regelen er markert. Uker etter den observerte perioden er lysere.
- **Redigering:** klikk på en uke for å legge til, endre eller fjerne en behandling (type og omfang: deler av eller hele lokaliteten). Endringene huskes i nettleseren.

Behandlinger endrer biologien (fasting, redusert vekst og dødelighet), så scenarioet må simuleres på nytt:

1. Trykk «Last ned plan». Planen lagres som JSON.
2. Kjør `python run_optimisation.py --treatments <plan>.json` og deretter `python run_economic_report.py`.
3. Resultatet havner i `outputs/optimisation/<lokalitet>/cycle_<N>_<navn>/`, og rapporten viser det som et eget valg: «… · scenario «navn»».

Hvordan det virker:
- Endringene skrives inn i de samme feltene modellen leser fra Lusedata-eksporten (metode, omfang og middel). Dette skjer etter at strategiens egen regel er brukt (`src/optimisation/treatment_plan.py`).
- Dermed regnes fasting, vekstreduksjon, dødelighet og kostnad med den uendrede modellen.
- Uker som ikke er endret, beholder strategiens behandlinger.
- Tester (`tests/test_treatment_plan.py`) sjekker at hver type og hvert omfang leses tilbake som tiltenkt, og at ugyldige planer avvises.

Eksempel fra Naveide 5, åpen merd slaktet ved 4 kg: en termisk behandling på hele lokaliteten i uke 30, og ingen behandling i uke 26, gir 14 490 i stedet for 12 746 fisk døde av behandling. Behandlingskostnaden blir 3,3 i stedet for 3,0 mill. kr.

## 4. Rapport for steg 1 (regresjonsanalysen)

`python run_stage1_report.py` lager `outputs/economics/stage1_report.html`, ved siden av økonomirapporten. Rapportene lenker til hverandre.

**Hvor tallene kommer fra:** skriptet estimerer steg 1 på nytt fra `stage1/data/processed` med Tjøstolvs uendrede kode (`stage1/src/analysis/stage1_model.py`). Tallene er identiske med tabellene i oppgaven. Det krever pakken `statsmodels` (står i `stage1/requirements.txt`).

**Innhold:**
- **Data og utvalg:** kildene og hvordan populasjonen blir til utvalget (4 877 → 3 961 lokalitetsår).
- **Formelen:** både generelt og med de estimerte tallene satt inn, og årseffektene.
- **Resultater:** rateforhold, lav mot høy lokalitet og robusthetstestene.
- **Forklaringsverdi:**
  - R² (avvik) og R² (rater), begge med justert versjon, og R² for lokaliteter modellen ikke er estimert på.
  - Hovedmodellen forklarer ca. 9 % av behandlingsukene.
  - **Tak:** en egen konstant per lokalitet forklarer ca. 52 %. En perfekt modell ville nådd ca. 58 %, fordi antall behandlingsuker i et år også avhenger av tilfeldigheter.
- **Utvidet modell med breddegrad:** gir 9,4 % forklart, og temperatureffekten blir sterkere (1,165 → 1,284). Breddegrad selv er ikke signifikant.
- **Kalkulator:** du kan velge modell, og utregningen vises steg for steg.
- **Observert mot predikert for case-lokalitetene i kostnadsmodellen:** treffer godt for Naveide, Kåholmen og Grasholman, men dårlig for Hestholmen (1,3 observert mot 8,3 predikert) og Skarvberget (0,7 mot 5,8).

## 5. Andre endringer

- **Mindre rapportdata:** ukeseriene lagres kompakt: startdato pluss vekt i gram og biomasse i tonn per uke. Rapporten med alle 8 kombinasjoner er ca. 20 MB.
- **Tester:** 255 tester består (nye: `test_skeleton.py` og `test_treatment_plan.py`).
- **Dokumentasjon:** README, `outputs/README.md` og diskusjonsdokumentet (punkt 15 d: capex per teknologi) er oppdatert.

## Slik kjører du

```powershell
cd "kombo 4"
$env:PYTHONIOENCODING = "utf-8"
python run_optimisation.py                                  # alle 8, ca. 35 min, inkludert Monte Carlo
python run_optimisation.py --treatments behandlingsplan.json  # ett scenario med egen behandlingsplan, ca. 4 min
python run_economic_report.py                               # bygger rapporten
python -m pytest -q                                         # tester
```

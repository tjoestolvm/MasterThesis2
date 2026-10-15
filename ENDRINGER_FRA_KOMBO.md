# Endringer fra Kombo til kombo 2

kombo 2 bygger på Kombo (grenen `kombo`) og gjør modellen om til en **optimeringsmodell**: for hver lokalitet, syklus og strategi finner den slaktevekten (og overføringsvekten for to-fase-strategiene) som gir høyest EAV. Beslutningene er tatt av Aksel 15.10.2026. Åpne spørsmål til Tjøstolv og Aksel står i [docs/DISKUSJON_AKSEL_TJOSTOLV.md](docs/DISKUSJON_AKSEL_TJOSTOLV.md), punkt 11–15.

Kort oppsummert:

| | Kombo | kombo 2 |
|---|---|---|
| Vekst | Skretting 2012 (Havbrukslare) | Skretting 2018, fra Føsund og Strandkleiv (2021), vedlegg B |
| Fôr | Fast FCR 1,25 | Vektavhengig FCR fra tabellen (0,81–1,35) |
| FCR i rapporten | Nei | Biologisk og økonomisk FCR |
| Slakt og overføring | Fast regel: 5 kg slakt, 700–2 000 g overføring | Optimal regel per strategi og pris, valgt på EAV |
| EAV for to-fase-strategiene | Per år på matfisklokaliteten | Per år over hele kohorten (samme som de andre strategiene) |
| Rapport | Fast regel, ett resultat per strategi | Optimal regel, EAV-landskap over alle regler, pris- og lokalitetsfilter |

---

## 1. Ny vekst- og FCR-tabell

- **Tabell:** Skretting (2018), slik den er gjengitt i Føsund og Strandkleiv (2021), vedlegg B, tabell B.1: `data/growth/skretting_fosund2021_sgr.csv`, med kilde og transkripsjon i `skretting_fosund2021_source.json`. Den dekker 100–5 500 g og 5–15 °C.
- **Vekst:** som før, bilineær interpolasjon i vekt og temperatur med sju daglige oppdateringer per uke. Utenfor tabellen brukes grenseverdien («clamp»), og ukene telles.
- **Fôr:** fôr per uke = tabellens FCR ved ukens gjennomsnittsvekt × biomassetilvekst (`fcr_at` i `src/aquaculture_model/table_growth.py`, brukt i `biology.py`, `cage_harvest.py` og `harvest.py`). Før var FCR fast 1,25.
- **Valg i `ModelConfig`:** `fcr_source = "table"` (ny standard) eller `"constant"` (gammel FCR 1,25). 2012-tabellen ligger fortsatt i `data/growth/`.
- **FCR i rapporten:**
  - *Biologisk FCR* = fôr ÷ all tilvekst (også fisk som senere dør).
  - *Økonomisk FCR* = fôr ÷ (slaktet biomasse − utsatt biomasse).

## 2. Optimering av slakte- og overføringsvekt

- **Ny kode:** `src/optimisation/policy_grid.py` og `run_optimisation.py`, med innstillinger i `config/optimisation.json`.
- **Regelen er vektbasert, ikke en dato:**
  - Hele kohorten slaktes første uke der snittvekten (justert for fastedøgn) når slaktevekten.
  - To-fase-strategiene overføres første uke der snittvekten i fase 1 når overføringsvekten.
- **Rutenett:** slaktevekt 3,0–5,5 kg (0,25 kg steg) for alle strategier, og overføringsvekt 300–2 500 g (100 g steg) for to-fase-strategiene. Det gir 539 regler per lokalitet og syklus. Alle regler simuleres og prises.
- **Mål:** høyest EAV. EAV er lineær i pris, så optimum er funnet for hver pris i prisrutenettet (60–140 kr/kg sløyd, 5 kr steg) uten ny simulering.
- **Strategier:**
  - åpen merd (`conventional_matched`)
  - nedsenkbar merd
  - semi-lukket
  - semi-lukket → åpen
  - semi-lukket → nedsenkbar
- **Lokaliteter og sykluser:** Naveide 4 og 5, Kåholmen 4 og 5, Rundreimstranda 5 og 6, Skarvberget 3 og 4.
- **Øvre slaktevekt er 5,5 kg** fordi vekst- og FCR-tabellen slutter der. 6 kg ble vurdert og forkastet, fordi vekst og FCR da måtte ekstrapoleres. Et optimum på 5,5 kg betyr at større fisk kanskje hadde vært bedre (diskusjonsdokumentet, punkt 12 og 14).
- **Utdata:** `outputs/optimisation/<lokalitet>/cycle_<N>/` med `grid.csv` (alle regler), `report_data.json` (til rapporten) og `run_manifest.json` (status og input-hasher).

## 3. EAV for to-fase-strategiene regnes over hele kohorten

- **Kombo:** EAV fordelte NPV-en for én kohort over ukene på *matfisklokaliteten* (fase 2 + brakk). Tiden i semi-lukket (fase 1) talte ikke. Kostnadene i fase 1 var med, men tiden var «gratis».
- **Konsekvens i optimeringen:** modellen presset mest mulig vekst inn i fase 1 og slaktet så tidlig som mulig: overføring ved 2,5 kg og slakt ved 3 kg. Naveide syklus 4 fikk 116 mill. kr/år mot 39 for åpen merd, selv om NPV per kohort var omtrent lik.
- **kombo 2:** `cycle_weeks` = fra utsett til brakkperioden er over, inkludert fase 1 (`src/economics/cashflows.py`). Det er samme grunnlag som for strategiene med én lokalitet, så de er uendret.
- **Uendret:** hvert anlegg betales fortsatt bare mens kohorten bruker det. Om det semi-lukkede anlegget også skal betales når det står tomt, er et åpent spørsmål (punkt 13 b).

## 4. Ny økonomirapport

`python run_economic_report.py` lager `outputs/economics/economic_report.html` fra optimeringsresultatene. Rapporten simulerer ikke selv. Den har filter for lokalitet, syklus og laksepris, og viser:

- Optimal regel per strategi, med en sammenligning mot dagens regel (5 kg slakt, 1 kg overføring).
- EAV-landskap: varmekart over overføring × slakt for to-fase-strategiene og EAV-kurve over slaktevekt. Optimum på grensen av rutenettet er merket.
- Vekt per fisk, biomasse på lokaliteten og akkumulert kostnad per kg mot salgspris.
- Sammendrag (kostnad, inntekt, resultat, EAV, LCOP), break-even-pris, FCR, detaljert kostnadstabell og tid per fase (med antall uker under 5 °C og over 15 °C).
- Forbehold: fast pris, clamp av temperatur, etterpåklokskap og at Monte Carlo ikke er med ennå.

## 5. Resultater (ved 100 kr/kg sløyd)

| Lokalitet, syklus | Åpen | Nedsenkbar | Semi-lukket | Semi → åpen | Semi → nedsenkbar |
|---|---|---|---|---|---|
| Kåholmen 4 | 39,0 | 40,3 | 30,7 | 37,4 | 39,4 |
| Kåholmen 5 | 39,8 | 44,1 | 33,9 | 38,2 | 43,2 |
| Naveide 4 | 39,2 | 45,6 | 36,3 | 40,8 | 46,3 |
| Naveide 5 | 32,1 | 43,7 | 37,4 | 36,6 | 44,9 |
| Rundreimstranda 5 | 27,9 | 36,4 | 28,7 | 31,7 | 36,7 |
| Rundreimstranda 6 | 35,7 | 47,7 | 37,5 | 45,1 | 48,2 |
| Skarvberget 3 | 35,3 | 33,8 | 23,2 | 35,6 | 34,3 |
| Skarvberget 4 | 28,8 | 26,8 | 15,8 | 28,0 | 26,2 |

Tallene er optimal EAV i mill. kr per år.

- **Slaktevekt:** optimal slaktevekt er 5–5,5 kg i 33 av 40 tilfeller, ofte på øvre grense.
- **Liten gevinst:** optimal regel gir som regel bare 0–3 mill. kr/år mer enn slakt ved 5 kg.
- **Overføringsvekt:** stort sett 2 100–2 500 g, ofte på øvre grense.
- **Tidlig slakt i noen få tilfeller:** Rundreimstranda 5 og Naveide 5 slakter tidligere (3,25–4,25 kg). Årsaken er ikke undersøkt ennå, men er trolig lusebehandlinger i den konkrete syklusen.

## 6. Andre endringer

- **Tester:** de eldre regresjonstestene er låst til 2012-tabellen og fast FCR, slik at de tester det samme som før. Nye tester dekker tabellen, FCR og optimeringslogikken (`tests/test_optimisation.py`), og testen for EAV-tid i to-fase-strategiene er oppdatert. 212 tester består.
- **Fjernede gamle resultater:** resultatene under `outputs/comparisons/` og `outputs/diagnostics/growth_plausibility/` er slettet. De var laget med 2012-tabellen og fast FCR, og stemmer ikke med kombo 2. De kan lages på nytt med `run_harvest_comparison.py` og `run_growth_plausibility.py`.
- **Dokumentasjon:**
  - `README.md` og `docs/assumptions/economics.md` er oppdatert.
  - Diskusjonsdokumentet har fått nye punkter:
    - 11: fast pris eller sesong- og størrelsespris
    - 12: tabellens grenser
    - 13: EAV-tid for to-fase-strategiene
    - 14: grensene i rutenettet
    - 15: Monte Carlo
  - Word-spesifikasjonen er ikke bygget på nytt.

## 7. Ikke med ennå

- **Monte Carlo** for kostnader og parametere (planlagt).
- **Sesong- og størrelsespris:** fast pris nå (punkt 11).
- **Over 5,5 kg:** vekst og FCR for fisk over 5,5 kg krever ny tabell eller vekstmodell.

## Slik kjører du

```powershell
cd "kombo 2"
$env:PYTHONIOENCODING = "utf-8"
python run_optimisation.py                            # alle 8 lokalitet/syklus, ca. 20 min
python run_optimisation.py --site naveide --cycle 4   # én, ca. 3 min
python run_economic_report.py                         # bygger rapporten
python -m pytest -q                                   # tester
```

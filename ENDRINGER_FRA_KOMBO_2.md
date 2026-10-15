# Endringer fra kombo 2 til kombo 3

kombo 3 bygger på kombo 2 (grenen `kombo-2`). Den legger til tre ting i økonomirapporten:

- lusebehandlinger
- glidebrytere for alle kostnadspostene
- Monte Carlo over kostnadene

Beslutningene er tatt av Aksel 15.10.2026. kombo 3 er foreløpig bare kjørt for **Naveide syklus 5**. kombo 2 har alle 8 kombinasjoner av lokalitet og syklus. Åpne spørsmål står i [docs/DISKUSJON_AKSEL_TJOSTOLV.md](docs/DISKUSJON_AKSEL_TJOSTOLV.md), punkt 15 og 16.

Biologien, vekst- og FCR-tabellen, optimeringsrutenettet og EAV-beregningen er uendret fra kombo 2. Optimal regel ved 100 % kostnader er den samme som i kombo 2.

| | kombo 2 | kombo 3 |
|---|---|---|
| Lokaliteter og sykluser | 8 | Naveide syklus 5 |
| Lusebehandlinger i rapporten | Nei | Graf og to tabeller |
| Kostnader | Faste | Glidebryter per kostnadspost, 50–150 %, med grunnverdien vist |
| Usikkerhet | Ingen | Monte Carlo, 10 000 trekk av alle kostnadspostene |

---

## 1. Lusebehandlinger

Rapporten viser behandlingene for den optimale regelen i hver strategi:

- **Graf:** én rad per strategi fra utsett til slakt.
  - Hver uke med behandling er en strek, farget etter type.
  - Høyden viser hvor stor del av lokaliteten som ble behandlet.
  - Fase 1 i semi-lukket enhet er markert.
- **Tabell per strategi:** hvordan behandlingene er bestemt, antall behandlingsuker per type, behandlede merder, fisk døde av behandling og behandlingskostnad.
  - Åpen merd: som rapportert på lokaliteten.
  - Nedsenkbar: beholder andelen R^0,5 av lusebehandlingene. På Naveide 5 er det 27 %, altså 5 av 20.
  - Semi-lukket: alle lusebehandlinger fjernet.
  - To-fase-strategiene: fase 1 som semi-lukket, fase 2 som strategien fisken flyttes til.
- **Tabell over behandlingstypene:** hva behandlingen er, og hvordan modellen regner den. Typene er mekanisk, termisk, ferskvann, hydrogenperoksid, legemiddel og uavklart. For hver type vises:
  - fastedøgn
  - redusert vekst uka etter (ΔTGC)
  - ekstra dødelighet (Walde mfl. 2023)
  - kostnad per behandlet merd
  - antall uker per strategi

Behandlingene er fortsatt de rapporterte på lokaliteten. Modellen har ingen lusemodell.

Kode: `treatment_log` og `describe` i `src/optimisation/policy_grid.py`, og `TREATMENT_TYPES` i `run_economic_report.py`.

## 2. Glidebrytere for kostnadene

- **Hva som kan justeres:** alle de 10 kostnadspostene, fra 50 til 150 % av grunnverdien. Postene er fôr, smolt, lusebehandling, slakt og frakt, annen drift og forsikring, lønn, kapital, vedlikehold og energi, lisens og overføring.
- **Hva som oppdateres:** rapporten velger optimal regel på nytt og regner om EAV, LCOP, break-even, akkumulert kostnad og alle kostnadstabeller med en gang. Hvis kostnadene endrer optimal regel, står det i tabellen.
- **Grunnverdier:** under hver glidebryter står enhetskostnaden posten bygger på, for eksempel 100 000 kr per overføring med brønnbåt eller 19,73 kr per kg fôr. Den justerte verdien vises, med grunnverdien i parentes. Grunnverdiene hentes fra `config/economics/`.
- **Ingen negative kostnader:** laveste verdi er 50 %.
- **Hvorfor det går uten ny simulering:** nåverdien av hver kostnadspost lagres per regel (`pv_<post>` i `grid.csv`). En post skalerer med sine egne enhetspriser, så nåverdien endres med samme faktor. Biologien og slaktede kilo endres ikke.
- **Større datafil:** `report_data.json` har detaljer for alle 517 tillatte regler, så glidebryterne kan velge hvilken som helst av dem. Rapporten er derfor ca. 4,5 MB.

Kode: `pv_<post>` i `evaluate` i `src/economics/cashflows.py`. `pv_cost`, `eav` og `optima` i `policy_grid.py` tar imot kostnadsfaktorer. `cost_basis` ligger i `run_economic_report.py`.

## 3. Monte Carlo over kostnadene

- **Hva som trekkes:** `python run_monte_carlo.py`, som også kjøres til slutt i `run_optimisation.py`, trekker alle de 10 kostnadspostene 10 000 ganger, uavhengig av hverandre og jevnt fordelt mellom 50 og 150 %. Innstillingene ligger under `cost_uncertainty` i `config/optimisation.json`, med fast frø (seed) slik at resultatene kan gjentas. Trekantfordeling kan velges der.
- **Sikring mot umulige tall:**
  - Innstillinger der en kostnad kunne blitt negativ, avvises (krav: 0 ≤ lav ≤ 1 ≤ høy).
  - Hver trekning sjekkes for negative faktorer.
- **To måter å velge regel på:**
  - *Valgt på forhånd:* regelen som er optimal ved 100 % kostnader beholdes, uansett hva kostnadene blir.
  - *Beste regel for hver trekning:* regelen velges når kostnadene er kjent.
- **Hva rapporten viser per pris og strategi:**
  - fordelingen av EAV (5, 25, 50, 75 og 95 %)
  - sannsynlighet for tap
  - hvor ofte regelen ved 100 % fortsatt er optimal
  - de vanligste optimale reglene
  - hvor ofte hver strategi er best
- **Filer:** `monte_carlo.json` (sammendrag) og `monte_carlo_draws.csv` (alle trekk med EAV ved 100 kr/kg).
- **Hva som ikke trekkes:** biologi, slaktede kilo og laksepris.

Kode: `src/optimisation/cost_uncertainty.py` og `run_monte_carlo.py`.

## 4. Resultater, Naveide syklus 5, 100 kr/kg

| Strategi | Regel ved 100 % | EAV (mill. kr/år) | Median i Monte Carlo | 90 % intervall | Sannsynlighet for tap | Beste strategi | Regelen fortsatt optimal |
|---|---|---|---|---|---|---|---|
| Åpen merd | 4,00 kg | 32,1 | 32,2 | 10,0 til 54,6 | 0,7 % | 0 % | 11 % |
| Nedsenkbar merd | 5,50 kg | 43,7 | 44,0 | 15,9 til 71,8 | 0,2 % | 9 % | 93 % |
| Semi-lukket | 5,00 kg | 37,4 | 37,7 | 7,7 til 66,8 | 1,7 % | 0,2 % | 99,9 % |
| Semi-lukket → åpen | 2,3 → 4,25 kg | 36,6 | 36,7 | 12,0 til 61,4 | 0,5 % | 0 % | 35 % |
| Semi-lukket → nedsenkbar | 2,3 → 5,25 kg | 44,9 | 45,0 | 16,8 til 73,4 | 0,1 % | 90 % | 55 % |

Monte Carlo-tallene gjelder regelen valgt på forhånd.

- **Mest robust:** semi-lukket → nedsenkbar er best i 90 % av trekkene.
- **Følsom regel:** regelen for åpen merd og semi-lukket → åpen endres lett av kostnadene.
- **Tidlig slakt skyldes lusebehandlinger:** åpen merd slaktes ved 4 kg den 9. oktober 2023. Ved 5 kg blir fisken stående til 11. desember og får 16 behandlingsuker i stedet for 10 (4,8 mot 3,0 mill. kr og ca. 20 100 mot 12 700 døde fisk). Optimum utnytter at vi vet i ettertid når behandlingene kom (diskusjonsdokumentet, punkt 16).

## 5. Andre endringer

- **Kjøringer:** `config/optimisation.json` kjører bare Naveide syklus 5. Resultatene for de andre lokalitetene og syklusene fra kombo 2 er fjernet fra `outputs/optimisation/`. De ligger fortsatt i grenen `kombo-2`.
- **Tester:** nye tester dekker kostnadsfaktorene og Monte Carlo.
  - Ugyldige innstillinger avvises.
  - Faktorene holder seg innenfor grensene.
  - Uten usikkerhet gir Monte Carlo samme optimum som optimeringen.
  - Beste regel per trekning er aldri dårligere enn regelen valgt på forhånd.

  222 tester består.
- **Dokumentasjon:** README, `outputs/README.md` og diskusjonsdokumentet er oppdatert:
  - punkt 15: forutsetningene i Monte Carlo
  - punkt 16: lusebehandlinger og tidlig slakt

## Slik kjører du

```powershell
cd "kombo 3"
$env:PYTHONIOENCODING = "utf-8"
python run_optimisation.py       # Naveide syklus 5, ca. 4 min, inkludert Monte Carlo
python run_monte_carlo.py        # bare Monte Carlo på nytt (sekunder), for eksempel etter endrede spenn
python run_economic_report.py    # bygger rapporten
python -m pytest -q              # tester
```

# Kombo Uten Lisens-fcr fast: endringer fra kombo 4

Denne versjonen er kombo 4 med to endringer i forutsetningene (Aksel, 20.10.2026). Alt annet er som i kombo 4: biologien, strategiene, regelrutenettet, de øvrige kostnadene og rapportene.

## 1. Ingen lisenskostnad (MTB)
- `config/economics/shared.json`: `mtb_price_nok_per_tonne` = 0. Kombo 4 brukte 270 000 kr per tonn × 7 % realrente per tonnår stående biomasse.
- Begrunnelse: oppdretternes regnskap har ingen slik kostnad, fordi lisensene ikke kostnadsføres (Fiskeridirektoratet, *Lønnsomhetsundersøkelse for produksjon av laks og regnbueørret 2024*). Resultatene kan da sammenlignes med næringens kostnad per kg.
- Konsekvenser:
  - EAV og LCOP gjelder for en som allerede har lisensen.
  - Fordelen semi-lukket har i rødt område (kapasitetskuttet kan brukes uten MTB-kostnad), forsvinner, siden MTB ikke koster noe.
  - Lisensen var det som gjorde stående biomasse dyrt over tid. Uten den havner optimal slaktevekt ofte øverst i rutenettet (5,5 kg, der veksttabellen slutter).

## 2. Fast FCR 1,25
- `config/scenarios/*_setup.json`: `"fcr_source": "constant", "fcr": 1.25`. Det er 1,25 kg fôr per kg tilvekst (biologisk FCR), i stedet for Skretting-tabellens vektavhengige FCR (0,81–1,35), som i snitt ga ca. 1,0.
- Begrunnelse: kombo 4 ga en økonomisk FCR på ca. 1,10 per kg rund vekt, mot næringens 1,30 i 2024. Med 1,25 blir den ca. 1,35. Fôrkostnaden øker fra ca. 24,5 til 30,4 kr/kg sløyd (nåverdi).

## 3. Raskere kjøring (samme resultat)
- `SharedRows` i `src/aquaculture_model/cage_harvest.py` (også brukt i `staged.py` og `runner.py`): radene per merd deles mellom tabellkopiene i stedet for at pandas kopierer dem ved hver operasjon. Sjekket i kombo 5: ingen avvik i resultatene, og ca. 3–4 ganger raskere.

## 4. Økonomiske nøkkeltall i rapporten
Ny seksjon øverst i `economic_report.html`: per strategi (optimal regel ved valgt pris) EAV, NPV, LCOP og margin. Under kommer et regnskap for syklusen (salgsinntekt, hver kostnadspost, sum kostnader, resultat og resultatmargin, i mill. kr og kr/kg sløyd), nåverdi (inntekt, kostnader, overskudd), produksjon, lus og dødelighet. Tabellen følger glidebryterne.

Rapporten er ryddet. Tabellene «Kostnader, inntekt og profitt», «Break-even salgspris», «Fôrfaktor (FCR)», «Detaljert kostnadstabell» og «Tid per fase» er fjernet, og alle tallene deres står nå i nøkkeltallene:
- break-even udiskontert og per kg levendevekt, rangering og tålt prisfall
- utsatt, slaktet og død biomasse, all tilvekst, biologisk og økonomisk FCR
- gruppen «Tid»

Sjekket automatisk: 309 tall, ingen mangler. Nøkkeltallene står øverst. Glidebryterne og redigeringen av lusebehandlinger ligger i en sammenfoldet boks nederst («Verktøy: test egne forutsetninger»).

## 5. To nye sider
- **`parameter_report.html`** (`python run_parameter_report.py`): alle kostnader og parametere modellen bruker, lest rett fra konfigurasjonen med verdi, type (data, litteratur eller antakelse) og kilde. Sidene dekker økonomi, infrastruktur med årlig kapitalkostnad, lokaliteter, biologi, lusebehandlinger per metode, strategier og optimering.
- **`price_optimum_report.html`** (`python run_price_optimum_report.py`, etter `run_optimisation.py`): optimal regel ved hver laksepris for hver strategi og syklus.
  - Én teknologi: EAV over slaktevekt med én linje per pris og optimum markert.
  - To faser: varmekart over overføringsvekt og slaktevekt ved valgt pris, med optimum ved hver pris markert og prisene skrevet i ruten.
  - Under hver graf står optimum for alle prisene.
- Begge er lenket fra den økonomiske rapporten.

## 5b. Side: optimum mot faste regler
- **`rule_comparison_report.html`** (`python run_rule_comparison_report.py`, etter `run_optimisation.py`): filter for lokalitet og syklus, strategi og laksepris (standard 115 kr/kg).
- Den optimale regelen sammenlignes med faste regler bestemt på forhånd:
  - én teknologi (åpen, nedsenkbar, semi-lukket): hver slaktevekt i rutenettet, 3–5,5 kg i steg på 250 g;
  - to faser: Aksels strategier fra Kombo, overføring ved 700, 1 000, 1 500 eller 2 000 g og slakt ved 5 kg.
- Innhold: sammendrag med EAV tapt mot optimum, hele regnskapet fra nøkkeltallene med én kolonne per regel, EAV for alle regler (kurve eller varmekart med optimum og Aksels regler markert), vekst over tid og lusebehandlinger per regel. Kostnadene er grunnverdiene.
- `run_economic_report.py` har fått `build_meta()`, som begge rapportene bruker.

## 5c. Stokastisk partielt budsjett mot åpen merd
- Etter Walde mfl. (2023): for hver strategi bare postene som skiller den fra åpen merd på samme lokalitet og i samme syklus, med kostnadene trukket 10 000 ganger. Biologien holdes fast (beslutning 22.10.2026), så bare kostnadene er usikre.
- Fordeling: trekant rundt grunnverdien (topp i 1). ±20 % for tall fra Fiskeridirektoratet (fôr, smolt, slakt og frakt, annen drift, lønn), ±50 % for capex og antakelser (lusebehandling, overføring, vedlikehold og energi). Jevn fordeling med samme grenser som følsomhet. Samme trekk for alle strategiene. Innstillinger under `partial_budget` i `config/optimisation.json`.
- Enhet: EAV, mill. kr per år. Hver post er gjort om til per år over sin egen syklus, så postene summerer nøyaktig til ΔEAV.
- Regelen velges på forhånd (optimum ved grunnverdiene og valgt pris), for både strategien og åpen merd. Beste regel per trekk vises som følsomhet.
- Utdata: `partial_budget.json` per syklus (`src/optimisation/partial_budget.py`, kjøres av `run_monte_carlo.py` og `run_optimisation.py`), og siden `partial_budget_report.html` (`python run_partial_budget_report.py`): oversikt over P(bedre enn åpen merd) for alle syklusene, budsjettabell, boksplott, tornado (standardiserte regresjonskoeffisienter) og break-even per kostnadsfaktor.
- Den gamle Monte Carlo-seksjonen (50–150 %, jevn) i den økonomiske rapporten er uendret.
- Tester: `tests/test_partial_budget.py`.

## 6. Uavklarte behandlinger og semi-lukket
Se README (gjelder alle kombo-versjonene).

## Kontroll mot næringen (åpen merd, ved 4 kg)
- LCOP er 72–77 kr/kg sløyd i de 8 syklusene. Fiskeridirektoratets kostnad for 2024 er 64,64 kr/kg rund = 72,7 kr/kg sløyd.
- Nullpunktet ligger rundt 70–72 kr/kg sløyd.

## Slik kjører du
```powershell
cd "Kombo Uten Lisens-fcr fast"
$env:PYTHONIOENCODING = "utf-8"
python run_optimisation.py      # alle åtte syklusene, deretter Monte Carlo
python run_economic_report.py   # outputs/economics/economic_report.html
python run_parameter_report.py  # outputs/economics/parameter_report.html
python run_price_optimum_report.py  # outputs/economics/price_optimum_report.html
python run_rule_comparison_report.py  # outputs/economics/rule_comparison_report.html
python run_partial_budget_report.py  # outputs/economics/partial_budget_report.html (etter run_monte_carlo.py)
```

# Partiell budsjetteringsmodell

Hvor mye lusebyrde skal til før et beskyttet produksjonssystem blir billigere per kg enn åpen merd, og hvilke stedsforhold svarer det til?

Modellen bygger på «Kombo Uten Lisens-fcr fast» (biologi, strategier, regnskap og økonomisk skjelett) og er bygget om etter designet i oppgaven (kapittel 4–6).

## Idé

- **Case-lokaliteten beholder alt sitt eget:** temperatur per dybde (PreventLice), kalender fra utsett, kapasitet og oppsett.
- **Bare lusebehandlingene byttes ut.** De lånes fra ekte sykluser med åpen merd i samme produksjonsområde, med utsett fra 2018 og innenfor ±8 uker av case-lokalitetens utsett, slik at sesongen stemmer. Dette gir 7–131 ekte lusesykluser per case i stedet for én, med realistiske tidspunkter og metoder. Etter siste uke i en lånt syklus gjentas mønsteret fra 52 uker tidligere.
- **Hver strategi bruker sin regel på de lånte behandlingene:**
  - åpen merd: alle behandlingene
  - nedsenkbar: beholder andelen R^0,5
  - semi-lukket: ingen behandlinger
  - to faser: ingen i fase 1, deretter strategiens regel
- **Én fast slakteregel:** hele kohorten slaktes ved 5,5 kg, og to-fase-strategiene overfører ved 1 000 g. Gir regelen brudd på MAB eller tetthet i en lånt syklus, slaktes det ved nærmeste lavere vekt som går.
- **Hovedmål: LCOP**, kr per kg sløyd. LCOP er nåverdien av alle kostnader over syklusen (fra utsett til brakkleggingen er ferdig) delt på nåverdien av kg sløyd.
  - ΔLCOP = strategi − åpen merd. Negativ verdi betyr at strategien er billigere.
  - ΔLCOP deles i poster: fôr, smolt, behandling, slakt, annen drift, lønn, kapital, vedlikehold og energi, lisens og overføring.
  - EAV ved 75 og 100 kr er med som kontroll.
- **Lisens som alternativkost:** 270 000 kr per tonne MTB × renten per tonne-år stående biomasse. Kuttet kapasitet i rødt område er gratis i semi-lukket. «Uten lisenskostnad» er en følsomhet.
- **Terskel for lusebyrde.**
  - For hver case og strategi tilpasses ΔLCOP mot den lånte syklusens behandlingsuker per år med fisk. Dette er samme mål som utfallet i kapittel 5.
  - Terskelen er der linjen krysser null. Intervallet kommer fra 2 000 trekk av de lånte syklusene.
  - Terskelen oversettes til temperatur og saltholdighet med tabell 5.4: verdi = median + ln(terskel / 6,9) / ln(rateratio).
- **Høyeste investering:** investeringen i semi-lukket enhet og nedsenkingsutstyr der ΔLCOP er null. Den er uavhengig av laksepris.
- **Følsomhet:**
  - Antakelser om alternativene, som krever ny simulering: β = 0,25 og 1, semi-lukket beholder 25 % av lusebehandlingene, og semi-lukket med samme grunndødelighet som åpen merd.
  - Økonomi, én forutsetning om gangen: rente 4/10 %, behandling 50 000/150 000 kr, og fôr, lønn, smolt, slakt og annen drift ±20 %.
  - Vedlikehold og energi ±50 %.
  - Lisens av og på.
  - Scenarier: lavt og høyt kostnadsnivå (alt ±20 % samtidig), og beste og verste tilfelle for hver strategi.
- **Biologi som i oppgaveteksten:**
  - 50 døgngrader faste før slakt, maks 7 dager
  - grunndødelighet 4,48 per 1 000 per måned (7,7 % over 78 uker; semi-lukket 2 %)
  - Walde mfl. (2023) for faste, veksttap og dødelighet ved behandling
- **Ikke med ennå:** ekstraordinære hendelser (sykdomsutbrudd, tvunget slakt, teknisk svikt).

## Data

- `data/lusekoordinering_alle/tidsserier_2015W01-2026W44_20261027_0916.csv`: lastet ned fra lusekoordinering.no 27.10.2026.
  - Filen dekker alle sjølokaliteter fra 2015 til uke 44 i 2026.
  - Behandlingene er oppdretternes ukentlige rapporter til Mattilsynet, de samme som BarentsWatch publiserer.
  - Før 2024 ble typen ikke-medikamentell behandling ikke rapportert, og disse ukene står som «mekanisk behandling».
- `data/lokalitetsfilter/`: listene fra steg 1. Bare sjølokaliteter med matfisktillatelse for laks tas med, uten spesialtillatelse og uten lukket, semi-lukket eller nedsenkbart anlegg.
- En syklus er sammenhengende uker med fisk, 40–110 uker lang og ikke kuttet av start eller slutt på eksporten. Det gir 1 806 sykluser med utsett fra 2018.

## Slik kjører du

```powershell
$env:PYTHONIOENCODING = "utf-8"
python run_partial_budget_model.py                        # alle 8 case-syklusene
python run_partial_budget_model.py --site naveide --cycle 5
python run_partial_budget_model.py --budget-only          # bare økonomien på nytt fra lagrede simuleringer
python run_partial_budget_report.py                       # figurer (PNG og PDF) og oversiktsside
python -m pytest -q
```

Innstillinger ligger i `config/partial_budget_model.json`. Der finner du biologi (`model`), slakteregel (`rule`), lisens, modellen fra kapittel 5 (`burden_model`), antakelser og økonomiske varianter.

Resultater:
- `outputs/partial_budget_model/<lokalitet>/cycle_<N>/results.json`
- simuleringene i `outcomes.pkl` i samme mappe
- figurene i `outputs/partial_budget_model/figures/`
- siden i `outputs/partial_budget_model/partial_budget_model.html`

Nye økonomiske varianter trenger bare `--budget-only`. Endringer i biologi, slakteregel eller antakelser om alternativene krever full kjøring.

## Forbehold

- **Temperaturen hører ikke til.** Lusesituasjonen i en lånt syklus henger sammen med temperaturen på lokaliteten den kommer fra. At syklusene er fra samme produksjonsområde og sesong, demper dette.
- **Antall behandlinger måler også drift**, ikke bare lusepress. Syklusene er heller ikke helt uavhengige (samme lokaliteter og år), så intervallene er nedre grenser.
- **Effekten for alternativene er antatt**, ikke målt. Se følsomheten for antakelsene.
- **Omfang:** «Antall merder: n» regnes mot case-lokalitetens 6 merder.
- **Skarvberget 4** (utsett i januar) har bare 7 lånte sykluser.
- **Oversettelsen til temperatur** bruker punktestimatene i tabell 5.4. Usikkerheten i rateratioene er ikke med i intervallet.
- `tests/test_growth_plausibility.py` mangler skriptet `run_growth_plausibility.py`, som ikke ble kopiert fra Kombo.

# Endringer fra kombo 4 til kombo 5

Kombo 5 bygger på kombo 4 (grenen `kombo-4`) og beholder alt fra den. Det nye er en **simulert produksjonssyklus**: i stedet for den ene syklusen som faktisk skjedde, regnes den samme syklusen i mange mulige framtider, med nye temperaturforløp og nye lusebehandlinger uke for uke.

Beslutningene er tatt av Aksel 19.10.2026:
- **Periode:** samme lokalitet, samme periode og samme lengde som Naveide syklus 5. Flere lokaliteter kommer senere.
- **Faste kostnader:** kostnadsnivåene fra kombo 4. Foreløpig ingen Monte Carlo på kostnadene.
- **Fire faste lakseprisen:** 70, 80, 90 og 100 kr/kg, med varmekart og grafer som i kombo 4.
- **Fase 1:** en ny ukeregresjon for lusebehandlinger, tilpasset lokaliteten og produksjonsområdet, som styrer simuleringen.
- **Utfallet** er alle lusebehandlinger (uansett metode).
- **Lokalitetens eget nivå** er krympet mot området.
- **Regelrutenett:** ca. 300 regler.

Biologien, økonomien og regelen for hver teknologi er uendret fra kombo 4. Kapittel 5-koden (`stage1/`) er ikke endret.

---

## 1. Fase 1: lusebehandling per uke

`python run_weekly_lice_model.py` gir `outputs/weekly_lice/model.json` og rapporten `outputs/economics/weekly_lice_report.html`.

**Data** (`src/weekly/panel.py`): BarentsWatch 2021–2025 (stage 1 sine nedlastinger), én rad per uke med fisk innenfor lokalitetsårene i kapittel 5.
- **Bare kjente sykluser:** sykluser med observert utsett (brakklegging før), slik at uker siden utsett og siden forrige behandling er kjent.
- **Utvalg:** 109 712 uker, 872 lokaliteter og 2 125 sykluser. 13 % av ukene har lusebehandling.
- **Manglende rapport** tolkes aldri som «ingen behandling».

**Modell** (`src/weekly/hazard.py`): diskret tids hasardmodell (cloglog). Forklaringene er:
- år og produksjonsområde
- sesong
- vårperioden med lusegrense 0,2
- sjøtemperatur, snitt av de 4 foregående ukene (valgt ved kryssvalidering)
- uker siden utsett
- uker siden forrige behandling
- saltholdighet, strøm og nabotetthet fra kapittel 5

Standardfeilene er klynget på celler som i kapittel 5. Modellen er valgt med kryssvalidering der lokaliteter holdes utenfor.

**Lokalitetens eget nivå θ:** empirisk Bayes, krympet mot modellen og området jo mindre historikk lokaliteten har. Naveide har 1,12 (90 % intervall 0,88–1,38).

**Resultater:**
- **Episoder:** etter en behandling er raten 4,6 ganger høyere uka etter og 2,6 ganger høyere 5–8 uker etter.
- **Vårgrense:** 1,32.
- **Ett år i sjøen:** 1,47 (uke 40–52).
- **Temperatur:** 1,044 per °C utover sesongen.
- **Forklaringsverdi:** ca. 10 % per uke på nye lokaliteter.

**Validering:** 1 718 sykluser ved lokaliteter som var holdt utenfor estimeringen, simulert 300 ganger hver:
- **Antall:** 8,4 simulerte mot 8,6 faktiske behandlingsuker per syklus.
- **Kalibrering:** 81 % av syklusene innenfor det simulerte 10–90 %-spennet (80 % er perfekt).
- **Mønster:** fordelingen over året og avstanden mellom behandlinger treffer.

## 2. Fase 2: den simulerte syklusen

`python run_forward.py` (`config/forward.json`) gir `outputs/forward/naveide_cycle5/`.

- **Periode:** som Naveide syklus 5: utsett 5.9.2022, 83 uker. En regel som ikke slakter innen da, eller bryter kapasiteten, i en eller flere framtider, er ikke med.
- **Temperatur** (`src/forward/environment.py`): bootstrap av blokker på 6–8 uker fra Naveides PreventLice-data 2020–2025. Blokkene hentes fra samme tid på året (±3 uker), og hver ny blokk starter nær temperaturavviket der forrige sluttet, så det ikke blir hopp. Alle dybder og smittepresset hentes fra de samme ukene.
- **Lusebehandlinger** (`src/forward/treatments.py`): fase 1-modellen uke for uke, med:
  - Naveides kalender for vårgrensen og lokalitetens miljø fra kapittel 5
  - årseffekten som snittet av 2021–2025
  - θ trukket fra Naveides fordeling i hver framtid
  - metode og omfang hentet fra Naveides egne behandlinger 2020–2025 fra samme tid på året (44 behandlingsuker med fullstendig metode)
- **Pris og kjøring:** hver framtid kjøres gjennom kombo 4-motoren uendret for alle 319 regler:
  - slaktevekt 3–5,5 kg per 0,25 kg
  - overføringsvekt 300–2500 g per 200 g, pluss 1000 g
  - `policy_grid.build_context` er delt i to; den nye `context_from_inputs` gjør strategiforberedelsen for både faktiske og simulerte sykluser
- **Historisk modell:** den faktiske syklusen regnes på samme rutenett med kombo 4-oppsettet, til sammenligning.
- **Antall framtider:** 100 (ca. 3 timer på denne maskinen).

## 3. Rapportene

`python run_forward_report.py` lager to sider:

**`forward_economic_report.html`** har én fane per laksepris (70, 80, 90 og 100 kr/kg) og ingen glidebrytere. Hver fane viser:
- **anbefalt regel per strategi** (høyest forventet EAV), med forventet EAV, P10–P90, sannsynlighet for tap, LCOP, slaktetidspunkt, behandlingsuker, dødelighet, andel framtider der strategien er best, og verdien av å kjenne framtiden
- **varmekart** for de to semi-lukkede to-fase-strategiene
- **graf** for strategiene med én teknologi
- **kostnader per post**
- **behandlinger og temperatur** i framtidene

**`forward_comparison_report.html`** sammenligner den simulerte syklusen med den historiske modellen (kombo 4), per pris:
- **regler:** den historisk beste regelen for hver strategi, med den beste totalt merket
- **sammenligning:** historisk mot simulert (snitt og 10–90) for økonomi (EAV, NPV, inntekt, kostnader, LCOP), produksjon (slaktetid, slaktevekt, tonn, fôr) og lus og dødelighet
- **simulert valg:** hva den simulerte modellen ville valgt, regnet på den faktiske syklusen
- **uke for uke:** behandlinger og dødelighet, fordelingen av EAV med det historiske utfallet markert, og kostnader per post

**`weekly_lice_report.html`** (fase 1) har nå også:
- **«Kort fortalt: svaret»** øverst
- **en trinnvis forklaring** av hvordan modellen brukes
- **et eksempel med Naveide syklus 5:** simulert sannsynlighet uke for uke mot de faktiske behandlingsukene. Den faktiske syklusen hadde 20 behandlingsuker, flere enn i 89 % av simuleringene, altså et tungt år.

## 4. Begrensninger

- **Ingen lusebestand:** behandlingene simuleres direkte, uten lusetall.
- **Ukjente årsaker:** «uker siden forrige behandling» gir realistiske episoder, men forklarer ikke hvorfor lokaliteten behandler.
- **Temperaturkilder:** modellen er estimert på anleggenes målte temperatur (3 m). Simuleringen bruker PreventLice-temperatur.
- **Kort historikk:** bare 2020–2025 for temperatur og 2021–2025 for behandlinger.
- **Ulik lengde:** den historiske modellen (kombo 4) kan forlenge produksjonen opptil 52 uker uten behandlinger etter den faktiske brakkleggingen. Den simulerte er like lang som den faktiske syklusen.
- **Ikke med ennå:** ingen kostnadsusikkerhet og ingen oppvarming.

## Slik kjører du

```powershell
cd "kombo 5"
$env:PYTHONIOENCODING = "utf-8"
python run_weekly_lice_model.py   # fase 1 (ca. 3 min) -> weekly_lice_report.html
python run_forward.py              # fase 2, 100 framtider (ca. 3 timer)
python run_forward_report.py       # forward_economic_report.html og forward_comparison_report.html
python -m pytest -q
```

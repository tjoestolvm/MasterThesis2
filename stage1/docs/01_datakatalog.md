# Datakatalog

> **PARTLY SUPERSEDED — 2026-09-17.** The `Status` / `Sist kjørt` columns below
> track a gitignored directory by hand and have drifted. At least ten outputs
> marked `hentet` are not on disk. Two of them, `barentswatch_lice.csv` and
> `barentswatch_treatments.csv`, are worse than stale: the fetcher that produced
> them filtered the national export down to NYTEK sites, so they are not valid
> for RQ1. That filter was removed on 2026-09-17 and the fetcher no longer writes
> a processed file at all.
>
> For what is actually on disk and where it came from, read `data/raw/MANIFEST.csv`
> and the `.meta.json` sidecars, which are generated rather than hand-maintained.
> For current Phase 1 outputs see `docs/ROADMAP.md`. Source descriptions,
> endpoints and the "Kjente svakheter" sections below remain accurate and useful.


Én oppføring per kilde. Dette er den ENESTE tabellen som sporer hva vi
faktisk har versus mangler — `docs/prosjektforslag.md` peker hit i stedet
for å duplisere den, etter at de to tabellene driftet fra hverandre en gang
(Lønnsomhetsundersøkelsens regionpåstand, rettet 20.08.2026).

Status beskriver **faktisk fremdrift**, ikke hvor vanskelig kilden er å få
tak i:
- `hentet` — script kjørt, fil ligger i `data/processed/`, klar til bruk
- `delvis` — noe hentet, men ikke fullt (f.eks. kun ett år, kun nå-status)
- `ikke startet` — ingen script bygget ennå, selv om kilden er lett
  tilgjengelig (f.eks. Akvakulturregisteret — fri nedlasting, men rørt av
  ingen fetcher ennå)
- `blokkert` — venter på en person, ikke på oss (se `docs/requests.md`)
- `hull` — finnes ikke strukturert noe sted, må parametriseres/estimeres

---

## Hva modellen trenger

| Behov | Kilde | Script | Output | Sist kjørt | Status |
|---|---|---|---|---|---|
| Lokalitetsregister, MTB, tillatelser | Akvakulturregisteret | `src/fetch/akvakulturregisteret.py` | `akvakultur_lokaliteter.csv` | 2026-08-20 | hentet — 1779 lokaliteter, 558 av 560 NYTEK-sites matchet. Filtre lagt til som flagg (`is_active`, `is_sea`, `is_commercial`), ikke fjernet rader. 3 lokaliteter har `tempcapacity < kapasitet_lok` |
| Strøm, bølge, vind, is, bunn, dybde | **NYTEK23** | `src/fetch/nytek.py` | `nytek_sites.csv` | 2026-08-18 | hentet |
| Teknologi per lokalitet, rensket | NYTEK23 | `src/fetch/nytek.py` + `src/build/technology_flags.py` | `technology_flags.csv` | 2026-08-20 | hentet — 28 lokaliteter flagget for manuell sjekk, se `02_beslutningslogg.md` |
| Lusetellinger, behandlinger | BarentsWatch | `src/fetch/barentswatch.py` | `barentswatch_lice.csv`, `barentswatch_treatments.csv` | 2026-08-20 | hentet — 2021-2025 (to trafikklysrunder), bevisst valgt vindu, se `02_beslutningslogg.md`. `Lusegrense uke`-kolonnen har tekstverdien "Ukjent" i 2021/2022/2025, må håndteres som manglende, ikke tall |
| Produksjonsområde + trafikklys, nå-status | Fiskeridir GIS | `src/fetch/produksjonsomrader.py` | `site_produksjonsomrader.csv` | 2026-08-19 | hentet — kun dagens status, ikke historikk |
| Trafikklys-historikk (5 runder, 2017-2026) | Departementets/Fiskeridir egne kunngjøringer, transkribert (ingen API) | `src/fetch/trafikklys_historikk.py` | `trafikklys_historikk.csv` | 2026-08-20 | hentet — alle 13 områder x 5 runder, kryssjekket, kildelenker i scriptet |
| Lusepress (modellert smittepress) | HI lakseluskart, NorKyst-800 + partikkelmodell | `src/fetch/hi_smittepress.py` | `hi_smittepress.csv` | 2026-09-09 | hentet — IKKE blokkert. Endepunktet er offentlig og tar lat/lon, funnet ved å lese kartappens egen JavaScript. Ukentlig, 2019–2023. Dekning kun PO4–PO13, PO1–PO3 gir null. Validert mot observerte lusetall: treffer på produksjonsområde-nivå (spearman +0,29), ikke på lokalitetsnivå (−0,02). Brukes derfor IKKE som modellinput, se `02_beslutningslogg.md` 2026-09-09 |
| Nedsenkede merder 2023-2025 | HI risikorapport 2026 | — (lest manuelt, `confidential/background/report-pdf.pdf`) | tall i `02_beslutningslogg.md`, 2026-08-24 | 2026-08-24 | delvis — full HI-datasett fortsatt blokkert via Hans, men selve risikorapporten er lastet ned og lest: 40 lokaliteter med nedsenket drift i 2025 (opp fra ~20 i 2024, ~10 i 2023), PO3-9 og PO11, 30+ mill. slaktet |
| Dødelighet, biomasse, fôr | Fiskeridir biomassestatistikk | — | — | — | hull — sjekket direkte 2026-08-24: publiseres kun aggregert til produksjonsområde/fylke/nasjonalt (Laksvel-protokollen, Veterinærinstituttet), ikke per lokalitet, av hensyn til selskapskonfidensialitet. Ikke en fetch som mangler, en grense som finnes |
| Kostnadsstruktur, konvensjonell | Lønnsomhetsundersøkelsen | — (lest manuelt fra PDF) | tall i `docs/kostnadskartlegging.md` | 2026-08-20 | delvis — nasjonale 2024-tall + spredningsintervall hentet for hånd, E1-E11 ikke strukturert |
| CAPEX/OPEX per system | finnes ikke strukturert nasjonalt, men Menon Economics (2022) har gjort en egen kostnadsanalyse for semi-lukket | — (lest manuelt, `confidential/background/Laks i semi-lukkede anlegg...pdf`) | tall i `02_beslutningslogg.md`, 2026-08-24 | 2026-08-24 | delvis for semi-lukket (dekomponert kr/kg, reelle selskapstall fra AkvaFuture/FiiZK) — fortsatt hull for lukket og nedsenkbar |
| Utviklingstillatelser 2015-2017 | Fiskeridirektoratet, offentlig | — (lest manuelt per prosjekt, `fiskeridir.no/akvakultur/utviklingstillatelser`) | tall i `02_beslutningslogg.md`, 2026-08-24 | 2026-08-24 | delvis — Salmonor/Aquatraz-vedtaket lest (323,8 MNOK totalt FoU-prosjekt, 4 generasjoner, ikke direkte "kr per merd i dag"). Akvafuture, Ocean Farming, Nordlaks, Atlantis ikke lest ennå |
| Laksepris | Nasdaq Salmon Index / Fish Pool | — | — | — | ikke startet — fant et sannsynlig åpent JSON-endepunkt (`salmonprice.com/fishpool/...`), første testspørring feilet på parametre, ikke løst |
| Avstand til naboanlegg og elver | Akvakulturregisteret (naboanlegg) + Yggdrasil/Laksefjorder (elveutløp) | `src/build/site_distances.py` | `site_distances.csv` | 2026-08-25 | hentet — flyttet ut av `notebooks/02` og utvidet til full Akvakulturregisteret-populasjon (1779 lokaliteter) i stedet for bare de 560 NYTEK-sertifiserte. Median avstand til nærmeste naboanlegg 2,9 km, til nærmeste lakseelv 6,9 km |
| Rømming, hendelsesnivå | Yggdrasil/Rømming | `src/fetch/romming.py` | `romming.csv`, `romming_per_site.csv` | 2026-08-25 | hentet — 578 hendelser, 393 lokaliteter, 1,2 mill. fisk (beste anslag). Ny kilde, funnet 2026-08-25 |
| Miljøtilstand (MOM-B, NS 9410) | Yggdrasil/Miljøtilstand_B_undersøkelser | `src/fetch/miljotilstand.py` | `miljotilstand_b.csv`, `miljotilstand_b_latest.csv` | 2026-08-25 | hentet — 11 140 rapporter (nå + historisk), 1378 lokaliteter (bredere enn NYTEK). Rapportnivå hentet, stasjonsnivå (~13k rader, sedimentdetaljer) ikke hentet ennå. Ny kilde |
| Produksjonsintensitet (biomassetetthet per vannforekomst) | Yggdrasil/Produksjonsintensitet | `src/fetch/produksjonsintensitet.py` | `produksjonsintensitet.csv` | 2026-08-25 | hentet — 8 toårsperioder 2015-2025, romlig koblet til lokalitet i `site_distances.py`. Ny kilde, dekker DNVs eget eksempel "lav tetthet av naboanlegg" |

---

## NYTEK23 anleggssertifikater

- **Endepunkt:** `https://api.fiskeridir.no/nytek-public/api/v3/certificates`
  - `?page=N&size=20` for paginering
  - `/{siteNr}` for siste sertifikat på én lokalitet
- **Enhet:** ett gyldig anleggssertifikat per lokalitet
- **Dekning:** 560 sertifikater per 18.08.2026
- **Nøkkel:** `siteNr` (lokalitetsnummer)
- **Lisens:** NLOD

**Struktur:**

```
installationCertificate
├─ siteNr, siteName, licenseHolder, accreditedInspectionBody
├─ issueDate, expiryDate, productionUnitsMax, productionUnitsPresent
├─ siteSurvey
│  ├─ currentCondition.designCurrents[]   dybde + hastighet, 10/50 år
│  ├─ waveCondition.designWaves[]          hs + tps, WIND/OCEAN/COMBINED
│  ├─ windCondition.maxSpeed[]             10/50 år
│  ├─ iceCondition.designIce               tykkelse, varighet
│  └─ bottomCondition                      metode + fritekst
├─ installationConfiguration
│  ├─ enclosures[]    degreeOfClosedness, submersibleGrade, dybde, volum,
│  │                  omkrets, materiale, layoutDesign
│  ├─ floaters[]      submersibleGrade, dimensjoner
│  ├─ rafts[]         materiale, dimensjoner
│  ├─ mooringSystems[]  linjekoordinater med ankerdybde
│  └─ auxiliaryEquipments[]  productName, productType
└─ installationAreas[]  polygon, PRODUCTION_UNIT og RAFT
```

**Kjente svakheter:**

1. **Delvis dekning.** NYTEK23 fases inn ved resertifisering. Utvalget er
   tidsavhengig og trolig ikke tilfeldig. Sannsynligvis er nyere og
   nyresertifiserte anlegg overrepresentert.
2. **`productType` er inkonsistent utfylt.** Undervannslys er flere steder
   tagget `LICE_SKIRT`. Bruk `productName` som fritekst, ikke enum-feltet.
3. **`submersibleGrade` beskriver sertifisert kapasitet, ikke faktisk drift.**
   Otervika har not kalt "Nautilus nedsenkbar not med nottak" registrert som
   `NONE`, mens flyteren er `SUBMERSIBLE`. Feltet sier hva utstyret tåler,
   ikke om merden faktisk senkes.
4. **Åpenbare inntastingsfeil.** Nøter med `depth: 1`, iskoeffisienter som
   varierer med tre størrelsesordener mellom nabolokaliteter.
5. Vedlagte PDF-er (sertifikat, inspeksjonsrapport, lokalitetsrapport,
   strømmålinger som CSV) er merket `classified: true` og krever trolig
   autentisering via `nytek-protected`.

---

## Fiskeridirektoratet, øvrig

**Akvakulturregisteret.** Lokalitetsregister med koordinater, MTB, art,
tillatelseskategori, selskap. Nedlastbart regneark, ingen API nødvendig.
Ryggraden i datasettet.

**Statistikkbanken (PxWeb).** `statistikkbanken.fiskeridir.no`, alternativt
`havniauge.fiskeridir.no`. Årlig offisiell statistikk. Nettsiden har en
"API-spørring for denne tabellen"-knapp som genererer forespørselen.
Tabell A.08.001b: kjøp av varige driftsmidler per år og utstyrstype
(annet, bygninger, sjøanlegg, transportmidler). Nasjonalt aggregat, ikke
per lokalitet og ikke per produksjonssystem.

**Lønnsomhetsundersøkelsen for laks og regnbueørret.** Produksjonskostnad per kg
delt på smolt, fôr, forsikring, lønn, avskrivning, annen drift og finans, etter
størrelsesgruppe (Små/Mellomstore/Store, tabeller E2-E4) og for hele landet
(E1). **Ingen regional inndeling** — sjekket direkte mot 2024-rapportens
tabelloversikt (tabeller E1-E11), ingen tabell bryter ned på region eller
landsdel. Rapporten har derimot "spredningstabeller" (E.6.1-E.6.3) med
kostnad/fôrfaktor/driftsmargin for hvert enkelt selskap i utvalget (75
selskap i 2024), men anonymisert til rangering + verdi — ikke selskapsnavn
eller lokasjon, så vi kan ikke rekonstruere en regional fordeling selv fra
offentlig tilgjengelige tall. Viktigste kostnadskilde likevel, og
spredningstabellene gir et reelt empirisk intervall å sette CAPEX/OPEX-spenn
fra (sum kostnad pr. kg spente fra 37,38 til 98,32 kr i 2024). Begrensning:
respondentene driver i all hovedsak konvensjonelle åpne merder, så dette gir
et godt dokumentert grunnlag for én teknologi og ingenting for de andre.
Modellen bør derfor kalibrere det konvensjonelle tilfellet mot denne og
uttrykke alternativene som eksplisitte avvik.

**Biomassestatistikk.** Månedlig per lokalitet: stående biomasse, antall fisk,
fôrforbruk, dødelighet.

**Yggdrasil / ArcGIS Hub.** Geodata: lokalitetspunkter, fortøyningslinjer,
produksjonsområder, NYTEK-flåter. GeoJSON via ArcGIS REST.

---

## Øvrige kilder

| Kilde | Innhold | Tilgang |
|---|---|---|
| BarentsWatch Fiskehelse | Lus, behandlinger, sykdomsstatus per lokalitet/uke | Åpent API, krever gratis klientregistrering |
| NorKyst-800 (HI) | Strøm, temperatur, salinitet, 800 m oppløsning | THREDDS/OPeNDAP, netCDF |
| HI risikorapport | Bl.a. omfang av nedsenkede merder | PDF, datasett må etterspørres |
| Veterinærinstituttet | Fiskehelserapporten, dødelighetsårsaker | PDF, årlig |
| Nasdaq Salmon Index | Spot- og terminpriser | Delvis åpent |
| NORCE-rapport 41-2022 | Kostnadsdrivere i oppdrett | PDF via UiS |
| Havbruksmeldingen | Foreslått lusekvoteregime | regjeringen.no |

---

## Kostnadsankere

Fra Hans Berg Nåvik, DNV, e-post 22.05.2026. Ikke systematiserte tall,
plukket fra rapporter og bransjeoppslag.

- Lukket merd: 60 til 120 MNOK
- Ocean Farm 1: rundt 1 mrd NOK å utvikle og bygge, i drift siden 2017,
  rundt 100 MNOK i driftskostnad inkludert oppgradering i 2022

Disse er utgangspunkt for intervallparametriseringen, ikke punktestimater.

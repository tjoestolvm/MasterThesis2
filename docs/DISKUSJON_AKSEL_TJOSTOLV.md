# Diskusjonspunkter: Aksel og Tjøstolv

Punkter vi går gjennom sammen før vi låser modellen. Hvert punkt beskriver hvordan Kombo regner i dag (Tjøstolv sin modell med Aksels postsmoltstrategier), hvordan Aksels versjon regnet, hvilke alternativer vi har og hva vi må bestemme. Skriv beslutningen og datoen i feltet nederst i hvert punkt. Endrer vi noe, må også `config/`, koden og Word-spesifikasjonen (`docs/build_supervisor_model.py`) oppdateres.

Tallene er fra Naveide, syklus 5 (utsett 05.09.2022), 7 % real rente, 2024-kroner.

Status: ☐ ikke diskutert · ◐ diskutert, ikke bestemt · ☑ bestemt

---

## 1. Antall semi-lukkede enheter ☐

**I dag (Kombo):**
- **Semi-lukket gjennom hele syklusen:** 3 enheter à 60 000 m³ (`config/scenarios/naveide.json`, `"cages": 3`) med en tetthetsgrense på 45 kg/m³.
- **Postsmoltfasen i to-fase-strategiene:** 1 enhet (`nursery_cages: 1`) med et unntak som tillater 600 000 fisk i én enhet (`nursery_max_fish_per_cage`).

**Hvorfor 3 enheter?**
- 600 000 fisk ÷ 3 = 200 000 fisk per enhet. Det er nøyaktig modellens grense per merd (`max_fish_per_cage = 200 000`). **3 er altså det minste antallet som er lovlig i modellen**, ikke et tall vi har valgt ut fra driften.
- Tettheten er ikke det som begrenser. Høyeste biomasse er 2 976 t, som gir maks **16,2 kg/m³**, godt under taket på 45 kg/m³.
- Grensen på 200 000 fisk per merd kommer fra regelverket for åpne merder. Det er ikke sikkert at den gjelder for semi-lukkede enheter.

**Aksel:**
- Aksel brukte **6 enheter**, fordi oppsettet på 6 merder gjaldt når det ikke var satt noen egen verdi.

**Effekt på økonomien:**
- Biologien endres ikke av antall enheter, fordi vekst og dødelighet ikke avhenger av tetthet i modellen. Det er bare kapital, vedlikehold og strøm som skalerer med antallet.

  | | 3 enheter | 6 enheter |
  |---|---:|---:|
  | Kapital per år | 22,9 mill. kr | 42,1 mill. kr |
  | Vedlikehold per år | 4,8 mill. kr | 8,3 mill. kr |
  | Strøm per år | 1,2 mill. kr | 2,3 mill. kr |
  | **LCOP** | **84,98 kr/kg** | **98,02 kr/kg** |
  | EAV ved 100 kr/kg | 27,3 mill. kr | 3,6 mill. kr |

  6 enheter finnes allerede som et sensitivitetstilfelle (`semi_closed_6_cages` i `config/economics/sensitivity.json`).
- Antall enheter er dermed **den enkeltantakelsen som betyr mest for om semi-lukket lønner seg.**

**Postsmoltenheten:**
- Tettheten ved overføring er 10 kg/m³ ved 1 000 g og 20,5 kg/m³ ved 2 000 g. Én enhet holder altså også for 2 000 g-varianten.
- Postsmoltlokaliteten bærer likevel en hel fôrflåte, en arbeidsbåt og 7 årsverk alene (se punkt 3).

**Alternativer:**
- a) Beholde 3 enheter, altså minimum gitt grensen på 200 000 fisk per merd.
- b) Bruke 6 enheter, som er samme antall merder som åpen merd og Aksels valg.
- c) Dimensjonere ut fra tetthet: biomassen ved slakt (ca. 3 000 t) ÷ (60 000 m³ × ønsket driftstetthet). For eksempel gir 25 kg/m³ 2 enheter, mens 16 kg/m³ gir 3.
- d) Velge antall ut fra en faktisk leverandørløsning (for eksempel Aquatraz-konsept og lokalitetssøknader) og dokumentere kilden.
- e) Kjøre både 3 og 6 enheter i hovedresultatene, ikke bare som sensitivitet.

**Spørsmål:**
- Gjelder grensen på 200 000 fisk per merd for semi-lukkede enheter?
- Hvilken tetthet er realistisk i drift (ikke bare tillatt) i en semi-lukket enhet?
- Skal semi-lukket ha samme antall merder som åpen merd for å gjøre sammenligningen «rettferdig», eller skal hver teknologi dimensjoneres for seg?
- Er det realistisk med én postsmoltenhet med 600 000 fisk?

**Beslutning:** _______________________ (dato: ______)

---

## 2. Kostnad for flytting av fisk (overføring av postsmolt) ◐

**I dag (Kombo), endret 15.10.2026:**
- **100 000 kr per overføring** fra fase 1 til fase 2, etter Aksels beslutning. Parameteren heter `transfer_cost_nok_per_transfer` i `config/economics/shared.json` og har status «assumption». Kostnaden bokføres ved slutten av siste uke i semi-lukket fase og vises som egen post («Overføring (fase 1 → 2)») i rapporten.
- Effekt på Naveide syklus 5: +0,04–0,05 kr/kg på break-even (LCOP) for to-fase-strategiene. Beløpet er altså lite sammenlignet med de andre kostnadene.
- Før endringen hadde Kombo ingen direkte overføringskostnad.
- I biologien koster overføringen bare **3 fastedøgn**, altså tapt vekst og fôr den uka (`transfer_fasting_days`). Det er ingen dødelighet ved overføring (`transfer_deaths = 0`).
- Indirekte kostnad: postsmoltlokaliteten og matfisklokaliteten betales parallelt i 10 uker etter overføringen (se punkt 3).

**Aksel:**
- 100 000 kr per overføring, uansett antall fisk og avstand (`transfer_cost_per_event_kr`).

**Alternativer:**
- a) Fast beløp per overføring, som hos Aksel. Dette er enkelt, men uavhengig av hvor mye fisk som flyttes.
- b) Kostnad per kg flyttet. Brønnbåt prises gjerne per kg eller per tur, så 2 000 g-varianten flytter dobbelt så mye biomasse som 1 000 g.
- c) Kostnad per tur: antall turer = biomasse ÷ brønnbåtens kapasitet × pris per tur.
- d) Legge til dødelighet ved overføring (for eksempel 0,5–1 %), med kilde.
- e) Avstand: flytting innen samme lokalitet eller mellom lokaliteter. Kombo antar i dag to separate lokaliteter i økonomien.

**Spørsmål:**
- Er Tjøstolv enig i 100 000 kr per overføring? Trenger vi en kilde?
- Finnes det kilder på brønnbåtpriser og dødelighet ved overføring av postsmolt?
- Skal overføringen skje innen samme lokalitet eller mellom to lokaliteter? Det avgjør også punkt 3.

**Beslutning:** 100 000 kr per overføring, fast beløp (Aksel, 15.10.2026). Gjenstår: om kostnaden skal skaleres med biomasse og om vi skal legge inn dødelighet ved overføring.

---

## 3. Kapitalkostnader over tid ☐

**I dag (Kombo), `src/economics/cashflows.py`:**
1. **Hver komponent har egen investering og levetid.** Den gjøres om til en fast årlig **annuitet**, `I · r / (1 − (1+r)^−n)`. Det betyr lik betaling hvert år gjennom levetiden, med rente og uten restverdi.

   | Komponent | Investering | Levetid | Per år |
   |---|---:|---:|---:|
   | Fôrflåte + arbeidsbåt (per lokalitet) | 25,9 mill. kr | 10 år | 3,69 mill. kr |
   | Åpen merd (ring 8 år, not 3 år, utstyr 3 år) | 3,80 mill. kr | | 0,84 mill. kr |
   | Nedsenkbar (åpen merd + 1 mill. kr over 10 år) | 4,80 mill. kr | | 0,98 mill. kr |
   | Semi-lukket enhet | 58,26 mill. kr | 15 år | 6,40 mill. kr |

2. Årsbeløpet gjøres om til en **lik ukesbetaling** med samme nåverdi, og betales **hver uke lokaliteten er i bruk, også de 10 ukene med brakklegging**. Uke 0 (utsett) har ingen kapitalkostnad.
3. **Vedlikehold** er 5 % av investeringen per år (2 % for semi-lukket). Det påløper i samme uker som kapitalen. **Strøm** til semi-lukket påløper bare i produksjonsukene.
4. Per anlegg blir det:

   | Anlegg | Kapital per år | Per uke | Vedlikehold per år | Lønn per år |
   |---|---:|---:|---:|---:|
   | Åpen merd (6 merder) | 8,73 mill. kr | 162 000 kr | 2,44 mill. kr | 6,43 mill. kr |
   | Nedsenkbar (6 merder) | 9,58 mill. kr | 178 000 kr | 2,74 mill. kr | 6,43 mill. kr |
   | Semi-lukket (3 enheter) | 22,88 mill. kr | 426 000 kr | 4,79 mill. kr | 7,50 mill. kr |
   | Postsmoltanlegg (1 enhet) | 10,09 mill. kr | 188 000 kr | 2,46 mill. kr | 7,50 mill. kr |

5. **To-fase-strategiene betaler for to lokaliteter:**
   - Postsmoltlokaliteten betales fra utsett til overføring, **pluss sine egne 10 uker brakklegging**.
   - Matfisklokaliteten betales fra overføring til og med slakt og brakklegging.
   - Hver lokalitet bærer **sin egen fôrflåte, arbeidsbåt og lønn** (7 årsverk på postsmoltlokaliteten).
   - EAV og produksjon per år regnes per år på matfisklokaliteten. Det forutsetter at postsmoltanlegget brukes av andre kohorter resten av tiden.
6. Det **implisitte premisset** er at utstyret går i identiske sykluser hele levetiden. Raskere slakt gir dermed lavere kapitalkostnad per kg, fordi syklusen blir kortere.

**Aksel:**
- Én pris per merd og 30 års levetid for alt, uten fôrflåte, arbeidsbåt eller vedlikehold.
- Den nominelle tabellen fordeler investeringen lineært uten rente, mens nåverditabellen bruker annuitet. De to tabellene er derfor ikke konsistente.
- Kostnadsperioden er fra utsett til observert brakkslutt, og er dermed lik for alle strategier.

**Spørsmål:**
- Er det riktig at postsmoltlokaliteten får en hel fôrflåte og 7 årsverk for én enhet? Alternativet er å dele lokalitetskostnadene, eller å anta postsmoltenheten på samme lokalitet som matfisken.
- Skal brakkleggingsukene bære kapital og lønn, slik de gjør i dag?
- Er levetidene rimelige (not og utstyr 3 år, semi-lukket 15 år mot 20 års designlevetid)? Bør vi ha med restverdi?
- Bør vi bytte navn på «udiskontert» i rapporten? Annuitetene har rente i seg, så totalen er ikke helt udiskontert.

**Beslutning:** _______________________ (dato: ______)

---

## 4. Prisenhet: sløyd eller levende vekt ☐

**I dag (Kombo):** prisen gjelder per kg **sløyd** vekt, og inntekten er pris × 0,833 × levende vekt.

**Aksel:** prisen gjaldt per kg **levende** vekt. Med samme prisscenarioer (75/100/125) gir det ca. 20 % høyere inntekt for samme fisk.

**Spørsmål:** Hvilken enhet bruker vi i oppgaven? Bransjens priser (for eksempel NASDAQ/SSB) oppgis per kg sløyd.

**Beslutning:** _______________________ (dato: ______)

---

## 5. «Annen drift»: 14,78 eller 20,22 kr/kg ☐

**I dag (Kombo):** 14,78 kr per kg sløyd. Det er «annet» (12,32) pluss produksjonsavgift (0,82) per kg rund, × 1,125. Fiskehelse (3,65) og miljø/vedlikehold (3,44) er trukket ut, fordi behandlinger og vedlikehold modelleres separat.

**Aksel:** 20,22 kr per kg levende ≈ 12,32 + 0,82 + 3,65 + 3,44, altså med fiskehelse og vedlikehold. Behandlinger og vedlikehold blir dermed trolig **dobbelttelt**.

Forskjellen utgjør ca. 22 mill. kr per syklus for åpen merd.

**Beslutning:** _______________________ (dato: ______)

---

## 6. Lønn: fast per tid eller per kg ☐

**I dag (Kombo):** 6 årsverk (+1 for semi-lukket) × 1,07 mill. kr per år, betalt hver uke, også under brakklegging. Raskere strategier får lavere lønnskostnad.

**Aksel:** 3,72 kr per kg slaktet, uavhengig av tid.

**Spørsmål:** Hva er mest realistisk for en lokalitet? Det avgjør om raskere vekst gir en økonomisk fordel.

**Beslutning:** _______________________ (dato: ______)

---

## 7. Lisenskostnad (MTB) ☐

**I dag (Kombo):** stående biomasse × 270 000 kr per tonn × 7 % per år, altså alternativkostnaden ved kapasiteten. På Naveide utgjør det 20–26 mill. kr per syklus (8–12 kr/kg). Strategier som binder mindre biomasse over tid (rask vekst, kortere syklus) tjener på dette. I rødt område er 6 % av MAB fritatt for semi-lukket.

**Aksel:** ingen lisenskostnad.

**Spørsmål:** Skal den være med i hovedresultatet, eller bare som sensitivitet? Er 270 000 kr per tonn (2026-pris) riktig grunnlag?

**Beslutning:** _______________________ (dato: ______)

---

## 8. Behandlingskostnad: sum eller maks per uke ☐

**I dag (Kombo):** én behandling per uke. Kostnaden er høyeste dekning den uka × antall merder × 100 000 kr. Ukjent dekning gir 0 kr.

**Aksel:** summen av alle behandlingene samme dag. Ukjent dekning stopper kjøringen.

På Naveide syklus 5, åpen merd, gir det 48 behandlede merder i Kombo mot 59 merd-ekvivalenter hos Aksel.

**Beslutning:** _______________________ (dato: ______)

---

## 9. Biologiske regler som påvirker økonomien ☐

| | Kombo i dag | Aksel |
|---|---|---|
| Slakt | Hele kohorten ved 5,0 kg | Merd for merd, én per uke, 4,5–5,5 kg |
| Nedsenkbar | Beholder R^0,5 av luse-behandlingene (ca. 27 % på Naveide) | Beholder annenhver |
| Ekstra uker etter observert brakklegging | Inntil 52 uker, uten behandlinger. Det favoriserer trege strategier litt. | Ingen |

**Beslutning:** _______________________ (dato: ______)

---

## 10. Dokumentasjon ☐

- Word-spesifikasjonen (`docs/Naveide_mathematical_model.docx`) beskriver ennå ikke semi-lukket → nedsenkbar eller variantene på 700/1 500/2 000 g. Den må bygges på nytt med `python docs/build_supervisor_model.py` når vi har bestemt oss.
- README sier at økonomiparameterne er `missing`. Det er utdatert.

---

## 11. Fast pris eller sesong- og størrelsespris ◐

**I dag (kombo 2):** fast laksepris per kg sløyd (prisrutenett 60–140 kr/kg i `config/optimisation.json`). Prisen er lik uansett slakteuke og fiskestørrelse. Beslutning 15.10.2026: fast pris inntil videre.

**For fast pris:**
- Enkelt og gjennomsiktig. Resultatene kan leses som break-even (LCOP) og EAV ved et prisnivå, uten en prismodell som må forsvares.
- Skiller teknologieffekten fra markedseffekten. Forskjellene mellom strategiene skyldes da biologi og kostnader, ikke at en strategi tilfeldigvis slakter i en uke med høy pris.
- Ingen fare for å tilpasse optimum til historiske pristopper som ikke kommer igjen (etterpåklokskap i prisen i tillegg til i temperaturen).
- Kan kombineres med Monte Carlo senere, der prisen trekkes fra en fordeling.

**Mot fast pris:**
- **Ingen premie for stor fisk.** I praksis er prisen per kg høyere for 5–6 kg enn for 3–4 kg (NASDAQ-vektklasser; Føsund og Strandkleiv 2021, tabell 7.3: 47 kr/kg for 2–3 kg mot 57 kr/kg for 5–6 kg). Med fast pris trekkes optimum mot lave slaktevekter og raske sykluser. I de første kjøringene havner to-fase-strategiene på nedre grense, 3 kg.
- **Ingen sesong.** Laksepris har et tydelig sesongmønster (ofte høy vår, lavere høst). Siden modellen gir slakteuke, er det nettopp her en tidsavhengig pris ville gitt nytt innhold.
- Optimeringen blir mindre interessant: uten prisgevinst ved å vente er avveiningen bare vekst mot tidskostnad.

**Mulige løsninger senere:** (a) størrelsesavhengig pris med NASDAQ-snitt per vektklasse, eventuelt med normalfordelt vekt i slaktet (som Føsund og Strandkleiv 2021, kapittel 5.1.1); (b) historisk ukepris i slakteuken; (c) begge, som scenario ved siden av fast pris.

**Beslutning:** Fast pris nå (Aksel, 15.10.2026). Vurderes igjen sammen med Monte Carlo.

---

## 12. Ny vekst- og FCR-tabell: 5–15 °C ◐

**I dag (kombo 2):** Skretting-tabellen fra Føsund og Strandkleiv (2021), vedlegg B (`data/growth/skretting_fosund2021_sgr.csv`), med vektavhengig FCR (0,81 ved 100 g til 1,35 ved 5,5 kg) ved ukens gjennomsnittsvekt. Den erstatter Havbrukslare-tabellen (2012) og konstant FCR 1,25. Beslutning: Aksel, 15.10.2026.

**Problem:** Tabellen dekker bare 5–15 °C og 100–5 500 g. Utenfor brukes grenseverdien («clamp»):
- Vinteruker under 5 °C får veksten ved 5 °C. Det overvurderer trolig veksten i nord (Skarvberget) og i kalde vintre.
- Sommeruker over 15 °C får veksten ved 15 °C. Tabellen faller allerede fra 14 til 15 °C, så effekten er trolig liten.
- **Slaktevekt over 5,5 kg vurderes ikke, fordi tabellen slutter på 5,5 kg.** Rutenettet stopper derfor på 5,5 kg. Å gå til 6 kg ble vurdert, men forkastet (Aksel, 15.10.2026). Da måtte vekst og FCR holdes på verdiene ved 5,5 kg. Vekstraten faller og FCR stiger normalt med vekt, så fisk over 5,5 kg ville vokst for fort og fått for billig fôr i modellen.
- **Konsekvens:** Mange optimum ligger på 5,5 kg (øvre grense). Det sanne optimum kan da ligge over 5,5 kg, og EAV ved optimum er en nedre grense for hva større fisk kunne gitt. Dette må nevnes i oppgaven. Det kan løses senere med en tabell eller vekstmodell som dekker over 5,5 kg.

Rapporten viser antall uker under 5 °C og over 15 °C per strategi.

**Spørsmål:** Er clamp akseptabelt? Alternativet er å skjøte på med 2012-tabellen under 5 °C, eller å avvise lokaliteter med mange slike uker.

**Beslutning:** _______________________ (dato: ______)

---

## 13. Optimum i hjørnet for to-fase-strategiene ◐

**Funn i de første kjøringene:** For semi-lukket → åpen og semi-lukket → nedsenkbar lå optimum på kanten av rutenettet: overføring ved 2,5 kg (øvre grense) og slakt ved 3 kg (nedre grense). EAV ble 2–3 ganger høyere enn for åpen merd (116 mot 39 mill. kr/år på Naveide syklus 4), selv om NPV per kohort og LCOP var omtrent like.

**Årsak (regneteknisk, ikke biologi):** EAV fordelte NPV-en for én kohort bare over ukene på matfisklokaliteten (fase 2 + brakk), for eksempel 15 uker, og ikke over hele kohortens tid (42 uker i semi-lukket + 15 uker = 57 uker). Kostnadene i fase 1 var med, men tiden i fase 1 var «gratis». Modellen antok dermed i praksis at flere semi-lukkede anlegg leverte fisk parallelt til én matfisklokalitet, og presset mest mulig vekst inn i fase 1 og slaktet så tidlig som mulig.

**Endret (2026-10-15):** EAV og produksjon per år regnes nå over hele kohorten, fra utsett i fase 1 til brakkperioden etter slakt er over (`cycle_weeks` i `src/economics/cashflows.py`). Det er samme grunnlag som for åpen, nedsenkbar og semi-lukket merd alene. På Naveide syklus 4 flytter optimum seg da til slakt ved 5–5,5 kg, og EAV for semi-lukket → åpen blir omtrent som for åpen merd (~39 mill. kr/år).

**Gjenstår å diskutere:**
- a) **Lokalitetspar 1:1 som sensitivitet:** én semi-lukket enhet betjener én matfisklokalitet, og en ny kohort settes ut så snart enheten er ledig. Tiden blir da max(fase 1 + brakk, fase 2 + brakk). Da bør begge anleggenes faste kostnader løpe hele tiden, også når et anlegg står tomt.
- b) Ledig tid i det semi-lukkede anlegget (under fase 2) betales ikke av kohorten nå. Det er riktig hvis anlegget brukes av andre kohorter i mellomtiden, men gir et for billig fase 1 hvis det står tomt.

**Beslutning:** _______________________ (dato: ______)

---

## 14. Grensene i rutenettet ☐

Slaktevekt 3,0–5,5 kg (0,25 kg steg), overføringsvekt 300–2 500 g (100 g steg), prisrutenett 60–140 kr/kg. **Øvre slaktevekt er 5,5 kg fordi vekst- og FCR-tabellen slutter der (punkt 12); 6 kg ble vurdert og forkastet 15.10.2026.** Et optimum på 5,5 kg betyr at større fisk kanskje hadde vært bedre, men modellen kan ikke vurdere det. Et optimum på grensen er merket i rapporten.

**Spørsmål:** Er 3 kg en rimelig nedre slaktevekt? Er 2,5 kg en rimelig øvre overføringsvekt for én semi-lukket enhet med 600 000 fisk (30 kg/m³ ved 3 kg)?

**Beslutning:** _______________________ (dato: ______)

---

## 15. Monte Carlo og kostnadsjustering ◐

**I dag (kombo 3, Naveide syklus 5):** Alle de 10 kostnadspostene (fôr, smolt, lusebehandling, slakt og frakt, annen drift og forsikring, lønn, kapital, vedlikehold og energi, lisens, overføring) kan justeres med glidebrytere fra 50 til 150 % i rapporten. I Monte Carlo trekkes de 10 000 ganger, uavhengig og jevnt fordelt mellom 50 og 150 %. Laveste verdi er 50 %, så ingen kostnad kan bli negativ. Biologi, slaktede kilo og laksepris trekkes ikke. Beslutning: Aksel, 15.10.2026 (opptil og med ±50 %, per kostnadspost).

**Resultat ved 100 kr/kg:** Semi-lukket → nedsenkbar er beste strategi i 90 % av trekkene, nedsenkbar i 9 %. Sannsynligheten for tap er under 2 % for alle strategier. Optimal regel for åpen merd og semi-lukket → åpen er følsom for kostnadene (regelen ved 100 % er fortsatt optimal i bare 11 og 35 % av trekkene). Nedsenkbar og semi-lukket alene er robuste (93 og 99,9 %).

**Forutsetninger å diskutere:**
- a) **Samme spenn for alle poster.** ±50 % er stort for poster vi kjenner godt (smolt, fôr) og kanskje lite for capex i semi-lukket. Alternativ: eget spenn per post med kilder (for eksempel Fiskeridirektoratets lønnsomhetsundersøkelse for spredning mellom år og selskaper).
- b) **Jevn fordeling.** Alle verdier i spennet er like sannsynlige. Trekantfordeling med topp på 100 % kan velges i `config/optimisation.json` og gir smalere fordeling.
- c) **Uavhengige trekk.** I virkeligheten henger for eksempel fôrpris og smoltpris sammen (råvarepriser), og capex og vedlikehold. Uavhengige trekk undervurderer trolig spredningen i totalkostnaden.
- d) **Capex per teknologi (løst i kombo 4).** Capex trekkes og justeres nå for åpen merd, nedsenkbar merd, semi-lukket enhet og lokalitet hver for seg. Spennet er fortsatt ±50 % for alle; usikkerheten for semi-lukket er trolig større. Rente og levetider kan justeres i rapporten, men trekkes ikke i Monte Carlo.
- e) **Biologi og pris.** Usikkerhet i vekst, dødelighet, lus og laksepris er ikke med ennå. Biologi krever ny simulering per trekning.

**Beslutning:** _______________________ (dato: ______)

---

## 16. Lusebehandlinger og tidlig slakt ☐

**Funn (kombo 3, Naveide syklus 5):** Åpen merd har optimum ved 4 kg (slakt 9. oktober 2023). Ved 5 kg slaktes fisken 11. desember og får 16 behandlingsuker i stedet for 10 (4,8 mot 3,0 mill. kr og 20 100 mot 12 700 døde fisk). Det tidlige optimumet skyldes altså mange rapporterte behandlinger høsten 2023. Det samme gjelder semi-lukket → åpen (4,25 kg, 7 mot 12 behandlingsuker ved 5,25 kg).

**Problem:** Behandlingene er de rapporterte på lokaliteten, og modellen har ingen lusemodell. Optimum utnytter at vi vet når behandlingene kom (etterpåklokskap). Høsten 2023 kan ha vært spesiell.

**Spørsmål:** Skal vi bruke en robust regel over flere sykluser og lokaliteter, eller en enkel lusemodell (for eksempel behandlingsrate per uke etter sesong og lokalitet) i stedet for de faktiske ukene?

**Beslutning:** _______________________ (dato: ______)

---

## Andre punkter

_(legg til her)_

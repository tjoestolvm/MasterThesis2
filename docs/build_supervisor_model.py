"""Build the reviewed model specification with editable Office Math equations.

Run from any directory with Python 3; only the standard library is required.
The prose/equations are a reviewed snapshot, not automatically inferred code.
"""
from pathlib import Path
from xml.etree import ElementTree as E
from zipfile import ZipFile, ZIP_DEFLATED
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from aquaculture_model.config import ModelConfig

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
E.register_namespace('w', W)
E.register_namespace('m', M)
def node(tag, text=None, **attrs):
    prefix, name = tag.split(':')
    ns = {'w': W, 'm': M}[prefix]
    e = E.Element(f'{{{ns}}}{name}', {f'{{{ns}}}{k}': str(v) for k, v in attrs.items()})
    e.text = text
    return e
def add(parent, *children):
    for child in children:
        if isinstance(child, str): child = run(child)
        parent.append(child)
    return parent
def run(text): return add(node('m:r'), node('m:t', str(text)))
def seq(*x): return add(node('m:e'), *x)
def sub(x, s): return add(node('m:sSub'), seq(x), add(node('m:sub'), s))
def sup(x, s): return add(node('m:sSup'), seq(x), add(node('m:sup'), s))
def frac(a, b): return add(node('m:f'), add(node('m:num'), a), add(node('m:den'), b))
def par(*x): return add(node('m:d'), seq(*x))
def sumop(symbol, lower, upper, expr):
    return add(node('m:nary'), add(node('m:naryPr'), node('m:chr', val=symbol), node('m:limLoc', val='undOvr')),
               add(node('m:sub'), lower), add(node('m:sup'), upper), seq(expr))
doc = node('w:document'); body = E.SubElement(doc, f'{{{W}}}body')
def p(text='', style=None):
    el = node('w:p')
    if style: el.append(add(node('w:pPr'), node('w:pStyle', val=style)))
    add(el, add(node('w:r'), node('w:t', text)))
    body.append(el)
    return el
def page(title):
    if len(body): body.append(add(node('w:p'), add(node('w:r'), node('w:br', type='page'))))
    p(title, 'Heading1')
eqnum = 0
def eq(*parts):
    global eqnum
    eqnum += 1
    el = node('w:p')
    el.append(add(node('w:pPr'), node('w:pStyle', val='Equation')))
    el.append(add(node('m:oMathPara'), add(node('m:oMath'), *parts, f'    ({eqnum})')))
    body.append(el)
def table(headers, rows, widths=None):
    widths = widths or [int(9600 / len(headers))] * len(headers)
    t = node('w:tbl')
    borders = node('w:tblBorders')
    for side in ('top','left','bottom','right','insideH','insideV'):
        borders.append(node('w:'+side, val='single', sz=4, color='D5DDE5'))
    t.append(add(node('w:tblPr'), node('w:tblW', w=9600, type='dxa'), node('w:tblLayout', type='fixed'), borders))
    t.append(add(node('w:tblGrid'), *[node('w:gridCol', w=x) for x in widths]))
    for i, row in enumerate([headers] + list(rows)):
        tr = node('w:tr'); props = add(node('w:trPr'), node('w:cantSplit'))
        if i == 0: props.append(node('w:tblHeader'))
        tr.append(props)
        for width, value in zip(widths, row):
            tc = node('w:tc'); pr = add(node('w:tcPr'), node('w:tcW', w=width, type='dxa'))
            if i == 0: pr.append(node('w:shd', fill='E8EFF5'))
            tc.append(pr)
            pp = add(node('w:p'), add(node('w:pPr'), node('w:pStyle', val='TableText')))
            pp.append(add(node('w:r'), node('w:t', str(value))))
            tc.append(pp); tr.append(tc)
        t.append(tr)
    body.append(t)

c = ModelConfig()
setup = json.loads((ROOT/'config/scenarios/naveide_setup.json').read_text(encoding='utf-8-sig'))
strategies = json.loads((ROOT/'config/scenarios/naveide.json').read_text(encoding='utf-8-sig'))
staged = json.loads((ROOT/'config/scenarios/semi_closed_to_open.json').read_text(encoding='utf-8-sig'))

page('Salmon production model')
p('Mathematical specification • Supervisor discussion copy', 'Subtitle')
p('Naveide (locality 11611) | Current implementation snapshot | 2 October 2026')
p('Purpose. Compare conventional, submerged, semi-closed and semi-closed-to-open production under shared biological equations and an explicit harvest policy. This document consolidates the current implementation; the earlier revision history remains in Naveide_mathematical_model_v0_2.docx.')
p('Scope. A deterministic, weekly, expected-value model. Technology changes temperature exposure, retained interventions, background mortality and declared physical limits. It does not directly increase TGC or improve FCR. Costs, optimisation, disease, oxygen-dependent growth and repeated-cohort scheduling are not implemented.')
p('Time and notation', 'Heading2')
p('Week t begins on the source date and ends seven days later. Index j identifies a cage within the active stage; t = 0 is stocking. Weights in the equations are grams unless stated otherwise. Superscript + denotes the end-week biological state before collection. Fish counts are continuous expected values.')
table(['Symbol', 'Meaning / unit'], [
('Nⱼ,ₜ ; Wⱼ,ₜ', 'Fish count and mean individual weight at week start; fish and g'),
('Tₜ ; θₜ ; γ', 'Weekly temperature, capped temperature (°C), TGC coefficient'),
('qₜ ; dₜ ; δₜ', 'Treatment coverage, fasting days and negative next-week TGC change'),
('hⱼ,ₜ', 'Additional fasting days for harvest or transfer'),
('bₜ ; pₜ', 'Background and conditional treatment mortality probabilities per week'),
('Hⱼ,ₜ ; Qⱼ,ₜ ; Fⱼ,ₜ', 'Harvested fish, harvested live biomass (kg), feed (kg)'),
('Vⱼ ; ρmax ; M', 'Cage volume (m³), density ceiling (kg/m³), site MAB (kg)'),
('L ; μ ; a', 'Mortality reference horizon (weeks), reference loss, calibrated scale'),
])
p('Interpretation. Activity/fallowing dates are available, but observed fish weights, stocking and mortality are not. Results are conditional scenario comparisons and historical plausibility checks, not validated predictions of site production or profitability.')

page('1. Temperature and individual growth')
p('PreventLice exposure is the uniform average over every integer depth in the selected band and every day of the source week. All seven days and all selected depths must be available; the comparison does not fill missing profiles. These are environmental model inputs, not observations of fish occupancy.')
eq(sub('T','t'), ' = ', frac('1', seq('7', sub('n','z'))), sumop('∑','d = 1','7',sumop('∑','z ∈ Z','',sub('T','t,d,z'))), ' ;   ', sub('θ','t'), ' = min', par(sub('T','t'), ', 14'))
p('Z is the selected set of depths and n_z its size. The cap is applied after weekly averaging. The implemented response plateaus above 14°C; it does not model thermal stress or reduced growth at high temperature.')
eq('g', par('W, γ, θ'), ' = ', sup(par(sup('W',frac('1','3')), ' + ', frac(seq('7γθ'),'1000')), '3'), ' − W')
p('The base coefficient γ is 2.5 in the implementation’s grams/days convention. Treatment recovery is a weighted mixture of gains, rather than an average TGC inserted into the cube. At stocking, previous-week coverage and penalty are zero.')
eq(sup(sub('g','j,t'),'0'), ' = g',par(sub('W','j,t'), ', γ, ',sub('θ','t')), ' ;   ',sup(sub('γ','t'),'r'), ' = max',par('0, γ + ',sub('δ','t−1')))
eq(sup(sub('g','j,t'),'r'), ' = g',par(sub('W','j,t'), ', ',sup(sub('γ','t'),'r'), ', ',sub('θ','t')))
eq(sub('G','j,t'), ' = ',par('1 − ',sub('q','t−1')),sup(sub('g','j,t'),'0'), ' + ',sub('q','t−1'),sup(sub('g','j,t'),'r'))
eq(sub('R','j,t'), ' = ',par('1 − ',sub('q','t')), 'max',par('0, 1 − ',frac(sub('h','j,t'),'7')), ' + ',sub('q','t'), 'max',par('0, 1 − ',frac(seq('max',par(sub('d','t'), ', ',sub('h','j,t'))),'7')))
eq(sup(sub('W','j,t'),'+'), ' = ',sub('W','j,t'), ' + ',sub('G','j,t'),sub('R','j,t'))
p('Current-week fasting scales the weekly gain. Additional fasting is zero except for scheduled harvest or transfer. Treatment and operation fasting overlap maximally on the treated fraction because exact daily timing is unknown. No fasting weight loss or compensatory growth is included. At positive temperatures the selected coefficients imply non-negative gains; the code does not impose a lower temperature clamp.')
p('Evidence status. The capped TGC response and its numerical parameters are inherited assumptions. The evidence register supports studying temperature and treatment effects but does not establish these coefficients as uniquely correct. Possible double-counting between commercial TGC, fasting and recovery penalties remains a discussion point [1–3].')

page('2. Treatments and technology response')
p('For retained event e, coverage q_e is one for the whole site, reported treated cages divided by the active configuration’s cage count (capped at one), 0.5 for unspecified parts of the site, and zero for unknown scope. Unknown scope is flagged; zero is not evidence of no exposure.')
eq(sub('q','t'), ' = ',sub('max','e ∈ Eₜ'),sub('q','e'), ' ;   ',sub('d','t'), ' = ',sub('max','e ∈ Eₜ'),sub('d','e'), ' ;   ',sub('δ','t'), ' = ',sub('min','e ∈ Eₜ'),sub('δ','e'))
p('E_t contains retained events in week t. With no events all three quantities are zero. Coverage, fasting and recovery severity are aggregated separately because same-week cage overlap is unknown. Coverage is applied uniformly to occupied cages; actual historical treated-cage identities are not reconstructed.')
table(['Method', 'Fasting (days)', 'Next-week ΔTGC'],[
('Thermal',c.fasting_days_thermal,c.delta_tgc_thermal),('Mechanical',c.fasting_days_mechanical,c.delta_tgc_mechanical),
('Freshwater',c.fasting_days_freshwater,c.delta_tgc_freshwater),('Bath',c.fasting_days_bath,c.delta_tgc_bath)])
p('Weekly intervention filtering', 'Heading2')
table(['Strategy', 'Treatment schedule'],[
('Conventional','Retain all reported interventions.'),
('Submerged','Remove eligible lice-treatment episodes 1, 3, 5, …; retain 2, 4, 6, …. Restart numbering each production cycle.'),
('Semi-closed','Remove all eligible lice-treatment episodes.'),
('Semi-closed → open','Use nursery filtering until transfer; thereafter retain original calendar-dated conventional interventions.')],[2300,7300])
p('An episode is a weekly grouping, not necessarily one event. Eligible indication rules identify assumed delousing; uncertain, mixed or possible non-lice treatments are retained. Removing an episode removes its fasting, next-week recovery penalty and mortality together. Alternate removal is a deterministic interview-informed scenario, not a calibrated lice-population model or an exact 50% reduction for an odd number of episodes.')
p('No infection dynamics, treatment-trigger threshold, resistance or efficacy decay is simulated. Treatment schedules are scenario inputs. Zero eligible delousing in semi-closed production does not guarantee zero other interventions.')

page('3. Background and treatment mortality')
p('The smooth-U background profile is an explicit placeholder shape, not an estimated site-specific mortality curve. For cohort age k = 0, …, L−1, with L = 78 weeks:')
eq(sub('u','k'), ' = 0.65 + 1.35 exp',par('−',frac('k','5')), ' + ',frac('0.85',seq('1 + exp',par('−',frac(seq('k − 60'),'7')))))
eq(sumop('∏','k = 0','L−1',par('1 − a',sub('u','k'))), ' = 1 − μ ;   ',sub('b','t'), ' = a',sub('u','min(t,L−1)'))
p('The scale a is found by 80 bisection iterations. Conventional/submerged use μ = 0.10; semi-closed uses μ = 0.02. The last reference-week rate is held constant beyond week 78. A constant-profile option exists, but is not selected in the current comparison.')
eq(sub('b','constant'), ' = 1 − ',sup(par('1 − μ'),frac('1','L')))
p('Treatment mortality is an additional conditional probability applied once in the reported week, after background deaths. For a mapped method with excess daily rate λ_e:')
eq(sub('p','e'), ' = 1 − exp',par('−7',sub('λ','e')), ' ;   ',sub('p','t'), ' = ',sub('max','e ∈ Eₜ'),par(sub('q','e'),sub('p','e')))
table(['Mapped method', 'Daily rate λ', 'Seven-day loss'],[(name, f'{rate:.7f}', f'{100 * (1-__import__("math").exp(-7*rate)):.4f}%') for name,rate in [
('Thermal',c.mortality_daily_thermal),('Mechanical',c.mortality_daily_mechanical),('Hydrogen peroxide',c.mortality_daily_hydrogen_peroxide),('Freshwater',c.mortality_daily_freshwater),('Identified medicinal bath',c.mortality_daily_medicinal)]])
p('Rates are fixed scenario coefficients drawn from Walde et al. [4], not asserted to be estimated site means. The maximum pairs each event’s own coverage with its own loss; it does not multiply separate maxima. Unresolved methods/products receive no assigned treatment loss and are flagged. This can omit real losses; overlapping/repeated handling is not fully identified.')
p('The semi-closed 2% reference is an extrapolation from a manufacturer-reported 2.08% outcome for fish stocked at 1.65 kg, not evidence of 2% mortality over 78 weeks from 150 g [6]. Actual losses depend on duration, retained treatments and harvest timing. No term forces total mortality to equal the reference percentage.')

page('4. Fish, feed, biomass and capacity')
eq(sup(sub('D','j,t'),'b'), ' = ',sub('N','j,t'),sub('b','t'), ' ;   ',sup(sub('D','j,t'),'p'), ' = ',par(sub('N','j,t'),' − ',sup(sub('D','j,t'),'b')),sub('p','t'))
eq(sup(sub('N','j,t'),'+'), ' = ',sub('N','j,t'),' − ',sup(sub('D','j,t'),'b'),' − ',sup(sub('D','j,t'),'p'), ' ;   ',sub('N','j,t+1'),' = ',sup(sub('N','j,t'),'+'),' − ',sub('H','j,t'))
eq(sub('F','j,t'), ' = max',par('0, ',frac(seq('FCR · ',sub('N','j,t'),par(sup(sub('W','j,t'),'+'),' − ',sub('W','j,t'))),'1000')))
eq(sub('Q','j,t'),' = ',frac(seq(sub('H','j,t'),sup(sub('W','j,t'),'+')),'1000'), ' ;   ',sub('B','t+1'),' = ',sumop('∑','j','',frac(seq(sub('N','j,t+1'),sup(sub('W','j,t'),'+')),'1000')))
p('FCR = 1.25. Feed and growth use starting fish numbers; deaths occur after growth and are non-selective by size. A survivor keeps the calculated end-week mean weight. Harvest biomass is live weight, not processed sale weight. Empty cages receive no further biological updates.')
p('Operational capacity checks precede collection and do not credit this week’s deaths. Define the conservative weekly capacity proxy:')
eq(sub('P','j,t'),' = ',frac(seq(sub('N','j,t'),'max',par(sub('W','j,t'),', ',sup(sub('W','j,t'),'+'))),'1000'))
eq(sumop('∑','j','',sub('P','j,t')),' ≤ M ;   ',frac(sub('P','j,t'),sub('V','j')),' ≤ ',sub('ρ','max'),' ;   ',sub('N','j,t'),' ≤ ',sub('N','max'))
p('M = 3,120,000 kg. Density is checked cage by cage; empty cage volume does not dilute occupied-cage density. These weekly proxies do not prove continuous compliance. Historical unharvested diagnostics also report end-state checks and can continue beyond a violation; such trajectories are not feasible operating plans.')
p('Accounting checks', 'Heading2')
eq(sub('N','initial'),' = ',sub('N','remaining'),' + ',sub('D','background'),' + ',sub('D','treatment'),' + ',sub('H','cumulative'))
eq(sub('B','start'),' + ',sub('B','growth'),' = ',sub('B','end'),' + ',sub('B','dead'),' + ',sub('Q','harvest'))
p('Biomass growth is starting fish multiplied by individual gain/1000; dead biomass uses end-week weight. Transfers cancel at site level and are recorded as equal incoming/outgoing terms in cage accounts.')

page('5. Shared harvest policy')
p('The operational comparison uses cage-by-cage collection for all technologies. The 5 kg threshold used in diagnostic replay does not automatically clear an operational site.')
table(['Rule', 'Current specification'],[
('Eligibility','Start-week cage mean weight ≥ 4,500 g.'),('Upper planning limit','End-week occupied-cage mean ≤ 5,500 g.'),
('Collection slots','One whole cage per week; largest eligible mean weight first, then cage number.'),('Pre-collection fasting','Three days, only for the selected cage.'),
('Collection time','Week end, after growth and both mortality updates.'),('Transport limit','No verified boat capacity configured. A cage collection is not a verified boatload.')],[2400,7200])
p('At each week start, test a candidate plan that waits one week and then collects eligible cages in the available weekly slots. Look ahead at most the number of weeks needed to empty the occupied cages plus one, truncated at the end of available inputs. Use the known future replay temperatures, interventions and mortality.')
p('Begin collection now if the delayed plan fails a capacity, upper-weight or configured transport check, or an eligible cage has already reached the upper target. Once collection starts, continue collecting eligible cages each week. This is a perfect-information scheduling heuristic, not economic optimisation or proof that another policy could not perform better.')
eq(sub('H','j,t'),' = ',sup(sub('N','j,t'),'+'),'   (selected and feasible)')
p('Otherwise harvested fish H is zero.')
p('If a capacity check fails, stop without a sale that hides the breach. Weight-window failure is next in priority, followed by transport failure. Surviving fish remain in the recorded state; any planned fasting remains in that week’s biology. If inputs end first, report an incomplete run with remaining fish. No future temperature, treatment or harvest is invented.')
p('Final clearance occurs when the last occupied cage is collected. Total harvest over several weeks can exceed site MAB because MAB limits standing biomass. The mean harvest weight is total harvested kilograms divided by harvested fish; batch means are recorded separately.')
p('Fasting assumption. Three days is a provisional shared scenario choice. The literature describes dependence on size and temperature; this is not a claim that three days always achieves adequate gut clearance [5]. No holding/slaughter cage, fish sorting or verified vessel timetable is represented.')

page('6. Semi-closed nursery → open grow-out')
p('One semi-closed nursery unit serves six open receiving cages at the same assumed locality. It is additional infrastructure, not one of the six receiving cages. There is one cohort, with no nursery refilling or simultaneous batches.')
p('At each nursery week start, forecast end-week growth with three days of transfer fasting. Transfer on the first weekly boundary where this forecast reaches 1,000 g, provided nursery and receiving capacity checks pass. Otherwise grow normally and reconsider the next week. This avoids repeated fasting while waiting for 1 kg.')
eq(sup(sub('W','nursery,t'),'+'),par('h = 3'),' ≥ 1,000 g')
p('Apply nursery growth, feed, background losses and any retained treatment losses before transfer. Additional transfer mortality is zero by explicit scenario assumption; background/treatment mortality still occurs. Do not transfer if the source or receiving constraints fail; record retained fish and an explicit failure status.')
eq(sub('N','receiver,j'),' = ',frac(sup(sub('N','nursery'),'+'),sub('C','receiver')),' ;   ',sub('W','receiver,j'),' = ',sup(sub('W','nursery'),'+'))
eq(sub('B','after transfer'),' = ',sub('B','before transfer'),' ;   ',sub('D','extra transfer'),' = 0')
p('The following week uses conventional 1–15 m exposure, the original calendar treatment schedule and the conventional background curve evaluated at continuing cohort age. Age is not reset and no full reference loss is applied as a lump sum. Retained nursery treatment recovery effects carry across the boundary. Accumulated feed, deaths and fish are conserved.')
table(['Nursery', 'Receiving grow-out'],[
('1 unit × 60,000 m³','6 cages × 60,806 m³'),('45 kg/m³ density limit','25 kg/m³ density limit'),
('600,000 fish/unit exception','200,000 fish/cage limit'),('35 m intake proxy','1–15 m depth average'),('2% background reference / 78 weeks','10% background reference / 78 weeks')])
p('The 600,000-fish nursery ceiling is an unverified scenario exception, not a manufacturer specification or legal approval. At 1 kg, even 600,000 surviving fish use only 10 kg/m³ in the nursery; this setup deliberately does not fill it to the density limit. Infrastructure utilisation and optimal stocking remain open questions.')
p('Transfer is not harvest and does not release site biomass capacity or earn revenue. It is represented by zero-duration movement records between cages, without an additional week of growth, feed or mortality.')

page('7. Current parameter snapshot')
p('The operational comparison loads the shared setup and technology JSON files. The original historical replay defaults remain separate for reproducibility (690,000 fish and eight cages). All values below describe the selected comparison.')
table(['Shared parameter','Value'],[
('Initial fish / weight',f'{setup["initial_fish"]:,} / {c.initial_weight_g:g} g'),('Full-cycle cages',setup['cages']),
('TGC / cap / FCR',f'{c.tgc_base:g} / {c.temperature_cap_c:g}°C / {c.fcr:g}'),('Site MAB',f'{c.site_mab_kg:,.0f} kg'),
('Standard fish-count ceiling',f'{c.max_fish_per_cage:,} per cage'),('Background reference horizon',f'{c.mortality_reference_weeks} weeks'),
('Harvest window / frequency','4.5–5.5 kg / one cage per week'),('Harvest / transfer fasting','3 / 3 days'),('Transfer target',f'{staged["transfer_weight_g"]:g} g')])
table(['Full-cycle technology','Temperature','Volume / density','Background reference'],[
(s['technology'],f'{s["depth_min_m"]}–{s["depth_max_m"]} m' if s['depth_min_m']!=s['depth_max_m'] else f'{s["depth_min_m"]} m',
 f'{s.get("cage_volume_m3",c.cage_volume_m3):,.0f} m³ / {s.get("max_density_kg_m3",c.max_density_kg_m3):g} kg/m³',
 f'{100*s.get("baseline_cycle_mortality",c.baseline_cycle_mortality):g}% / 78 weeks') for s in strategies],[2100,1400,3800,2300])
p('Evidence and feasibility qualifications', 'Heading2')
p('Submerged requires assumed functioning air access. Semi-closed assumes adequate oxygen, water exchange and intake temperature representative of fish exposure. Neither condition is dynamically verified. The 60 m site-depth requirement is a declared scenario restriction; physical suitability at Naveide is unverified.')
p('The semi-closed volume is Aquatraz S1-inspired. The 45 kg/m³ limit is a scenario assumption informed by historical reported permission, not proof of current permission or welfare at this density [7–8]. Standard cage geometry, fish-count constraints and site capacity should be checked against authoritative locality documentation before operational use.')
p('The 10% background reference, smooth-U shape, 2% semi-closed extrapolation and treatment reductions are explicit assumptions. Shared equations enable a controlled comparison but do not make unequal assumptions equally certain. Costs and repeated production/fallowing schedules are needed before drawing profitability conclusions.')

page('8. Plausibility assessment and provenance')
p('A complete historical activity cycle is a continuous sequence of weekly active records immediately bracketed by reported fallow weeks. Unknown states or calendar gaps break sequences. An active-period start is a proxy for stocking, not a known stocking event.')
p('Diagnostic replay runs the same parameters in each complete cycle without terminating at 5 kg or capacity violations. It records the first weekly end boundary reaching 5 kg and the model state at observed fallowing. No within-week interpolation is used; an unreached threshold has no date or timing error.')
eq(sub('ε','cycle'),' = ',frac(seq(sub('date','5 kg'),' − ',sub('date','observed fallow')),'7 days'))
p('Negative error means the modeled 5 kg threshold precedes fallowing. Agreement cannot independently validate growth, initial smolt weight, mortality or harvest policy. Operational comparisons instead report actual modeled collections, failure states and remaining fish. Incomplete input horizons should not be scored as completed zero-yield production cycles.')
p('Implementation map', 'Heading2')
table(['Equations / rules','Repository source'],[
('Growth and mortality','src/aquaculture_model/{growth,mortality,config}.py'),('Coverage and constraints','src/aquaculture_model/{treatments,constraints}.py'),
('Operational harvest','src/aquaculture_model/cage_harvest.py'),('Technology and transfer','src/production_strategies/{base,submerged,semi_closed,staged,transfer}.py'),
('Cycle plausibility','src/aquaculture_model/validation.py'),('Selected parameters','config/scenarios/{naveide_setup,naveide,semi_closed_to_open}.json')],[2600,7000])
p('Selected evidence already recorded in the project', 'Heading2')
for ref in [
'[1] Aunsmo et al. (2014). Field validation of growth models used in Atlantic salmon farming. doi:10.1016/j.aquaculture.2014.03.007. See docs/GROWTH_EVIDENCE.md for evidence-extraction limits.',
'[2] Handeland et al. (2008). Temperature, growth and feed efficiency in post-smolts. doi:10.1016/j.aquaculture.2008.06.042. Does not by itself establish the current whole-cycle TGC parameters.',
'[3] Walde et al. (2022). Short-term growth effects of delousing. doi:10.1016/j.aquaculture.2022.738720. Exact coefficient interpretation and fasting overlap remain qualifications.',
'[4] Walde et al. (2023), Table 2. doi:10.1016/j.prevetmed.2023.106062. See docs/TREATMENT_MORTALITY.md for mapping and coefficient interpretation.',
'[5] Hvas et al. (2024). Fasting and its implications for fish welfare in Atlantic salmon aquaculture. doi:10.1111/raq.12898.',
'[6] Aquatraz, manufacturer production account: https://aquatraz.com/en/results-from-aquatraz-in-operation/',
'[7] Aquatraz, historical density account: https://aquatraz.com/en/fish-stocking-density/',
'[8] Seafarming Systems, S1 specification: https://seafarmingsystems.com/aquatraz-s1-1/',
]: p(ref,'Reference')

sect = node('w:sectPr')
sect.append(node('w:pgSz',w=11906,h=16838))
sect.append(node('w:pgMar',top=1000,right=1153,bottom=1000,left=1153,header=400,footer=400,gutter=0))
body.append(sect)
styles = node('w:styles')
defaults = add(node('w:docDefaults'),add(node('w:rPrDefault'),add(node('w:rPr'),node('w:rFonts',ascii='Calibri',hAnsi='Calibri'),node('w:sz',val=22))),add(node('w:pPrDefault'),add(node('w:pPr'),node('w:spacing',after=120,line=260,lineRule='auto'))))
styles.append(defaults)
for name,size,color in [('Normal',22,'253445'),('Heading1',32,'163B56'),('Heading2',25,'163B56'),('Subtitle',26,'526B7B'),('Equation',22,'000000'),('TableText',20,'253445'),('Reference',18,'394C59')]:
    st=node('w:style',type='paragraph',styleId=name)
    st.append(node('w:name',val=name))
    if name!='Normal': st.append(node('w:basedOn',val='Normal'))
    rp=add(node('w:rPr'),node('w:sz',val=size),node('w:color',val=color))
    if name.startswith('Heading'): rp.append(node('w:b'))
    st.append(rp)
    pp=add(node('w:pPr'),node('w:spacing',after=100 if name!='Equation' else 160))
    if name.startswith('Heading'): pp.append(node('w:keepNext'))
    if name=='Equation': pp.append(node('w:keepLines'))
    st.append(pp);styles.append(st)

def xml(x): return E.tostring(x,encoding='utf-8',xml_declaration=True)
out=ROOT/'docs/Naveide_mathematical_model_for_Julio.docx'
with ZipFile(out,'w',ZIP_DEFLATED) as z:
    z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>''')
    z.writestr('_rels/.rels','''<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>''')
    z.writestr('word/_rels/document.xml.rels','''<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''')
    z.writestr('word/document.xml',xml(doc)); z.writestr('word/styles.xml',xml(styles))
print(f'Created {out.name}: {eqnum} native Word equations.')

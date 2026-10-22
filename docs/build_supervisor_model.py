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
# Office Math allows <m:e> only directly under these structures; elsewhere
# (inside another m:e, m:num, m:den, m:sub, m:sup, m:oMath) its children are inlined.
E_PARENTS = {f'{{{M}}}{n}' for n in ('d', 'nary', 'sSub', 'sSup')}
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'
def add(parent, *children):
    for child in children:
        if isinstance(child, str): child = run(child)
        if child.tag == f'{{{M}}}e' and parent.tag not in E_PARENTS:
            parent.extend(list(child))
        else:
            parent.append(child)
    return parent
def text_node(tag, text):
    # Keep leading/trailing spaces (e.g. ' ;   ' separators) visible in Word.
    t = node(tag, str(text)); t.set(XML_SPACE, 'preserve'); return t
def run(text): return add(node('m:r'), text_node('m:t', text))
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
    add(el, add(node('w:r'), text_node('w:t', text)))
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
    # Schema order: tblW, tblBorders, tblLayout.
    t.append(add(node('w:tblPr'), node('w:tblW', w=9600, type='dxa'), borders, node('w:tblLayout', type='fixed')))
    t.append(add(node('w:tblGrid'), *[node('w:gridCol', w=x) for x in widths]))
    for i, row in enumerate([headers] + list(rows)):
        tr = node('w:tr'); props = add(node('w:trPr'), node('w:cantSplit'))
        if i == 0: props.append(node('w:tblHeader'))
        tr.append(props)
        for width, value in zip(widths, row):
            tc = node('w:tc'); pr = add(node('w:tcPr'), node('w:tcW', w=width, type='dxa'))
            if i == 0: pr.append(node('w:shd', val='clear', color='auto', fill='E8EFF5'))
            tc.append(pr)
            pp = add(node('w:p'), add(node('w:pPr'), node('w:pStyle', val='TableText')))
            pp.append(add(node('w:r'), text_node('w:t', value)))
            tc.append(pp); tr.append(tc)
        t.append(tr)
    body.append(t)

c = ModelConfig()
setup = json.loads((ROOT/'config/scenarios/naveide_setup.json').read_text(encoding='utf-8-sig'))
strategies = json.loads((ROOT/'config/scenarios/naveide.json').read_text(encoding='utf-8-sig'))
beta = next(x['lice_exposure_power'] for x in strategies if x['technology'] == 'submerged')
sites = json.loads((ROOT/'config/sites.json').read_text(encoding='utf-8-sig'))
site_setups = {k: json.loads((ROOT/v['setup']).read_text(encoding='utf-8-sig')) for k, v in sites.items()}
site_mab = lambda k: site_setups[k].get('site_mab_kg', c.site_mab_kg)
staged = json.loads((ROOT/'config/scenarios/semi_closed_to_open.json').read_text(encoding='utf-8-sig'))
from economics.parameters import load_parameters
econ_params = load_parameters(*[ROOT/f'config/economics/{n}.json' for n in ('shared', 'technologies', 'sites')])
sensitivity_cases = json.loads((ROOT/'config/economics/sensitivity.json').read_text(encoding='utf-8'))['cases']

page('Salmon production model')
p('Mathematical specification • Supervisor discussion copy', 'Subtitle')
p(' · '.join(f"{v['name']} (locality {v['locality_id']})" for v in sites.values()) + ' | Current implementation snapshot | 6 October 2026')
p('Purpose. Compare conventional, submerged, semi-closed and semi-closed-to-open production under shared biological equations and a shared whole-cohort harvest policy, and price the resulting production in a separate economic layer (levelised production cost per kg gutted and equivalent annual value under price scenarios). This document consolidates the current implementation. Earlier specifications are archived and superseded.')
p('Scope. A deterministic, weekly, expected-value model. Technology changes temperature exposure, retained interventions, background mortality, declared physical limits and installed infrastructure. It uses the same Skretting 2012 growth table and FCR in every technology. Optimisation, disease, oxygen-dependent growth and overlapping cohorts are not implemented; repeated production cycles enter only the economic annualisation.')
p('Time and notation', 'Heading2')
p('Week t begins on the source date and ends seven days later. Index j identifies a cage within the active stage; t = 0 is stocking. Weights in the equations are grams unless stated otherwise. Superscript + denotes the end-week biological state before collection. Fish counts are continuous expected values.')
table(['Symbol', 'Meaning / unit'], [
('Nⱼ,ₜ ; Wⱼ,ₜ', 'Fish count and mean individual weight at week start; fish and g'),
('Tₜ ; γ', 'Weekly temperature (°C); reference TGC used to express published TGC reductions as a share of growth'),
('qₜ ; dₜ ; δₜ', 'Treatment coverage, fasting days and negative next-week TGC change'),
('hⱼ,ₜ', 'Additional fasting days for harvest or transfer'),
('bₜ ; pₜ', 'Background and conditional treatment mortality probabilities per week'),
('Hⱼ,ₜ ; Qⱼ,ₜ ; Fⱼ,ₜ', 'Harvested fish, harvested live biomass (kg), feed (kg)'),
('Vⱼ ; ρmax ; M', 'Cage volume (m³), density ceiling (kg/m³), site MAB (kg)'),
('L ; μ ; a', 'Mortality reference horizon (weeks), reference loss, calibrated scale'),
])
p('Interpretation. Activity/fallowing dates are available, but observed fish weights, stocking and mortality are not. Results are conditional scenario comparisons and historical plausibility checks, not validated predictions of site production or profitability. Section 8 prices the biological scenarios; Sections 1–7 do not depend on it.')

page('1. Temperature and individual growth')
p('PreventLice exposure is the uniform average over every integer depth in the selected band and every day of the source week. All seven days and all selected depths must be available; the comparison does not fill missing profiles. These are environmental model inputs, not observations of fish occupancy. In the PreventLice dataset [22], temperature, salinity and currents come from the NorFjords160 ocean model; copepodid (infective lice larvae) density comes from the national salmon-lice model coupled to NorKyst-800 [23] and is available down to 19 m.')
eq(sub('T','t'), ' = ', frac('1', seq('7', sub('n','z'))), sumop('∑','d = 1','7',sumop('∑','z ∈ Z','',sub('T','t,d,z'))))
p('Potential growth uses the Skretting (2012) table publicly reproduced by Havbrukslare (NMBU). The complete grid contains 34 weights from 30 to 5,250 g and 20 temperatures from 1 to 20 degrees C. Rates are interpreted as daily percentage weight increments. Bilinear interpolation and daily compounding are explicit numerical assumptions, not manufacturer software replication.')
eq('r(W,T) = ',sumop('∑','a = 0','1',sumop('∑','b = 0','1',seq(sub('α','a'),sub('β','b'),sub('r','i+a,k+b')))))
p('For bracketing weights Wi, Wi+1 and temperatures Tk, Tk+1: alpha1=(W-Wi)/(Wi+1-Wi), alpha0=1-alpha1; beta1=(T-Tk)/(Tk+1-Tk), beta0=1-beta1. Coordinates are clipped to the supported grid before interpolation. Boundary holding is flagged, including potential-growth daily lookups, and is not evidence of a flat response outside the grid. Strict error mode is available. The harvest target is 5 kg; weekly potential-growth lookups or overshoot can still exceed the last 5.25 kg table row and are audited.')
eq(sub('U','0'),' = W ;   ',sub('U','d+1'),' = ',sub('U','d'),par('1 + ',frac(seq('r',par(sub('U','d'),', ',sub('T','t'))),'100')),' ;   d = 0, ..., 6')
eq(sup('G','0'),' = ',sub('U','7'),' − W')
p('Each weekly interval uses seven daily updates at its weekly mean temperature. No 14-degree cap is applied to table growth. FCR columns in the source are retained only for provenance; configured FCR remains 1.25. The published last-row FCR value (0.12) is preserved literally; its interpretation is unresolved and no correction is assumed.')
p('In the week after a treatment, the treated share of the cohort loses a fixed share of its growth. Walde et al. (2022) report this loss as a reduction δ in the thermal growth coefficient; relative to a typical coefficient γ = 2.5 it is the share s = −δ/γ (17% thermal, 16% mechanical, 15% freshwater and bath). Computing the loss through a full TGC growth curve gives the same share within 0.6 percentage points at all weights and temperatures, so the share is applied directly.')
eq('ρ = 1 − ',sub('q','t−1'),' ',sub('s','t−1'),' ;   ',sub('s','t−1'),' = min',par('1, ',frac(seq('−',sub('δ','t−1')),'γ')))
p('rho = 1 when no fish were treated in the previous week. At stocking, previous-week treatment exposure is zero.')
eq(sub('R','j,t'),' = ',par('1 − ',sub('q','t')),'max',par('0, 1 − ',frac(sub('h','j,t'),'7')),' + ',sub('q','t'),'max',par('0, 1 − ',frac(seq('max',par(sub('d','t'),', ',sub('h','j,t'))),'7')))
eq(sup(sub('W','j,t'),'+'),' = ',sub('W','j,t'),' + ',sup('G','0'),'ρ',sub('R','j,t'))
p('Additional fasting h is zero except for scheduled harvest or transfer. Treatment and operation fasting overlap maximally on the treated fraction because exact daily timing is unknown. Fasting scales weekly gain; daily fasting timing, weight loss and compensatory growth are not modelled. Growth, mortality, feed and management retain their established order.')
p('Evidence status. This is a public reproduction attributed to Skretting (2012), not an independently obtained original manufacturer specification. Daily percentage versus log-SGR interpretation, boundary holding, treatment-recovery mapping and possible overlap between tabulated realised growth and explicit treatment losses remain assumptions. No site-specific fitting is performed. Source and transcription: data/growth/skretting_2012_source.json and docs/SKRETTING_GROWTH.md.')

page('2. Treatments and technology response')
p('For retained event e, coverage q_e is one for the whole site, reported treated cages divided by the active configuration’s cage count (capped at one), 0.5 for unspecified parts of the site, and zero for unknown scope. Unknown scope is flagged; zero is not evidence of no exposure.')
eq(sub('q','t'), ' = ',sub('max','e ∈ Eₜ'),sub('q','e'), ' ;   ',sub('d','t'), ' = ',sub('max','e ∈ Eₜ'),sub('d','e'), ' ;   ',sub('δ','t'), ' = ',sub('min','e ∈ Eₜ'),sub('δ','e'))
p('E_t contains retained events in week t. With no events all three quantities are zero. Coverage, fasting and recovery severity are aggregated separately because same-week cage overlap is unknown. Coverage is applied uniformly to occupied cages; actual historical treated-cage identities are not reconstructed.')
table(['Method', 'Fasting (days)', 'Next-week ΔTGC', 'Next-week growth loss'],[
('Thermal',c.fasting_days_thermal,c.delta_tgc_thermal,f'{-c.delta_tgc_thermal/c.tgc_base:.0%}'),('Mechanical',c.fasting_days_mechanical,c.delta_tgc_mechanical,f'{-c.delta_tgc_mechanical/c.tgc_base:.0%}'),
('Freshwater',c.fasting_days_freshwater,c.delta_tgc_freshwater,f'{-c.delta_tgc_freshwater/c.tgc_base:.0%}'),('Bath',c.fasting_days_bath,c.delta_tgc_bath,f'{-c.delta_tgc_bath/c.tgc_base:.0%}')])
p('Weekly intervention filtering', 'Heading2')
table(['Strategy', 'Treatment schedule'],[
('Conventional','Retain all reported interventions.'),
('Submerged',f'Keep a site-specific share s = R^β of eligible lice-treatment episodes (β = {beta:g}), spread evenly through the cycle; R is the relative lice exposure at the submerged depth (below).'),
('Semi-closed','Remove all eligible lice-treatment episodes.'),
('Semi-closed → open','Use nursery filtering until transfer; thereafter retain original calendar-dated conventional interventions.')],[2300,7300])
p('An episode is a weekly grouping, not necessarily one event. Eligible indication rules identify assumed delousing; uncertain, mixed or possible non-lice treatments are retained. Removing an episode removes its fasting, next-week recovery penalty and mortality together.')
p('Site-specific lice exposure (submerged)', 'Heading2')
p('Let C_{t,z} be the seven-day mean copepodid density at depth z in source week t. Below the deepest observed depth (19 m), density is extended with that week’s log-linear fit over 5–19 m. Band means are uniform over integer depths, using the same bands as temperature exposure (submerged 15–30 m, reference 1–15 m):')
eq(sub('C','t,z'),' = exp',par(sub('a','t'),' + ',sub('b','t'),'z'),' ;   z > 19 m')
eq('R = ',frac(sumop('∑','t','',sub('C̄','t,15–30')),sumop('∑','t','',sub('C̄','t,1–15'))),' ;   s = ',sup('R','β'))
eq('keep episode k  ⇔  ⌊ks + ½⌋ > ⌊(k − 1)s + ½⌋')
p('R is a ratio of sums over the observed active weeks of the cycle (the period the treatment records come from; extension weeks past fallowing are excluded), so weeks with high infection pressure dominate. Weeks without at least five positive observations at 5–19 m are excluded from both sums. The kept episodes total round(E·s) for E eligible episodes and are evenly spaced; numbering restarts each cycle.')
p('Justification. Copepodids concentrate near the surface: models place 60–75% in the upper 5 m [28], and in the data density falls by about 18–20% per metre. Lice on fish in cages protected to 0–16 m fell by a similar ~19% per metre [24], supporting the modelled profile. National lice models assume infection proportional to copepodid density [25, 26], which motivates R as the relative infestation. Treatments respond less than proportionally because part of the lice originate within the farm [26] and treatments follow thresholds; a halving of lice gave 25% fewer delousings in a commercial cycle, an elasticity of about 0.4 [27]. β = 0.5 lies between this estimate and proportionality. For the analysed cycles s is 0.15–0.27, i.e. 73–85% of eligible lice treatments removed, consistent with full-scale submerged farming (one delousing against three in surface cages) and field reductions of roughly 50–95% [29].')
p('Limitations. The lice model has a surface salinity bias that can overstate near-surface lice in inner fjords [23]; brackish layers can push lice deeper and reduce the benefit; lice may adapt to deeper farming; fish are assumed to remain in the 15–30 m band. Semi-closed removal of all eligible lice treatments is supported by deep-intake closed systems (98–99.7% lice reduction) [30].')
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
p('FCR = 1.25 is a provisional shared modelling assumption, retained by user decision pending verification of the source FFbio values and definitions. Neither the pointwise nor cumulative table FCR is active. Changing this coefficient affects feed totals, not growth or harvest decisions in the current model. Feed and growth use starting fish numbers; deaths occur after growth and are non-selective by size. A survivor keeps the calculated end-week mean weight. Harvest biomass is live weight, not processed sale weight. Empty cages receive no further biological updates.')
p('Operational capacity checks precede collection and do not credit this week’s deaths. Define the conservative weekly capacity proxy:')
eq(sub('P','j,t'),' = ',frac(seq(sub('N','j,t'),'max',par(sub('W','j,t'),', ',sup(sub('W','j,t'),'+'))),'1000'))
eq(sumop('∑','j','',sub('P','j,t')),' ≤ M ;   ',frac(sub('P','j,t'),sub('V','j')),' ≤ ',sub('ρ','max'),' ;   ',sub('N','j,t'),' ≤ ',sub('N','max'))
p('M is the registered site MAB: ' + '; '.join(f"{v['name']} {site_mab(k):,.0f} kg" for k, v in sites.items()) + '. Density is checked cage by cage; empty cage volume does not dilute occupied-cage density. These weekly proxies do not prove continuous compliance. Historical unharvested diagnostics also report end-state checks and can continue beyond a violation; such trajectories are not feasible operating plans.')
p('Accounting checks', 'Heading2')
eq(sub('N','initial'),' = ',sub('N','remaining'),' + ',sub('D','background'),' + ',sub('D','treatment'),' + ',sub('H','cumulative'))
eq(sub('B','start'),' + ',sub('B','growth'),' = ',sub('B','end'),' + ',sub('B','dead'),' + ',sub('Q','harvest'))
p('Biomass growth is starting fish multiplied by individual gain/1000; dead biomass uses end-week weight. Transfers cancel at site level and are recorded as equal incoming/outgoing terms in cage accounts.')

page('5. Shared whole-cohort harvest policy')
p('All technologies use an idealised whole-cohort collection at a 5,000 g mean-weight target. This replaces the former cage-by-cage 4.5-5.5 kg policy in the primary comparison. There is no upper-weight cutoff, weekly cage quota, vessel-capacity limit or optimisation. Legacy policies remain available in code for historical tests but are not used in the current comparison.')
table(['Rule','Current specification'],[
('Trigger','At week start, predict end-week mean weight with three days of harvest fasting. Collect if this reaches or exceeds 5,000 g.'),
('If target is not reached','Apply ordinary growth and treatment fasting only, then reassess next week. Do not impose repeated preparatory harvest fasts.'),
('Collection','All surviving fish in all occupied growout cages, at week end after growth and mortality.'),
('Fasting overlap','Use the existing maximum-overlap rule for treatment and harvest fasting.'),
('Actual harvest weight','Retain the calculated weekly end weight, including overshoot above 5 kg; never reset biomass to the target.'),
('Capacity','Pre-mortality peak MAB, occupied-cage density and fish-count checks take precedence over harvest.')],[2400,7200])
p('Let W-hat be the candidate weekly end weight calculated with h=3 in the growth equations. Candidate mean weight is weighted by start-week cage fish counts. Mortality probabilities are common across cages and non-selective. No future-week inputs are used by the collection decision.')
eq(sub('I','t'),' = 1',par(frac(sumop('∑','j','',seq(sub('N','j,t'),sub('W-hat','j,t'))),sumop('∑','j','',sub('N','j,t'))),' ≥ 5000'))
eq(sub('h','j,t'),' = 3',sub('I','t'),' ;   ',sub('H','j,t'),' = ',sup(sub('N','j,t'),'+'),sub('I','t'),'   (capacity feasible)')
p('Here 1(condition) is an indicator. If the candidate misses the target, recompute the week with h=0. If capacity fails in the selected trajectory, record the breach, stop with survivors remaining, and harvest zero fish. Any selected fasting remains in that failed week. End-of-input without collection is incomplete production. No early harvest is invented to rescue an infeasible setup.')
p('First and final harvest dates coincide; one whole-cohort operation clears all cages. Cage-level harvest audit rows describe allocations within that single operation, not separate vessel trips. Transfers remain internal movements and are not harvests.')
p('Run horizon', 'Heading2')
p('Operational comparisons start at the observed active-period start and may continue up to 52 weeks beyond the observed fallowing boundary, so that every strategy can reach the harvest target. Extension weeks must be consecutive source weeks with complete environmental-profile coverage; the extension stops at the first calendar gap or the end of the profile. The site was fallow or held another cohort in those weeks, so no intervention records are carried into the extension: extension weeks are treatment-free by construction, which favours strategies that need them. Their number is reported for every strategy. Diagnostic historical replay still stops at observed fallowing.')
p('Three fasting days is a provisional shared assumption. Weekly forecasting uses the supplied current-week temperature and treatment information. This is a controlled biological comparison, not a realistic transport schedule or proof of adequate gut clearance in every environment [5].')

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
p('Each comparison site is declared in config/sites.json: locality ID, Lusedata export, PreventLice profile and a setup file. The technology definitions and every biological coefficient are shared by all sites; a site may change only its declared setup. The original historical replay defaults remain separate for reproducibility (690,000 fish and eight cages). All values below describe the selected comparison.')
table(['Shared parameter','Value'],[
('Initial fish / weight',f'{setup["initial_fish"]:,} / {c.initial_weight_g:g} g'),('Full-cycle cages',setup['cages']),
('Growth / FCR',f'Skretting 2012 table / {c.fcr:g}'),
('Standard fish-count ceiling',f'{c.max_fish_per_cage:,} per cage'),('Background reference horizon',f'{c.mortality_reference_weeks} weeks'),
('Harvest policy','Whole cohort at fasting-adjusted weekly mean of at least 5 kg'),('Harvest / transfer fasting','3 / 3 days'),('Transfer target',f'{staged["transfer_weight_g"]:g} g')])
table(['Site','Locality','Site MAB','Comparison setup'],[
(v['name'],v['locality_id'],f'{site_mab(k):,.0f} kg',f"{site_setups[k]['initial_fish']:,} fish, {site_setups[k]['cages']} cages") for k,v in sites.items()],[2000,1400,2200,4000])
p('Site provenance. ' + ' '.join(f"{v['name']}: {v['provenance']}" for v in sites.values()))
table(['Full-cycle technology','Temperature','Cages','Volume / density','Background reference'],[
(s['technology'],f'{s["depth_min_m"]}–{s["depth_max_m"]} m' if s['depth_min_m']!=s['depth_max_m'] else f'{s["depth_min_m"]} m',
 s.get('cages',setup['cages']),
 f'{s.get("cage_volume_m3",c.cage_volume_m3):,.0f} m³ / {s.get("max_density_kg_m3",c.max_density_kg_m3):g} kg/m³',
 f'{100*s.get("baseline_cycle_mortality",c.baseline_cycle_mortality):g}% / 78 weeks') for s in strategies],[2000,1300,900,3200,2200])
p('Semi-closed uses three 60,000 m³ cages (user decision, 2026-10-05): 600,000 fish at the 200,000 fish-per-cage ceiling, about 16.5 kg/m³ at peak biomass, within its 45 kg/m³ limit. Six cages would leave the units at about 8 kg/m³ and roughly double capital cost per kg. Other technologies keep the site cage count; equal fish numbers do not imply equal infrastructure.')
p('Evidence and feasibility qualifications', 'Heading2')
p('Submerged requires assumed functioning air access. Semi-closed assumes adequate oxygen, water exchange and intake temperature representative of fish exposure. Neither condition is dynamically verified. The 60 m site-depth requirement is a declared scenario restriction; physical suitability at each comparison site is unverified.')
p('The semi-closed cage is Aquatraz-inspired: S1 and C2 are both listed at 60,000 m³; the 30–40 m pumped intake, pump power and budget price used in Section 8 come from the C2 specification [16]. The 45 kg/m³ limit is a scenario assumption informed by historical reported permission, not proof of current permission or welfare at this density [7–8]. Standard cage geometry, fish-count constraints and site capacity should be checked against authoritative locality documentation before operational use.')
p('The 10% background reference, smooth-U shape, 2% semi-closed extrapolation and treatment reductions are explicit assumptions. Shared equations enable a controlled comparison but do not make unequal assumptions equally certain. Section 8 prices these scenarios under explicitly sourced cost assumptions.')

page('8. Economic evaluation')
p('Economics is a separate layer. The biology run writes economic_input.csv (one row per scenario and week: smolts stocked, feed, treated cages and biomass, deaths, live harvest) and a run manifest; the economic runner prices these quantities and never changes the biology. Every economic parameter carries a unit, source and status (literature, data, assumption, scenario); the calculation is refused while any value needed for the site is missing. All values are in 2024 NOK, except the MTB price (2026 fixed price, not deflated). Licensed capacity (MTB) is priced as an opportunity cost (below). Symbols in this section:')
table(['Symbol', 'Meaning / unit'], [
('r_d ; r_w ; v_τ', 'Real annual discount rate; equivalent weekly rate; discount factor for week τ'),
('T_p ; T_f ; T_c', 'Production, fallow and cycle weeks (T_c = T_p + T_f)'),
('F_τ ; Q_τ ; N_0', 'Feed (kg) and live harvest (kg) in week τ (Section 4); smolts stocked'),
('Y ; π', 'Gutted (HOG) kg per kg live; salmon price scenario (NOK per kg gutted)'),
('P_feed ; P_smolt ; P_harv ; P_treat', 'Feed (NOK/kg), smolt (NOK/fish), harvest and slaughter (NOK/kg gutted), treatment (NOK per treated cage)'),
('O', 'Other operating cost and insurance (NOK per kg gutted)'),
('q_τ ; c_stage(τ)', 'Weekly treatment coverage (Section 2) and cage count of the active stage'),
('I ; n ; κ(n)', 'Investment and economic life of a component; capital recovery factor'),
('c_k ; m ; e_k ; P_el', 'Cages of technology k; maintenance share of investment; energy per cage-year (kWh); electricity price'),
('Z ; z_k ; P_lab', 'Base site staffing and extra staffing of technology k (FTE); cost per FTE'),
('B_τ ; P_MTB', 'Standing biomass at the start of week τ (t); price per tonne of licensed biomass, MTB (NOK)'),
], [2900, 6700])
p('Repeating cycle and discounting', 'Heading2')
p('One cycle runs from stocking (τ = 0) through T_p simulated production weeks and a fallow of T_f = 10 weeks (median planned fallow in Mattilsynet’s active driftsplaner [21]; the legal minimum is two months [20]). Smolts are paid at stocking; other flows occur at the end of week τ = 1, ..., T_c and are discounted by:')
eq(sub('v','τ'),' = ',sup(par('1 + ',sub('r','d')),'−τ/52'))
p('Weekly variable costs follow the biology output:')
eq(sub('C','feed,τ'),' = ',sub('P','feed'),sub('F','τ'),' ;   ',sub('C','smolt,0'),' = ',sub('P','smolt'),sub('N','0'),' ;   ',sub('C','harv,τ'),' = ',par(sub('P','harv'),' + O'),'Y',sub('Q','τ'))
eq(sub('C','treat,τ'),' = ',sub('P','treat'),sub('q','τ'),sub('c','stage(τ)'))
p('A week with retained treatments counts as one treatment of q_τ c_stage cages (maximum-overlap rule); the cost per treated cage is method-independent. Infrastructure consists of site components i (feed barge, workboat) and per-cage components j of each installed technology k; submerged carries the conventional per-cage components plus its own extra investment. Annual amounts per site:')
eq(sub('A','cap'),' = ',sumop('∑','i','',seq(sub('I','i'),'κ',par(sub('n','i')))),' + ',sumop('∑','k','',seq(sub('c','k'),sumop('∑','j','',seq(sub('I','kj'),'κ',par(sub('n','kj')))))),' ;   κ',par('n'),' = ',frac(sub('r','d'),seq('1 − ',sup(par('1 + ',sub('r','d')),'−n'))))
eq(sub('A','maint'),' = ',sub('m','site'),sumop('∑','i','',sub('I','i')),' + ',sumop('∑','k','',seq(sub('c','k'),sub('m','k'),sumop('∑','j','',sub('I','kj')))),' ;   ',sub('A','en'),' = ',sumop('∑','k','',seq(sub('c','k'),sub('e','k'),sub('P','el'))),' ;   ',sub('A','lab'),' = ',sub('P','lab'),par(seq('Z + ',sumop('∑','k','',sub('z','k')))))
eq('a = A ',frac(sub('r','w'),seq(sup(par('1 + ',sub('r','w')),'52'),' − 1')),' ;   ',sub('r','w'),' = ',sup(par('1 + ',sub('r','d')),'1/52'),' − 1')
p('Each annual amount is paid as the weekly series a with the same present value. Capital, maintenance and labour accrue in every week τ = 1, ..., T_c, including fallow; energy (pumping, air supply) accrues only while fish are in the sea, τ = 1, ..., T_p. Extra staffing is counted once per distinct technology at the site.')
p('Two-site staged production. A staged cohort uses two sea sites, as the fallowing rule requires each site to be emptied and fallowed after its own cycle [20]: a nursery site holding the semi-closed unit and a grow-out site holding the receiving cages. Each site carries its own site components, staffing, capital and maintenance, charged only while this cohort occupies it: the nursery site from stocking through its fallow after transfer (τ = 1, ..., T_n + T_f), the grow-out site from transfer through harvest and fallow (τ = T_n + 1, ..., T_c). In between cohorts the nursery serves other grow-out sites. A new cohort can enter the grow-out site once it is free, so for annual measures the cycle length is the grow-out occupancy, T_g + T_f with T_g = T_p − T_n; for single-site strategies it is T_c. Output per year and EAV are therefore per grow-out site-year.')
p('Licensed capacity. MTB is the standing biomass a holder may have in the sea at any time; the binding cap is the sum of the holder’s licences within a production area, alongside each site’s own cap [31]. Fish in sea-based closed, semi-closed and nursery units count; only land-based fish fall outside. A licence is perpetual, so holding one tonne of MTB for a year costs its forgone return, P_MTB r_d, with P_MTB the 2026 fixed price for capacity growth [32]. The charge applies to the standing biomass in production weeks only: the cap is shared across the holder’s sites, so a fallow site frees MTB for other sites. The weekly licence cost and the MTB productivity reported with each scenario are:')
eq(sub('C','lic,τ'),' = ',par(sub('B','τ'),' − ',sub('B','prot,τ')),' ',sub('a','MTB'),' ;   ',sub('a','MTB'),' = ',sub('P','MTB'),sub('r','d'),frac(sub('r','w'),seq(sup(par('1 + ',sub('r','w')),'52'),' − 1')),' ;   ',sub('ρ','MTB'),' = ',frac(sumop('∑','τ','',sub('Q','τ')),seq(sumop('∑','τ = 1',sub('T','p'),sub('B','τ')),' / 52')))
p('ρ_MTB is live tonnes harvested per tonne-year of standing biomass. Nationally, 1,648,750 t of salmon and rainbow trout were sold in 2024 against 947,943 t of MTB, about 1.74 [33]; simulated conventional values (about 1.6–2.0) lie close to this, slightly above because companies cannot keep the cap fully used all year.')
p('Traffic-light system. In a red production area, holders lose 6% of their capacity, but the cut capacity may still be used in production units with a tight barrier, an intake that prevents lice eggs and larvae, sludge collection, double escape protection and independent verification [34]. The model approximates the holder’s cut at a site by a share φ of the site’s MAB M (φ = 0.06 in red areas under the 2026 colours, otherwise 0) [35]. Biomass in qualifying units, B_cl,τ (semi-closed units, by assumption), uses this capacity first and carries no MTB charge:')
eq(sub('B','prot,τ'),' = min',par(sub('B','cl,τ'),', φM'))
p('Exemption-based growth (unntaksvekst) is reported as an eligibility check, not a cash flow: a cohort qualifies if, from stocking to slaughter, it used at most one medicinal and at most six non-medicinal lice treatments, and adult female lice stayed below 0.1 per fish at every count in weeks 13–39, allowing at most one count per year at 0.17 or more and no four consecutive counts at 0.10 or more [34]. Retained treatment weeks are counted by type (in-feed and bath medicines and hydrogen peroxide as medicinal, unresolved methods conservatively as medicinal; mechanical, thermal and freshwater as non-medicinal). Lice use the site’s observed counts for open cages, scaled by s for submerged cages and set to zero for semi-closed units; extension weeks are not tested. Because the fixed price for the extra capacity equals the MTB price used here, eligibility has no value in the model beyond any gap between market and fixed licence prices.')
p('Comparison metrics', 'Heading2')
p('Levelised production cost (price-free), in NOK per kg gutted, where C_τ is the sum of all cost categories in week τ:')
eq('LCOP = ',frac(sumop('∑','τ = 0',sub('T','c'),seq(sub('C','τ'),sub('v','τ'))),sumop('∑','τ = 0',sub('T','c'),seq('Y',sub('Q','τ'),sub('v','τ')))))
p('Numerator and denominator scale identically when the cycle repeats, so LCOP is also the infinite-horizon break-even price. Category contributions sum to the total. For each price scenario π, the equivalent annual value converts one cycle’s net present value to an annual amount, making strategies with different cycle lengths comparable:')
eq('NPV',par('π'),' = ',sumop('∑','τ','',seq(par(seq('πY',sub('Q','τ'),' − ',sub('C','τ'))),sub('v','τ'))),' ;   EAV',par('π'),' = NPV',par('π'),frac(sub('r','d'),seq('1 − ',sup(par('1 + ',sub('r','d')),seq('−',sub('T','c'),'/52')))))
p('Scenarios without harvest have no LCOP or EAV. Assumptions: identical repeating cycles (zone-coordinated fallowing may prevent shorter cycles from adding production), one discount rate for all cash flows, one yield factor and price for all strategies, and no difference in product quality. The economic comparison is conditional on the biological scenarios; it is not a validated forecast of site profitability.')
p('Economic parameters', 'Heading2')
p('Values below are read from config/economics/*.json at build time; sources are recorded per value in those files and in each run’s parameters.csv. Status: data = official statistics or own site data; literature = published analysis; assumption = documented modelling choice approved by the user; scenario = not a claim about reality.')
def _fmt(x):
    if isinstance(x, list): return ', '.join(_fmt(y) for y in x)
    if isinstance(x, float) and x < 1: return f'{x:g}'
    return f'{x:,.0f}' if isinstance(x, (int, float)) and x >= 1000 else f'{x:g}'
table(['Parameter', 'Value', 'Unit', 'Status'],
      [(name.replace('_', ' '), _fmt(param.value) if param.status != 'missing' else '—', param.unit, param.status)
       for name, param in econ_params.items()], [3600, 1500, 3300, 1200])
p('Sensitivity (one parameter at a time)', 'Heading2')
table(['Case', 'Change from base'],
      [(c['label'], '; '.join(f"{k.replace('{site}', '<site>')} = {_fmt(v)}" for k, v in c.get('parameters', {}).items())
        or '; '.join(f'{k} cages = {v}' for k, v in c.get('cages', {}).items())) for c in sensitivity_cases], [3400, 6200])
p('A cage-count case changes only the economic plant and scales treated cages proportionally; biology is unchanged because density is not binding.')

page('9. Plausibility assessment and provenance')
p('A complete historical activity cycle is a continuous sequence of weekly active records immediately bracketed by reported fallow weeks. Unknown states or calendar gaps break sequences. An active-period start is a proxy for stocking, not a known stocking event.')
p('Diagnostic replay runs the same parameters in each complete cycle without terminating at 5 kg or capacity violations. It records the first weekly end boundary reaching 5 kg and the model state at observed fallowing. No within-week interpolation is used; an unreached threshold has no date or timing error.')
eq(sub('ε','cycle'),' = ',frac(seq(sub('date','5 kg'),' − ',sub('date','observed fallow')),'7 days'))
p('Negative error means the modeled 5 kg threshold precedes fallowing. Agreement cannot independently validate growth, initial smolt weight, mortality or harvest policy. Operational comparisons instead report actual modeled collections, failure states and remaining fish. Incomplete input horizons should not be scored as completed zero-yield production cycles.')
p('Implementation map', 'Heading2')
table(['Equations / rules','Repository source'],[
('Growth and mortality','src/aquaculture_model/{growth,mortality,config}.py'),('Coverage and constraints','src/aquaculture_model/{treatments,constraints}.py'),
('Operational harvest','src/aquaculture_model/cage_harvest.py'),('Technology and transfer','src/production_strategies/{base,submerged,semi_closed,staged,transfer}.py'),
('Cycle plausibility','src/aquaculture_model/validation.py'),('Sites','config/sites.json; config/scenarios/{naveide_setup,kaholmen_setup}.json'),('Selected parameters','config/scenarios/{naveide,semi_closed_to_open}.json'),('Biology → economics file','src/scenarios/economic_input.py'),('Economic evaluation','src/economics/{parameters,metrics,cashflows,sensitivity}.py; config/economics/*.json')],[2600,7000])
p('Selected evidence already recorded in the project', 'Heading2')
for ref in [
'[9] Skretting (2012), growth table reproduced by Havbrukslare (NMBU): https://www.havbrukslare.no/foring-for-a-sikre-en-lonnsom-naering . Accessed 5 October 2026; archived image and hash in docs/sources.',
'[1] Aunsmo et al. (2014). Field validation of growth models used in Atlantic salmon farming. doi:10.1016/j.aquaculture.2014.03.007. See docs/GROWTH_EVIDENCE.md for evidence-extraction limits.',
'[2] Handeland et al. (2008). Temperature, growth and feed efficiency in post-smolts. doi:10.1016/j.aquaculture.2008.06.042. Does not by itself establish the current whole-cycle TGC parameters.',
'[3] Walde et al. (2022). Short-term growth effects of delousing. doi:10.1016/j.aquaculture.2022.738720. Exact coefficient interpretation and fasting overlap remain qualifications.',
'[4] Walde et al. (2023), Table 2. doi:10.1016/j.prevetmed.2023.106062. See docs/TREATMENT_MORTALITY.md for mapping and coefficient interpretation.',
'[5] Hvas et al. (2024). Fasting and its implications for fish welfare in Atlantic salmon aquaculture. doi:10.1111/raq.12898.',
'[6] Aquatraz, manufacturer production account: https://aquatraz.com/en/results-from-aquatraz-in-operation/',
'[7] Aquatraz, historical density account: https://aquatraz.com/en/fish-stocking-density/',
'[8] Seafarming Systems, S1 specification: https://seafarmingsystems.com/aquatraz-s1-1/',
'[10] Fiskeridirektoratet (2025). Lønnsomhetsundersøkelse for produksjon av laks og regnbueørret 2024. Feed price, harvest cost, insurance, other operating costs, labour per FTE.',
'[11] Fiskeridirektoratet (2025). Nøkkeltall fra norsk havbruksnæring 2024. Smolt prices by county.',
'[12] NS 9417:2023, conversion factors for salmon (live weight = 1.200 × gutted weight), as reproduced in [10], pp. 76–77.',
'[13] Bjørndal, Holte, Hilmarsen & Tusvik (2018). Analyse av lukka oppdrett av laks – landbasert og i sjø. FHF project 901442. Conventional infrastructure, maintenance share, extra staffing.',
'[14] Iversen, Hermansen, Nystøyl & Hess (2017). Nofima rapport 24/2017. Submerged extra investment; treatment cost references.',
'[15] Sandstad et al. (2022). Aquatrazprosjektet – Sluttrapport. Semi-closed economic life and investment cross-check.',
'[16] Seafarming Systems. Aquatraz semi-closed fish cage (C2 specification and budget price): https://seafarmingsystems.com/en/aquatraz-semi-closed-fish-cage/',
'[17] Mowi (2024). Integrated Annual Report 2023, Note 8 (WACC). Basis for the 7% real discount rate.',
'[18] Ministry of Finance (2021). Rundskriv R-109/2021 (4% real discount rate, sensitivity).',
'[19] Statistics Norway: consumer price index (annual averages) and table 09364 (electricity prices in the end-user market).',
'[20] Akvakulturdriftsforskriften (FOR-2008-06-17-822) § 40: minimum two months fallowing.',
'[21] Mattilsynet, open aquaculture API: active driftsplaner (planned fallowing, stocking, technology), retrieved 6 October 2026. https://akvakultur-offentlig-api.fisk.mattilsynet.io/docs/',
'[22] Albretsen, Sandvik, Barrett & Oldham (2023). PreventLice environmental and lice-larvae dataset. Zenodo. doi:10.5281/zenodo.7587506.',
'[23] Myksvoll et al. (2018). Evaluation of a national operational salmon lice monitoring system. PLoS ONE 13:e0201338. doi:10.1371/journal.pone.0201338.',
'[24] Oppedal et al. (2017). Snorkel technology to reduce sea lice infestations: efficacy depends on salinity at the farm site, but snorkels have minimal effects on salmon production. Pest Management Science 73:1935–1943. doi:10.1002/ps.4560.',
'[25] Sandvik et al. (2020). Prediction of the salmon lice infestation pressure in a Norwegian fjord. ICES Journal of Marine Science 77:746–756. doi:10.1093/icesjms/fsz256.',
'[26] Aldrin et al. (2013). Space-time modelling of the spread of salmon lice between and within Norwegian marine salmon farms. PLoS ONE 8:e64039; Aldrin et al. (2017). Ecological Modelling 359:333–348.',
'[27] Oldham et al. (2022). Combined effects of lice-preventive measures in a commercial production cycle. Aquaculture 563:738902.',
'[28] Coates, Johnsen, Dempster & Phillips (2021). Evolutionary Applications 14:2025–2038. doi:10.1111/eva.13255.',
'[29] Atlantis Subsea Farming AS (2021). Sluttrapport, utviklingstillatelser (Fiskeridirektoratet); Barrett et al. (2020). Reviews in Aquaculture 12:2527–2543; Sievers et al. (2018). Aquaculture Environment Interactions 10:501–510; Warren-Myers et al. (2022). Aquaculture 548:737570.',
'[30] Nilsen et al. (2017). Aquaculture 466:41–50. doi:10.1016/j.aquaculture.2016.09.009.',
'[31] Akvakulturdriftsforskriften (FOR-2008-06-17-822) §§ 4 nr. 8 and 47–48b: biomass definition, holder biomass cap per production area and site cap; laksetildelingsforskriften (FOR-2022-11-07-1929) § 8-4: settefisk sites only on land.',
'[32] Nærings- og fiskeridepartementet (10 September 2026). Fixed price for capacity growth and unntaksvekst in 2026: NOK 270,000 per tonne. https://www.regjeringen.no/no/aktuelt/ny-side8/id3172358/',
'[33] Fiskeridirektoratet (2025). Nøkkeltall fra norsk havbruksnæring 2024, Tables 8 and 19.',
'[34] Produksjonsområdeforskriften (FOR-2017-01-16-61) §§ 9, 12–15 (traffic-light adjustment, exemption-based growth criteria, use of reduced capacity in closed units), as amended to FOR-2026-04-26-689.',
'[35] Nærings- og fiskeridepartementet (19 June 2026). Ny fargelegging i trafikklyssystemet: PO3 red; PO1, PO12, PO13 green; others yellow. https://www.regjeringen.no/no/aktuelt/ny-fargelegging-i-trafikklyssystemet-for-havbruk/id3167021/',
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
    # Schema order: pPr before rPr (appended below).
    # Schema order within pPr: keepNext, keepLines, then spacing.
    pp=node('w:pPr')
    if name.startswith('Heading'): pp.append(node('w:keepNext'))
    if name=='Equation': pp.append(node('w:keepLines'))
    pp.append(node('w:spacing',after=100 if name!='Equation' else 160))
    st.append(pp);st.append(rp);styles.append(st)

def xml(x): return E.tostring(x,encoding='utf-8',xml_declaration=True)
out=ROOT/'docs/Naveide_mathematical_model.docx'
with ZipFile(out,'w',ZIP_DEFLATED) as z:
    z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>''')
    z.writestr('_rels/.rels','''<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>''')
    z.writestr('word/_rels/document.xml.rels','''<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''')
    z.writestr('word/document.xml',xml(doc)); z.writestr('word/styles.xml',xml(styles))
print(f'Created {out.name}: {eqnum} native Word equations.')

"""Build the model specification (docs/Naveide_mathematical_model.docx) with editable Office Math.

Run from any directory with Python 3 and the packages in requirements.txt:
    python docs/build_supervisor_model.py
Numbers are read at build time from ModelConfig, config/scenarios/*.json, config/economics/*.json,
data/sites/ (cycles.csv, treatment_averages.json), the NYTEK certificates and the aquaculture register
(build_site_inputs.positions_per_tonne), the growth formula, module-level constants of the run scripts
and, for the few illustrative run figures, the run outputs in results/simulation/runs/, so they follow
the code. Prose and equations are written by hand and must be
updated in the same change as the code they describe (AGENTS.md).
"""
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as E
from zipfile import ZipFile, ZIP_DEFLATED
import ast
import csv
import json
import math
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT))
from aquaculture_model.config import ModelConfig
from economics.parameters import load_parameters
from build_site_inputs import positions_per_tonne, production_units, site_capacity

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


# ---------------------------------------------------------------- values read from the code and data
def read_json(rel):
    return json.loads((ROOT / rel).read_text(encoding='utf-8-sig'))


def const(rel, name):
    """A module-level constant of a source file, read without importing the module."""
    tree = ast.parse((ROOT / rel).read_text(encoding='utf-8-sig'))
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            v = n.value
            if isinstance(v, ast.Call) and getattr(v.func, 'id', '') == 'range':
                return range(*[ast.literal_eval(a) for a in v.args])
            return ast.literal_eval(v)
    raise KeyError(f'{name} not found in {rel}')


def pct(x, digits=1): return f'{100 * x:.{digits}f}%'
def num(x): return f'{x:,.0f}'


c = ModelConfig()
strategies = {s['scenario_id']: s for s in read_json('config/scenarios/strategies.json')}
staged = read_json('config/scenarios/staged.json')
conv, subm, semi = strategies['conventional'], strategies['submerged'], strategies['semi_closed']
beta = subm['lice_exposure_power']
averages = read_json('data/sites/treatment_averages.json')
nm, na = averages['nonmedicinal_average'], averages['national_average']
econ_files = [ROOT / f'config/economics/{n}.json' for n in ('shared', 'technologies', 'production_areas')]
params = load_parameters(*econ_files)
val = lambda name: params[name].value
sensitivity = read_json('config/economics/sensitivity.json')
sys.path.insert(0, str(ROOT / 'src'))
from economics.sensitivity import expand_cases
SENSITIVITY_CASES = expand_cases(sensitivity)
BETA_CASES = [c['biology']['lice_exposure_power'] for c in SENSITIVITY_CASES if 'lice_exposure_power' in c.get('biology', {})]
with open(ROOT / 'data/sites/cycles.csv', encoding='utf-8-sig', newline='') as f:
    cycles = list(csv.DictReader(f))
n_cycles, n_sites = len(cycles), len({r['locality_id'] for r in cycles})
by_po = {}
for r in cycles:
    by_po[int(r['production_area_code'])] = by_po.get(int(r['production_area_code']), 0) + 1
stocked = sorted(r['stocked'] for r in cycles)
MAX_EXTENSION = const('run_all.py', 'MAX_EXTENSION_WEEKS')
PLAUSIBLE_EXTENSION = const('run_all.py', 'PLAUSIBLE_EXTENSION_WEEKS')
MAX_MISSING_DAYS = const('src/production_strategies/base.py', 'MAX_MISSING_DAYS')
CROWDING = sorted(const('src/aquaculture_model/cohort.py', 'CROWDING'))
BURDENS = const('run_breakeven.py', 'BURDENS')
# FIRST_STOCKING is pd.Timestamp('YYYY-MM-DD') in build_site_inputs.py: read its literal argument.
_first = next(n.value.args[0].value for n in ast.parse((ROOT / 'build_site_inputs.py').read_text(encoding='utf-8-sig')).body
              if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'FIRST_STOCKING')
FIRST_STOCKING = date.fromisoformat(_first).strftime('%d %B %Y').lstrip('0')
LICE_YEARS = const('build_site_inputs.py', 'YEARS')
site_source = {}
for r in cycles:
    site_source[r['locality_id']] = r.get('site_cages_source', 'nytek')
source_count = {k: sum(v == k for v in site_source.values()) for k in ('nytek', 'mtb_estimate', 'unknown')}
by_year = {}
for r in cycles:
    by_year[r['stocked'][:4]] = by_year.get(r['stocked'][:4], 0) + 1
_positions = positions_per_tonne(production_units(), site_capacity())
POSITIONS_PER_1000T = f'{1000 * _positions["median"]:.2f}'
POSITIONS_IQR = f'{1000 * _positions["q25"]:.1f}–{1000 * _positions["q75"]:.1f}'
ESTIMATE_ERROR = f'about {100 * _positions["median_error"]:.0f}%'
# Illustrative figures from the run outputs (run_all.py, run_breakeven.py): the compared cycles' conventional runs.
RUNS = ROOT / 'results/simulation/runs'


def _rows(name):
    with open(RUNS / name, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


_dropped = {r['key'] for r in _rows('excluded.csv') + _rows('implausible.csv')}
_conv = [r for r in _rows('summary.csv') if r['scenario_id'] == 'conventional' and r['key'] not in _dropped]
BENCHMARK = {item: median(float(r[f'lcop_{item}']) for r in _conv) for item in ('smolts', 'labour', 'feed')}
BENCHMARK['total'] = median(float(r['lcop_nok_per_kg_round']) - float(r['lcop_licence']) for r in _conv)
_sweep = [r for r in _rows('breakeven_runs.csv') if r['scenario_id'] == 'conventional']
SWEEP_TOP = max(int(r['burden']) for r in _sweep)
SWEEP_RATE = {n: [float(r['treatment_weeks_per_year']) for r in _sweep if int(r['burden']) == n] for n in (10, SWEEP_TOP)}
# Louse generations from stocking to the first reported treatment, conventional (run_results.py)
with open(ROOT / 'results/simulation/first_treatment_generations.csv', encoding='utf-8-sig', newline='') as f:
    _gen = [float(r['generations_to_first_treatment']) for r in csv.DictReader(f) if r['generations_to_first_treatment']]
FIRST_TREATMENT_GENERATIONS, FIRST_TREATMENT_CYCLES = median(_gen), len(_gen)
MIN_CYCLE_WEEKS = const('build_site_inputs.py', 'MIN_CYCLE_WEEKS')
MIN_DEPTH = const('build_site_inputs.py', 'MIN_DEPTH_M')
# Monthly mortality behind the open-net reference loss (Oliveira et al. 2021), recovered from mu.
monthly_from_cycle = lambda mu: 1 - (1 - mu) ** ((365.25 / 12) / (7 * c.mortality_reference_weeks))
weekly_background = lambda mu: 1 - (1 - mu) ** (1 / c.mortality_reference_weeks)
seven_day = lambda rate: -math.expm1(-c.treatment_mortality_days * rate)
loss_share = lambda delta: min(1.0, max(0.0, -delta / c.tgc_base))
semi_fish = semi['max_fish_per_cage']
half = c.cages - c.stocked_cages
RED_CAP = __import__('pandas').read_csv(ROOT / 'results/simulation/red_area_capacity.csv')
HOLDER_CUT = {int(a): float(v) for a, v in __import__('pandas').read_csv(ROOT / 'data/sites/cycles.csv').query('holder_cut_capacity_t > 0').groupby('production_area_code').holder_cut_capacity_t.median().items()}
transfer_weights = sorted({s['transfer_weight_g'] for s in staged})
transfer_fasting = sorted({s['transfer_fasting_days'] for s in staged})

# ---------------------------------------------------------------- front matter
page('Salmon production model')
p('Mathematical specification', 'Subtitle')
p(f'NHH master thesis, Aksel Hestvik and Tjøstolv Midtskog. Generated from the code by docs/build_supervisor_model.py on {date.today():%d %B %Y}.')
p('Purpose. The model compares seven ways of producing one cohort of Atlantic salmon at Norwegian sea sites: conventional open-net cages (the baseline), submerged cages, a semi-closed unit for the whole cycle, and a semi-closed nursery followed by open-net or submerged grow-out with transfer at 1 or 2 kg. All strategies use the same biological engine. They differ only in the depth their temperature is taken from, which of the site’s reported treatments they keep, their background mortality and their physical units. A separate economic layer prices the physical output of each run as a levelised production cost per kg round weight (whole-fish equivalent, the unit of Fiskeridirektoratet’s profitability survey) and an equivalent annual value.')
p('Scope. Deterministic, weekly and in expected values. One run is one historical production cycle at one site: temperature and lice-larvae density come from the PreventLice model data at that site, treatment history from the site’s own BarentsWatch reports. There is no lice population model, no disease model, no oxygen-dependent growth and no optimisation of timing. Repeated cycles enter only the economic annualisation. The document describes the model; it reports no results.')
p('Time and notation', 'Heading2')
p('Week t runs from the source week’s Monday to the next Monday; t = 0 is the first week the site reported fish (the stocking proxy). Weights are in grams unless stated otherwise. The cohort is described by its fish count, its mean weight and the number of units in use; all fish share one mean weight and are spread evenly over the units in use. A superscript + marks the end-of-week state after growth and deaths, before harvest, split or transfer. Fish numbers are continuous expected values.')
table(['Symbol', 'Meaning / unit'], [
    ('N_t ; W_t ; c_t', 'Fish, mean weight (g) and units in use at the start of week t'),
    ('T_t', 'Weekly temperature of the strategy’s depth band (°C)'),
    ('q_t ; d_t ; δ_t', 'Treated share of the cohort, fasting days and TGC change of the week’s treatments'),
    ('h_t', 'Fasting days for an operation: split, transfer or harvest'),
    ('b ; p_t', 'Background and treatment mortality probability per week'),
    ('H_t ; Q_t ; F_t', 'Harvested fish, harvested live biomass (kg), feed (kg)'),
    ('C_0 ; C ; C_site', 'Units stocked; units in use after the split; the site’s cage positions (NYTEK, else estimated from MTB)'),
    ('V ; ρ_max ; N_max ; M', 'Unit volume (m³), density limit (kg/m³), fish per unit limit, site biomass limit (kg)'),
    ('R ; s ; β ; f', 'Relative lice exposure; kept share of treatment weeks; exponent; freshwater share of an average treatment'),
], [2600, 7000])

# ---------------------------------------------------------------- 1 data
page('1. Data and cycle selection')
p(f'build_site_inputs.py builds the inputs from national sources without manual export: BarentsWatch weekly lice reports and treatment records {LICE_YEARS[0]}–{LICE_YEARS[-1]} [1] ({LICE_YEARS[0]} only for the fallow week before the first stockings), NYTEK installation certificates (production-unit positions per site) [1], site capacity (MTB) in the aquaculture register [24], the population of conventional salmon grow-out sites used in Chapter 5 (stage1/simple/site_year.csv) and PreventLice site files with modelled temperature and copepodid density by depth and day [4, 5]. It writes data/sites/site_weeks.csv (one row per site and week), data/sites/cycles.csv (one row per selected cycle) and data/sites/treatment_averages.json (Section 4.3).')
p('A cycle is a run of consecutive weeks reported with fish, with a week reported without fish (“trolig uten fisk”) immediately before and after it. An unknown state or a calendar gap ends a run. The first week with fish is the stocking proxy; observed stocking dates, numbers and weights are not available.')
p(f'A cycle is selected when (i) the site is a conventional grow-out site in the Chapter 5 population, (ii) its PreventLice profile reaches at least {MIN_DEPTH} m (the semi-closed intake), (iii) the cycle is complete and stocked from {FIRST_STOCKING}, when PreventLice starts, and (iv) it has at least {MIN_CYCLE_WEEKS} active weeks (shorter runs are not grow-out cycles). Chapter 5’s regression covers 2021–2025; the cost model includes 2020 as well. The current inputs (data/sites/cycles.csv) hold {n_cycles:,} cycles at {n_sites} sites, stocked {stocked[0]} to {stocked[-1]}; by stocking year: ' + ', '.join(f'{k} {v}' for k, v in sorted(by_year.items())) + '; by production area: ' + ', '.join(f'PO{k} {v}' for k, v in sorted(by_po.items())) + '. How many of them are compared follows from the run outputs (results/simulation/runs/excluded.csv, below).')
p(f'Cage positions. The number of cage positions at the site, C_site, is the denominator of a treatment reported as k cages (Section 4.1). It comes from the site’s latest NYTEK certificate ({source_count["nytek"]} sites). A site without a certificate ({source_count["mtb_estimate"]} sites) gets an estimate: its MTB in the aquaculture register times the median number of positions per tonne of MTB at NYTEK sites ({POSITIONS_PER_1000T} per 1,000 t; interquartile range {POSITIONS_IQR}), rounded, and at least the largest k the site has reported. At NYTEK sites the median error of this estimate is {ESTIMATE_ERROR}. This is an assumption. {source_count["unknown"]} sites have neither; their k-cage records count as part of the site without a count. The source is recorded per cycle (site_cages_source: nytek, mtb_estimate, unknown). The positions are used for nothing else.')
p('A cycle is compared only when every strategy can be prepared: each depth band needs a complete temperature series (Section 2) and the submerged rule needs usable copepodid profiles (Section 8.1). run_all.py lists cycles that fail, and cycles where any strategy does not reach harvest, in results/simulation/runs/excluded.csv; the break-even sweep and the sensitivity runs use only the cycles not listed there. The thesis results (run_results.py) are per site: a site keeps its production system for many cycles, so each site’s value is the mean over its compared cycles and every site has the same weight.')
p('Treatment records. Each BarentsWatch treatment record is one event in its ISO week; exact duplicate records are dropped. From 2024 the records give the method (thermal, mechanical, freshwater, bath, in-feed or “annen behandling”) and, for treatments of part of the site, the number of cages. Before 2024 (2020–2023 in the selected cycles) non-medicinal treatments are reported only as “ikke-medikamentell” and partial treatments without a cage count; medicinal treatments keep their reported type (bath or in-feed) and active substance. Each site keeps its own history; the gaps before 2024 are filled with averages of the 2024–25 records (Sections 4.1 and 4.3), not with other sites’ records.')

# ---------------------------------------------------------------- 2 temperature
page('2. Temperature by depth band')
p(f'Each strategy takes its weekly temperature from a fixed depth band of the site’s PreventLice profile (meanTemp, NorFjords160 ocean model) [4]. For each day the temperature is the uniform mean over the integer depths z in the band Z; the weekly value is the mean over the complete days D_t of the week. A day is complete when every depth in the band has a value. Up to {MAX_MISSING_DAYS} missing days per week are accepted (PreventLice lacks single days at some sites); a week with more missing days excludes the cycle. Nothing is filled or extrapolated.')
eq(sub('T','t'),' = ',frac('1',seq('|',sub('D','t'),'|')),sumop('∑',seq('d ∈ ',sub('D','t')),'',seq(frac('1','|Z|'),sumop('∑','z ∈ Z','',sub('T','d,z')))))
table(['Strategy unit', 'Depth band', 'Basis'], [
    ('Conventional open net', f'{conv["depth_min_m"]}–{conv["depth_max_m"]} m', 'Assumption: a standard net pen to 15 m'),
    ('Submerged cage', f'{subm["depth_min_m"]}–{subm["depth_max_m"]} m', 'Assumption; cages submerged to 15 m as in Warren-Myers et al. (2022) [20]'),
    ('Semi-closed unit', f'{semi["depth_min_m"]} m', 'Pumped intake, 30–40 m in the Aquatraz C2 specification [10]'),
], [2600, 1800, 5200])
p('The band temperature is the fish’s exposure by assumption: fish distribution within the band, depth preference and within-week variation are not modelled. The temperature in the lice reports is not used for growth. Outside the temperature limits of the growth formula the rate at the nearest limit is used (Section 3).')

# ---------------------------------------------------------------- 3 growth
page('3. Growth and feed')
p(f'Potential growth follows Skretting’s growth model, received from Skretting in December 2026 [6]: the specific growth rate SGR(W, T) in percent per day from weight W (g) and temperature T (°C). The model is confidential; its code and coefficients are kept in the private repository (data/growth/skretting_sgr_formula.json, docs/sources/skretting_sgr_model.txt) and are not reproduced here. It replaces the Skretting (2012) table reproduced by Havbrukslare (NMBU) used until 8 December 2026. The rate is read by the standard definition of SGR (modelling assumption). The temperature is held within {c.growth_temperature_min_c:g}–{c.growth_temperature_max_c:g} °C (modelling assumption), as the fitted function falls to zero or below under about 1 °C and at about 22 °C; outside the limits the rate at the nearest limit is used and the week is flagged. No weight range was given. A week is seven daily steps at the weekly temperature:')
eq(sub('T̃','t'),' = min(max(',sub('T','t'),', ' + f'{c.growth_temperature_min_c:g}' + '), ' + f'{c.growth_temperature_max_c:g}' + ')')
eq(sub('U','0'),' = W ;   ',sub('U','d+1'),' = ',sub('U','d'),' ',par('1 + ',frac(seq('SGR',par(sub('U','d'),', ',sub('T̃','t'))),'100')),' ;   d = 0, …, 6 ;   ',sup('G','0'),' = ',sub('U','7'),' − W')
p(f'Growth after treatment. In the week after a treatment the treated share of the cohort loses a fixed share σ of its growth. Walde et al. (2023, Table 2) [2] report the effect as a change δ in the thermal growth coefficient over the seven days after treatment, against a baseline TGC of γ = {c.tgc_base:g}; the share of a week’s growth lost is −δ/γ (Section 4.2).')
eq(sub('ρ','t'),' = 1 − ',sub('q','t−1'),sub('σ','t−1'),' ;   ',sub('σ','t−1'),' = min',par('1, max',par('0, ',frac(seq('−',sub('δ','t−1')),'γ'))))
p('Fasting. Treatment fasting d_t applies to the treated share q_t; operation fasting h_t (split, transfer or harvest) to every fish. The exact days are unknown, so the two overlap as much as possible on the treated share. A day without feed removes one seventh of the week’s growth; weight loss and compensatory growth are not modelled.')
eq(sub('R','t'),' = ',par('1 − ',sub('q','t')),'max',par('0, 1 − ',frac(sub('h','t'),'7')),' + ',sub('q','t'),'max',par('0, 1 − ',frac(seq('max',par(sub('d','t'),', ',sub('h','t'))),'7')))
eq(sup(sub('W','t'),'+'),' = ',sub('W','t'),' + ',sup('G','0'),sub('ρ','t'),sub('R','t'))
p(f'Feed is a shared feed-conversion ratio times biomass gain on the fish alive at the start of the week, FCR = {c.fcr:g} for every strategy (provisional assumption; the FCR columns of the source table are not used).')
eq(sub('F','t'),' = ',frac(seq('FCR · ',sub('N','t'),par(sup(sub('W','t'),'+'),' − ',sub('W','t'))),'1000'))

# ---------------------------------------------------------------- 4 treatments
page('4. Treatments')
p('4.1 Events and coverage', 'Heading2')
p('Each record e in week t gives a method m_e and a coverage q_e, the share of the cohort treated. Coverage is the share of the site’s cage positions treated, C_site from NYTEK or estimated from MTB (Section 1), independent of how many units the modelled cohort occupies, and it is applied uniformly to the cohort’s occupied units. This assumes that the modelled cohort is representative of the site.')
table(['Reported scope', 'Coverage q_e'], [
    ('Whole site (“hele lokaliteten”)', '1'),
    ('Part of the site with k cages (“deler av lokaliteten; antall merder k”)', 'min(1, k / C_site); as without a count if C_site is unknown'),
    ('Part of the site without a cage count (all partial records before 2024)', f'{c.partial_site_coverage:.3f}: mean of k / C_site over the 2024–25 partial records with a count'),
    ('Synthetic average treatment (break-even sweep only, Section 10.2)', f'{c.national_average_coverage:.3f}: mean coverage of the 2024–25 records'),
    ('Scope missing', '0 (no exposure is invented; no 2019–25 record lacks a scope)'),
], [5400, 4200])
p('4.2 Method effects', 'Heading2')
p(f'Fasting days, TGC change and excess mortality per method are those of Walde et al. (2023, Table 2) [2]; the cost per kg treated is the same table’s, indexed to 2025 NOK (Section 9). Excess mortality is a daily rate λ applied over {c.treatment_mortality_days:g} days once, at the end of the treatment week. The listed rates are used as fixed coefficients, not as estimated site means.')
methods = [
    ('Thermal', c.fasting_days_thermal, c.delta_tgc_thermal, c.mortality_daily_thermal, 'thermal'),
    ('Mechanical', c.fasting_days_mechanical, c.delta_tgc_mechanical, c.mortality_daily_mechanical, 'mechanical'),
    ('Freshwater', c.fasting_days_freshwater, c.delta_tgc_freshwater, c.mortality_daily_freshwater, 'freshwater'),
    ('Bath, hydrogen peroxide', c.fasting_days_bath, c.delta_tgc_hydrogen_peroxide, c.mortality_daily_hydrogen_peroxide, 'hydrogen_peroxide'),
    ('Bath, other medicinal substance', c.fasting_days_bath, c.delta_tgc_medicinal, c.mortality_daily_medicinal, 'medicinal'),
    ('Bath, product not identified', c.fasting_days_bath, c.delta_tgc_bath, 0.0, 'medicinal'),
    ('In-feed', c.fasting_days_feed, c.delta_tgc_feed, c.mortality_daily_feed, 'medicinal'),
    ('Non-medicinal, method unknown', c.fasting_days_nonmedicinal_average, c.delta_tgc_nonmedicinal_average, c.mortality_daily_nonmedicinal_average, 'nonmedicinal_average'),
    ('Synthetic average (break-even)', c.fasting_days_national_average, c.delta_tgc_national_average, c.mortality_daily_national_average, 'national_average'),
]
table(['Method', 'Fasting (days)', 'TGC change δ', 'Growth lost next week', '7-day excess mortality', 'Cost (NOK/kg treated)'],
      [(m, f'{d:.2f}', f'{dt:.3f}', pct(loss_share(dt)), pct(seven_day(lam), 3), f'{val("treatment_cost_nok_per_kg_treated." + price):.3f}')
       for m, d, dt, lam, price in methods], [2700, 1100, 1300, 1500, 1500, 1500])
p('Mapping. Thermal, mechanical and freshwater follow the reported method. A bath takes the effects of its active substance when the week has exactly one bath, no in-feed treatment and products of one kind; otherwise the product is not identified: the bath keeps 5 fasting days and the medicinal growth loss, gets no treatment mortality (flagged as unresolved) and is priced as medicinal. In-feed treatments have no fasting, growth loss or mortality, add no coverage (Section 4.4) and are priced as medicinal. “ikke-medikamentell” (before 2024) and “annen behandling” (any year) take the non-medicinal average of Section 4.3. A record with a missing or unrecognised method is kept as “unresolved” with no biological effect; this does not occur in the current inputs. The method table is METHODS in treatments.py; each method’s effects are the ModelConfig fields named after it.')
p('4.3 Average treatments from the 2024–25 records', 'Heading2')
w = nm['weights']
p(f'build_site_inputs.treatment_averages derives two averages from the {averages["records"]:,} treatment records of 2024–25 and writes them to data/sites/treatment_averages.json; ModelConfig holds the same values and a test keeps them equal. Each effect is a weighted mean of the method effects in Section 4.2; mortality is averaged as a seven-day probability and converted back to a daily rate.')
p(f'Non-medicinal average: the known non-medicinal methods weighted by number of records, mechanical {pct(w["mechanical"])}, thermal {pct(w["thermal"])}, freshwater {pct(w["freshwater"])}. “Annen behandling” has no effect of its own in Walde et al. and is therefore not part of the mix. Its freshwater share f = {pct(c.nonmedicinal_average_freshwater_share)} is used by the submerged rule (Section 8.1).')
p(f'National average (break-even sweep only): all 2024–25 records with known scope and a method the engine recognises, classified by the rule of Section 4.2 within each site and week (a bath with an unidentified product, “Annet virkestoff” or no product is unresolved: bath fasting, the medicinal growth loss, no mortality; a record without a type takes its action, “ikke-medikamentell”), weighted by coverage: ' + ', '.join(f'{k.replace("_", " ")} {pct(v)}' for k, v in sorted(na['weights'].items(), key=lambda kv: -kv[1])) + f'. Its coverage is the mean coverage of those records ({c.national_average_coverage:.3f}). Its freshwater share, coverage-weighted like its other quantities, is the freshwater weight plus the non-medicinal-average weight times that average’s freshwater share: f = {pct(c.national_average_freshwater_share)}. The weights also set its price (Section 9).')
p('4.4 Weekly aggregation', 'Heading2')
p('treatments.weekly_treatments turns each week’s records into one row: temperature, coverage, fasting, the previous week’s coverage and TGC change (for the growth loss) and the background and treatment mortality probabilities. Several records in one week may concern the same or different cages; the reports do not say which. To avoid counting the same fish twice the week takes the largest coverage, the longest fasting and the strongest growth loss, each over the week’s records with a biological effect, E_t: the records with fasting days or a growth loss. In-feed records and records with an unresolved method have neither and add no coverage; they have no treatment mortality either. Treatment mortality pairs each record’s own coverage with its own loss before taking the maximum. Coverage, fasting and growth loss are maximised separately, so a week’s coverage may come from one record and its fasting and growth loss from another. The rule understates exposure when different cages are treated in the same week, and overstates it when a small treatment with a large effect coincides with a larger treatment with a smaller effect.')
eq(sub('q','t'),' = ',sub('max',seq('e ∈ ',sub('E','t'))),sub('q','e'),' ;   ',sub('d','t'),' = ',sub('max',seq('e ∈ ',sub('E','t'))),sub('d','e'),' ;   ',sub('δ','t'),' = ',sub('min',seq('e ∈ ',sub('E','t'))),sub('δ','e'),' ;   ',sub('p','t'),' = ',sub('max',seq('e ∈ ',sub('E','t'))),par(sub('q','e'),sub('p','e')),' ;   ',sub('p','e'),' = 1 − exp',par('−7',sub('λ','e')))
p('With no records all four are zero. A strategy changes the treatment history only by editing the records before the engine runs (Section 8): a removed record or week loses its fasting, its next-week growth loss, its mortality and its cost together.')

# ---------------------------------------------------------------- 5 mortality
page('5. Mortality')
mu_open = c.baseline_cycle_mortality
mu_semi = semi['baseline_cycle_mortality']
p(f'Background mortality is a constant weekly probability b. For open nets and submerged cages it is the mean mortality in months without non-medicinal lice treatments in Oliveira et al. (2021, Table 1; months above 2% excluded) [3], m = {1000 * monthly_from_cycle(mu_open):.2f} dead per 1,000 fish per month, compounded over the reference period of L = {c.mortality_reference_weeks} weeks: μ = {pct(mu_open, 2)}. For the semi-closed unit μ = {pct(mu_semi, 0)} over the same period, an assumption informed by the Aquatraz trials [11]. The weekly rate is the same in every week, also beyond L; real mortality is higher after sea transfer and towards harvest.')
eq('μ = 1 − ',sup(par('1 − m'),seq('7L / 30.44')),' ;   b = 1 − ',sup(par('1 − μ'),'1/L'))
table(['Unit', 'Reference loss μ (78 weeks)', 'Weekly probability b'], [
    ('Conventional and submerged', pct(mu_open, 2), f'{weekly_background(mu_open):.6f}'),
    ('Semi-closed (full cycle and nursery)', pct(mu_semi, 2), f'{weekly_background(mu_semi):.6f}'),
], [3600, 3000, 3000])
p('Order within the week: growth with fasting, then background deaths, then treatment deaths on the survivors. Deaths are not size-selective, so the mean weight is unchanged by them; dead biomass is valued at the end-of-week weight.')
eq(sup(sub('D','t'),'b'),' = ',sub('N','t'),'b ;   ',sup(sub('D','t'),'p'),' = ',par(sub('N','t'),' − ',sup(sub('D','t'),'b')),sub('p','t'),' ;   ',sup(sub('N','t'),'+'),' = ',sub('N','t'),' − ',sup(sub('D','t'),'b'),' − ',sup(sub('D','t'),'p'))
p('No mortality is added for the split or the transfer (Sections 6 and 8.3), since no source gives a number; the Aquatraz final report notes “noe forhøyet dødelighet” after moving fish [11]. This favours the strategies that move fish.')

# ---------------------------------------------------------------- 6 cohort and capacity
page('6. Cohort, units and capacity')
p(f'Every strategy stocks one cohort of {c.initial_fish:,} smolts at {c.initial_weight_g:g} g, the Norwegian mean weight at release in the FHF/Nofima survey of large-smolt production (200 g for spring and 180 g for autumn releases; no national register exists) [27]. Open nets and submerged cages are stocked in {c.stocked_cages} cage positions of {c.max_fish_per_cage:,} fish (the per-unit limit of akvakulturdriftsforskriften § 47a [12]) and split into {c.cages} positions at {c.split_weight_g / 1000:g} kg; all {c.cages} positions are paid for the whole cycle. The semi-closed unit is one Aquatraz C2 unit of {semi["cage_volume_m3"]:,} m³ holding the whole cohort: {semi_fish:,} fish and {semi["max_density_kg_m3"]:g} kg/m³ as in the dispensation for Aquatraz G1–G4 [9]; it is never split.')
table(['Setting', 'Conventional / submerged', 'Semi-closed unit (full cycle and nursery)'], [
    ('Fish stocked', f'{c.initial_fish:,} at {c.initial_weight_g:g} g', f'{c.initial_fish:,} at {c.initial_weight_g:g} g'),
    ('Units stocked → after split', f'{c.stocked_cages} → {c.cages} positions', f'{semi["stocked_cages"]} unit, no split'),
    ('Volume per unit', f'{c.cage_volume_m3:,.0f} m³', f'{semi["cage_volume_m3"]:,} m³'),
    ('Density limit', f'{c.max_density_kg_m3:g} kg/m³', f'{semi["max_density_kg_m3"]:g} kg/m³'),
    ('Fish per unit limit', f'{c.max_fish_per_cage:,}', f'{semi_fish:,}'),
    ('Background mortality (78 weeks)', pct(mu_open, 1), pct(mu_semi, 0)),
], [2800, 3200, 3600])
p('Split', 'Heading2')
p(f'Let t* be the first week whose start-of-week mean weight is at least {c.split_weight_g:,.0f} g. The split takes place at the end of the first week from t* to t* + {c.split_window_weeks} that holds a crowding treatment ({", ".join(CROWDING)}), so that one handling serves both; otherwise at the end of week t*. The weeks are checked in the strategy’s own treatment schedule, after any removal. All fish fast {c.split_fasting_days:g} days in the split week (Brønnbåtveilederen, section 3.6, median fasting before sorting and treatment [7]); combined with a treatment the longer fasting applies (Section 3). The cohort is then spread evenly over all C units, and the fish placed in the new units are moved by well-boat:')
eq(sub('c','t+1'),' = C ;   ',sup(sub('N','t'),'mv'),' = ',sup(sub('N','t'),'+'),frac(seq('C − ',sub('C','0')),'C'),' ;   ',sup(sub('B','t'),'mv'),' = ',frac(seq(sup(sub('N','t'),'mv'),sup(sub('W','t'),'+')),'1000'))
p(f'With C₀ = {c.stocked_cages} and C = {c.cages} half the fish are moved. The split adds no mortality, is not a lice treatment, is never removed by a strategy and does not count towards the treatment burden. Its cost is the well-boat rate on the moved biomass (Section 9).')
p('Capacity checks', 'Heading2')
p('Each week, before deaths are credited, the peak biomass (start fish at the end-of-week weight) is checked per unit in use against the density limit and the fish per unit limit, and in total against the site biomass limit M:')
eq(sub('P','t'),' = ',frac(seq(sub('N','t'),sup(sub('W','t'),'+')),'1000'),' ;   ',sub('P','t'),' ≤ M ;   ',frac(sub('P','t'),seq(sub('c','t'),'V')),' ≤ ',sub('ρ','max'),' ;   ',frac(sub('N','t'),sub('c','t')),' ≤ ',sub('N','max'))
p('M is the site’s own licensed capacity (MTB) in the aquaculture register (kapasitet_lok, snapshot 2026), set per cycle (run_all.cycle_config). The limit binds all biomass at the site whatever the technology, the closed unit included (akvakulturdriftsforskriften § 47 third paragraph). A cycle at a site without a capacity in the register is not run, and a cycle in which any strategy breaches the limit is left out. A breach stops the run with the fish in the sea and no harvest (status capacity_infeasible). Stocking is checked against the same limits (cohort.check_stocking). These weekly checks do not prove continuous compliance.')
p('Accounting identities (the fish residual is written to each run’s summary):')
eq(sub('N','0'),' = ',sub('N','end'),' + ∑',sup('D','b'),' + ∑',sup('D','p'),' + ∑H ;   ',sub('B','start'),' + ',sub('B','growth'),' = ',sub('B','end'),' + ',sub('B','dead'),' + ',sub('Q','harvest'))

# ---------------------------------------------------------------- 7 harvest and horizon
page('7. Harvest and run horizon')
p(f'All strategies harvest the whole cohort in one operation in the first week whose predicted end-of-week mean weight, after harvest fasting for all fish, reaches W_harv = {c.harvest_weight_g / 1000:.1f} kg live. 5.0 kg live is 4.69 kg round weight, inside the national mean harvest weight of 4.60–4.94 kg round in 2021–2025 (Fiskeridirektoratet biomass statistics, harvested kg over harvested fish; own calculation) [8]. Harvest fasting is {c.harvest_fasting_degree_days:g} degree-days, the minimum most slaughterhouses ask for (Sjømat Norge 2020, Tiltaksveileder, section 6.5) [7], at most {c.harvest_fasting_max_days:g} days:')
eq(sup(sub('h','t'),'harv'),' = min',par(f'{c.harvest_fasting_max_days:g}, ',frac(f'{c.harvest_fasting_degree_days:g}',sub('T','t'))))
p('At the start of each week the engine computes the candidate end-of-week weight Ŵ with harvest fasting (the longer of harvest and split fasting in a split week). If it reaches the target, the week runs with that fasting and every surviving fish is harvested at the end of the week, provided the capacity checks pass. Otherwise the week runs with treatment (and split) fasting only and the decision is repeated next week, so no fish fast repeatedly while waiting. The decision uses only the current week’s temperature and treatments.')
eq(sub('I','t'),' = 1',par(sub('Ŵ','t'),' ≥ ',sub('W','harv')),' ;   ',sub('H','t'),' = ',sup(sub('N','t'),'+'),sub('I','t'),' ;   ',sub('Q','t'),' = ',frac(seq(sub('H','t'),sup(sub('W','t'),'+')),'1000'))
p('The harvested weight is the week’s end weight and may exceed 5.0 kg; biomass is never reset to the target. There is no upper weight limit, harvest quota or vessel schedule. Harvested biomass is live weight; economics converts it to round weight.')
p('Run horizon', 'Heading2')
p(f'A run starts at the observed stocking week and may continue up to {MAX_EXTENSION} weeks past the last observed week with fish, so that every strategy can reach harvest. A cycle is used in the results only if the conventional cohort harvests within {PLAUSIBLE_EXTENSION} weeks of the observed fallowing: a site is harvested over several weeks, so a longer gap means the observed cohort started from a different smolt size or ended for reasons outside the model (plausibility criterion; applied to the conventional cohort only, so that a slow alternative does not drop a cycle). Extension weeks must be consecutive and fully covered by the PreventLice profile; the extension stops at the first gap. The site was fallow or held another cohort in those weeks, so in the historical replay they carry no treatments and no lice counts (no records exist for them); a strategy that needs more of them gains treatment-free weeks. The break-even sweep (Section 10.2) is not a replay: its synthetic schedule may place treatments in extension weeks, because the modelled fish are at the site in those weeks. The number of extension weeks is reported per strategy. A run that has not harvested by the end of the input stops with status target_not_reached_within_input.')

# ---------------------------------------------------------------- 8 strategies
page('8. Strategies')
label = {'conventional': 'Conventional', 'submerged': 'Sub', 'semi_closed': 'SC'}
for s in staged:
    tail = 'Open' if strategies[s['growout_scenario_id']]['technology'] == 'conventional' else 'Sub'
    label[s['scenario_id']] = f'SC {s["transfer_weight_g"] / 1000:g} kg → {tail}'
rows = [('conventional', 'Baseline', 'Open net, whole cycle'), ('submerged', 'One system', 'Submerged cage, whole cycle'),
        ('semi_closed', 'One system', 'Semi-closed unit, whole cycle')]
for s in staged:
    tail = 'open net' if strategies[s['growout_scenario_id']]['technology'] == 'conventional' else 'submerged cage'
    group = 'SC nursery, then open' if tail == 'open net' else 'SC nursery, then submerged'
    rows.append((s['scenario_id'], group, f'Semi-closed nursery to {s["transfer_weight_g"] / 1000:g} kg, then {tail}'))
p('Seven strategies in three groups are compared with the conventional baseline (config/scenarios/strategies.json and staged.json). The staged strategies form a 2 × 2 design: grow-out in open nets or submerged cages, transfer at 1 or 2 kg.')
table(['Scenario ID', 'Label', 'Group', 'Description'], [(sid, label[sid], g, d) for sid, g, d in rows], [2200, 1800, 2400, 3200])
p('8.1 Submerged cage', 'Heading2')
p(f'The submerged cage takes its temperature at {subm["depth_min_m"]}–{subm["depth_max_m"]} m and keeps a share of the site’s reported treatment weeks. The share follows the relative lice exposure R: the copepodid density in the fish band relative to the conventional band {subm.get("lice_reference_depth_min_m", 1)}–{subm.get("lice_reference_depth_max_m", 15)} m, from PreventLice meanCopDensity (national salmon-lice model on NorKyst-800 [5]). For each observed week of the cycle the seven daily profiles are averaged by depth and each band mean ψ is taken over the depths the lice model covers. The model reaches about 19 m, so the 15–30 m band uses 15–19 m, its upper and most exposed part; nothing is extrapolated. Weeks without data in both bands, or with zero density in the reference band, are skipped. Extension weeks are excluded, as the treatment records come from the observed weeks.')
eq('R = ',frac(sumop('∑','t','',sub('ψ','t,band')),sumop('∑','t','',sub('ψ','t,ref'))),' ;   s = ',sup('R','β'),' ;   β = '+f'{beta:g}')
p('R is a ratio of sums, so weeks with high infection pressure dominate. The site’s treatment weeks are then thinned. Freshwater records are never removed: freshwater is also the main treatment for amoebic gill disease (AGD), which depth is not shown to prevent, and the reports do not give the purpose. A week holding only freshwater records is kept as reported. Every other treatment week belongs to one of two classes: average-method weeks (a record of non-medicinal method unknown, i.e. “ikke-medikamentell” before 2024 or “annen behandling”, or the synthetic break-even treatment) and other weeks. Within each class the kept weeks are spread evenly in time, numbered from the start of the cycle; the n-th week of a class is kept if')
eq('keep the n-th week  ⇔  ⌊n s + ½⌋ > ⌊',par('n − 1'),'s + ½⌋')
p(f'so round(n s) of the first n weeks are kept with all their records. In a removed week the freshwater records stay and the other records go. An average treatment contains a freshwater part f (f = {pct(c.nonmedicinal_average_freshwater_share)} for the non-medicinal average, {pct(c.national_average_freshwater_share)} for the synthetic average, Section 4.3). Of the removed average-method weeks, a share f, again spread evenly by the same rule, keeps its average record, with its coverage, relabelled as freshwater, so it takes the freshwater effects and price. The expected share of average-method weeks that keep a treatment is therefore')
eq(sub('s','avg'),' = s + ',par('1 − s'),'f')
p('In-feed and bath records in other weeks are thinned with share s like any other non-freshwater record. A removed record loses its fasting, growth loss, mortality and cost; the remaining records of the week are aggregated as in Section 4.4. Products are kept only if a bath record remains.')
p(f'Basis for β = {beta:g}. Copepodids concentrate near the surface: models place 60–75% of them in the upper 5 m [21], and lice on fish in cages protected to 0–16 m fell by about 19% per metre [16]. National lice models take infection as proportional to copepodid density [5, 17, 18], which motivates R as relative infestation. Treatments respond less than proportionally, because part of the lice originate within the farm [18] and treatments follow thresholds; halving lice gave 25% fewer delousings in a commercial cycle, an elasticity of about 0.4 [19]. β = {beta:g} lies between this estimate and proportionality; {" and ".join(f"{b:g}" for b in BETA_CASES)} are sensitivity cases (Section 10). Field reductions in treatments for submerged farming are reported at roughly 50–95% [20].')
p('Limitations. The lice model has a surface salinity bias that can overstate near-surface lice in inner fjords [5]; brackish layers can push lice deeper; lice may adapt to deeper farming; fish are assumed to stay in the band. The submerged cage gets no growth or mortality effect of depth other than through temperature, and functioning air access and adequate oxygen are assumed.')
p('8.2 Semi-closed unit', 'Heading2')
p(f'The semi-closed unit takes its temperature at the {semi["depth_min_m"]} m intake and has background mortality {pct(mu_semi, 0)} over 78 weeks. Every reported treatment week is removed, freshwater and in-feed included: the unit is assumed to need no treatments behind its closed wall and deep intake. Deep-intake closed systems have shown 98–99.7% lower lice infestation [22]; the Aquatraz trials used no cleaner fish [11]. The model thus treats freshwater asymmetrically: the submerged cage keeps every freshwater record (AGD), the semi-closed unit is assumed to avoid them, which is not documented for AGD. Adequate oxygen and water exchange and an intake temperature representative of the fish are assumed and not modelled; added oxygen at high biomass is not costed.')
p('8.3 Semi-closed nursery, then open net or submerged cage', 'Heading2')
p(f'The nursery is the semi-closed unit of Section 8.2 with the whole cohort. Transfer follows the harvest rule of Section 7 with the transfer weight W_tr ({", ".join(f"{x:,.0f}" for x in transfer_weights)} g) as target and {", ".join(f"{x:g}" for x in transfer_fasting)} days of transfer fasting for all fish (transport); the fish are moved at the end of the first week whose fasting-adjusted mean reaches W_tr. The transfer adds no mortality. All surviving fish are moved by well-boat straight into the {c.cages} grow-out positions, with no separate split:')
eq(sub('N','t+1'),' = ',sup(sub('N','t'),'+'),' ;   ',sub('W','t+1'),' = ',sup(sub('W','t'),'+'),' ;   ',sub('c','t+1'),' = C ;   ',sup(sub('B','t'),'mv'),' = ',frac(seq(sup(sub('N','t'),'+'),sup(sub('W','t'),'+')),'1000'))
p('From the next week the grow-out stage uses its own strategy’s depth band, treatment schedule, background mortality, units and capacity limits, and harvests by Section 7. The grow-out schedule is the conventional or submerged schedule of the whole cycle cut at the transfer: for a submerged grow-out, R is computed over the whole observed cycle (the transfer week is known only after the run) and the kept-week numbering starts at stocking. No treatment effect carries over from the nursery, which has no treatments: the grow-out weeks start with no previous-week growth loss. Transfer is not harvest and earns no revenue.')
p(f'Lice-free period after the transfer. The transferred fish carry no lice, and a treatment presupposes adult female lice, so the grow-out schedule cannot apply from the first week. Female salmon lice pass {c.lice_stages_to_adult} stages from copepodid to adult at a mean daily molt rate r(T) = {c.lice_molt_rate_b} T² + {c.lice_molt_rate_c} T + {c.lice_molt_rate_d} stages per day (Hamre et al. 2019, Table 3, females, fitted at 6–21 °C [25]; one generation is {c.lice_stages_to_adult} / r(T) days: {c.lice_stages_to_adult / (c.lice_molt_rate_b * 36 + c.lice_molt_rate_c * 6 + c.lice_molt_rate_d):.0f} days at 6 °C, {c.lice_stages_to_adult / (c.lice_molt_rate_b * 100 + c.lice_molt_rate_c * 10 + c.lice_molt_rate_d):.0f} at 10 °C, {c.lice_stages_to_adult / (c.lice_molt_rate_b * 225 + c.lice_molt_rate_c * 15 + c.lice_molt_rate_d):.0f} at 15 °C; Stien et al. 2005 agree within days [26]). Each grow-out week adds 7 r(T_t) / {c.lice_stages_to_adult} generations at the grow-out depth temperature, and every treatment record in a week that ends before G = {c.transfer_lice_free_generations:g} generation has accumulated is removed; for a submerged grow-out this applies to the weeks kept by Section 8.1. G = 1 is the biological lower bound (the first adult females appear at about 0.87 of a generation); for comparison, conventional cohorts in the compared cycles accumulate a median of ' + f'{FIRST_TREATMENT_GENERATIONS:.1f} generations ({FIRST_TREATMENT_CYCLES:,} cycles with a reported treatment) at the 1–15 m temperature from stocking to the first week with a reported treatment (results/simulation/first_treatment_generations.csv, run_results.py). The removed weeks are reported as treatment_weeks_quarantined.')
p('The nursery is free for another batch after a fallow of ' + f'{val("nursery_fallow_weeks"):g} weeks; this enters only the economics (Section 9).')

# ---------------------------------------------------------------- 9 economics
page('9. Economic evaluation')
p('Economics is a separate layer and never changes the biology. src/scenarios/economic_input.py writes the only interface: one row per strategy and week with physical quantities and no prices (smolts stocked, start fish and biomass, feed, deaths and dead biomass, treatment methods, categories and coverage, treated biomass = coverage × start biomass, biomass moved by well-boat, harvested fish and live biomass). src/economics prices these rows. Every economic parameter is a JSON object with value, unit, source and status (literature, data, assumption, scenario, missing); the calculation refuses missing values. All prices are 2025 NOK (SSB CPI 03014), and every per-kg cost and price is per kg round weight (whole-fish equivalent, NS 9417:2023), the unit of the profitability survey [23]; treatment and well-boat costs are per kg live weight treated or moved.')
p('Cycle and discounting', 'Heading2')
p(f'A cycle runs from stocking (τ = 0) through the T_p simulated weeks and a site fallow of T_f = {val("fallow_weeks"):g} weeks (median planned fallow in Mattilsynet’s active driftsplaner [13]; legal minimum two months [12]). Smolts are paid at τ = 0; other flows at the end of week τ. With real annual rate r = {val("discount_rate_real_annual"):g} [14]:')
eq(sub('v','τ'),' = ',sup(par('1 + r'),'−τ/52'),' ;   ',sub('r','w'),' = ',sup(par('1 + r'),'1/52'),' − 1 ;   a(A) = A',frac(sub('r','w'),seq(sup(par('1 + ',sub('r','w')),'52'),' − 1')))
p('a(A) is the weekly end-of-week payment with the same present value as an annual amount A paid at the year end.')
p('Variable costs', 'Heading2')
eq(sub('C','smolt,0'),' = ',sub('P','smolt'),sub('N','0'),' ;   ',sub('C','feed,τ'),' = ',sub('P','feed'),sub('F','τ'),' ;   ',sub('C','treat,τ'),' = ',sub('max',seq('e ∈ ',sub('E','τ'))),sub('P','treat'),par(sub('m','e')),' · ',sub('q','τ'),sub('B','τ'))
eq(sub('C','harv,τ'),' = ',sub('P','harv'),'Y',sub('Q','τ'),' ;   ',sub('C','other,τ'),' = ',par('O + ',sub('P','ins')),'Y',sub('Q','τ'),' ;   ',sub('C','wb,τ'),' = ',sub('P','wb'),sup(sub('B','τ'),'mv'),' ;   ',sub('C','prev,τ'),' = ',sub('P','prev'),sub('φ','open'),'Y',sub('Q','τ'))
p(f'Y = 1 / {val("live_per_round_weight"):g} = {1 / val("live_per_round_weight"):.3f} kg round weight per kg live (NS 9417:2023), so YQ_τ is the harvest in round weight. The production fee, set by law per kg gutted, is converted to round weight inside the other operating cost. A treatment week is one treatment of the treated biomass q_τ B_τ (start-of-week biomass) at the highest price among the week’s methods (Section 4.2); q_τ is the weekly coverage of Section 4.4, so a week with only in-feed or unresolved records has no treated biomass and no treatment cost. The well-boat rate applies to the biomass moved at the split and at the transfer. The preventive lice cost (cleaner fish, lice skirts; an industry average per kg round weight) applies to open-net production only; for a staged cohort it is weighted by the share φ_open of the cohort’s biomass gain made in open nets or submerged cages, with gains from stocking to transfer and from transfer to harvest:')
eq(sub('φ','open'),' = ',frac(sumop('∑','k','',seq(sub('u','k'),sub('g','k'))),sumop('∑','k','',sub('g','k'))),' ;   ',sub('u','k'),' ∈ {0, 1}')
p('Plant, labour and occupancy', 'Heading2')
p(f'The cohort occupies {c.cages} open or submerged positions, or one semi-closed unit, or one unit and then {c.cages} positions. Each infrastructure component has an investment I and an economic life n and is annuitised without salvage value. Submerged positions carry the conventional components plus the submergence investment. Site components (feed barge, workboats) and the semi-closed extra staff serve several cohorts; one cohort of {c.initial_fish:,} fish carries the share θ = {val("site_cost_share_per_cohort"):.4g} of a site. Energy is per unit-year (semi-closed pumping, fixed regardless of fish number; zero for open and submerged cages).')
eq('κ(n) = ',frac('r',seq('1 − ',sup(par('1 + r'),'−n'))),' ;   ',sub('A','cap'),' = θ',sumop('∑','i','',seq(sub('I','i'),'κ',par(sub('n','i')))),' + ',sumop('∑','k','',seq(sub('c','k'),sumop('∑','j','',seq(sub('I','kj'),'κ',par(sub('n','kj')))))))
eq(sub('A','maint'),' = θ',sub('m','site'),sumop('∑','i','',sub('I','i')),' + ',sumop('∑','k','',seq(sub('c','k'),sub('m','k'),sumop('∑','j','',sub('I','kj')))),' ;   ',sub('A','en'),' = ',sumop('∑','k','',seq(sub('c','k'),sub('e','k'),sub('P','el'))))
eq(sub('A','lab'),' = ',sub('P','lab'),par('θ',sumop('∑','k','',sub('z','k')),' + ',frac(seq(sup('Q','round'),' · 52'),seq(sub('T','occ'),' ',sub('L','FTE')))))
p(f'Base staffing follows output: the cohort’s harvest in round weight (live / {val("live_per_round_weight"):g}) per year of occupancy, divided by the industry’s {val("labour_round_tonnes_per_fte"):g} t round weight per FTE. Extra staffing z_k is counted once per distinct technology. Capital, maintenance and labour are paid as a(A) in every week the cohort occupies a site, fallow included; energy only in the weeks with fish in the unit.')
p(f'Occupancy. A single-system cohort occupies its site for τ = 1, …, T_p + T_f. A staged cohort uses two units at the same site (the nursery stands at the grow-out site, whose 35 m temperature it uses, and shares its feed barge and workboats, charged once from stocking through the site’s fallow), each unit charged only while this cohort occupies it: the nursery unit (and its staff) from stocking through the nursery fallow, τ = 1, …, T_n + {val("nursery_fallow_weeks"):g}; the grow-out site from transfer through harvest and fallow, τ = T_n + 1, …, T_p + T_f. The nursery’s remaining time is assumed to serve other cohorts. The cohort repeats when its grow-out cages are free, so T_occ = T_p + T_f − T_n for a staged cohort and T_p + T_f otherwise; output per year and EAV are per year of that occupancy.')
p('Licensed capacity and the red-area cut', 'Heading2')
p(f'Standing biomass needs licensed capacity (MTB), capped per holder and production area; fish in sea-based semi-closed units count [12]. A perpetual licence costs its forgone return, so each tonne of start-of-week biomass in a production week costs P_MTB r per year, P_MTB = {val("mtb_price_nok_per_tonne"):,} NOK/t (2026 fixed price for capacity growth, taken as 2025 NOK without deflation) [15]. Fallow weeks carry no charge, as the cap is shared across the holder’s sites. Capacity cut by the traffic-light system (produksjonsområdeforskriften § 9) belongs to each licence, accumulates over the rounds and stays cut until the area is green (§§ 11, 13); it may be used only in units meeting §§ 14–15, within the biomass cap the licence belongs to [15]. The closed unit is assumed to qualify. For each site the model takes the cut capacity K of the largest licence holder with a licence connected to the site, in the site’s area, from the licence register (original minus current capacity; holder_cut_capacity_t in data/sites/cycles.csv): in each production week a qualifying unit holds min(B_cl, K) tonnes on cut capacity, with no MTB charge, and the rest on ordinary capacity. Only PO3, PO4 and PO5 have been cut (register December 2026: 10.2%, 14.9% and 5.9% of the original capacity of commercial grow-out licences; the 2026 cut in PO3 is not yet in force); median K at the compared cycles there: ' + ', '.join(f'PO{a} {v:,.0f} t' for a, v in sorted(HOLDER_CUT.items())) + '. One legal entity is counted; joint biomass caps between companies are not. The value is that of the first unit(s): if all a holder’s sites in the area used closed units, the cut capacity would be shared among them. The cut capacity in PO3–PO5 carries only about ' + f'{RED_CAP.closed_units_carried.sum():.0f}' + ' closed units at their median standing biomass, against ' + f'{RED_CAP.compared_sites.sum():.0f}' + ' compared sites there. The base case therefore gives no site cut capacity (share of K = ' + f'{val("red_area_cut_capacity_share"):g}' + '; every strategy pays the full licence charge), and the red-area scenario reprices the compared cycles in PO3–PO5 with the full K (run_red_area.py).')
eq(sub('C','lic,τ'),' = ',par(sub('B','τ'),' − ',sub('B','prot,τ')),' a',par(sub('P','MTB'),'r'),' ;   ',sub('B','prot,τ'),' = ',sub('B','cl,τ'),frac('φ','1 − φ'))
p('Comparison metrics', 'Heading2')
p('C_τ is the sum of the cost categories smolts, feed, treatments, harvest, other operating (incl. insurance), labour, infrastructure capital, infrastructure operation (maintenance and energy), licence, well-boat and lice prevention. The levelised production cost is price-free and equals the break-even price of a repeating cycle; its categories sum to the total. The equivalent annual value converts one cycle’s NPV at price π to an annual amount over the occupancy, so strategies with different cycle lengths compare:')
eq('LCOP = ',frac(sumop('∑','τ','',seq(sub('C','τ'),sub('v','τ'))),sumop('∑','τ','',seq('Y',sub('Q','τ'),sub('v','τ')))),' ;   NPV',par('π'),' = ',sumop('∑','τ','',seq(par(seq('πY',sub('Q','τ'),' − ',sub('C','τ'))),sub('v','τ'))),' ;   EAV',par('π'),' = NPV',par('π'),frac('r',seq('1 − ',sup(par('1 + r'),seq('−',sub('T','occ'),'/52')))))
p(f'Price scenarios π = {", ".join(f"{x:g}" for x in val("price_scenarios_nok_per_kg_round"))} NOK/kg round weight are scenarios, not forecasts; for reference, the realised price in the profitability survey 2021–25 was 57.4–73.5 NOK/kg round in 2025 NOK (mean 66.8) [23]. Each run also reports MTB productivity, live tonnes harvested per tonne-year of standing biomass. A strategy that does not harvest has no LCOP or EAV.')
p(f'Benchmark. Because costs are per kg round weight in 2025 NOK, the conventional strategy can be checked item by item against the profitability survey 2025 [23]. Over the compared cycles in the current run outputs, the median conventional cycle gives approximately: smolts {BENCHMARK["smolts"]:.1f} NOK/kg round (survey 6.63), labour {BENCHMARK["labour"]:.1f} (3.01), feed about {BENCHMARK["feed"]:.0f} (25.23) and a total without the licence opportunity cost of about {BENCHMARK["total"]:.0f} (61.79). Feed is higher because it covers the growth of fish that later die and because FCR 1.25 on live gain is 1.33 per kg round, against the survey’s economic feed factor of 1.31. These figures are approximate; the exact values are those of the run outputs. The check is a plausibility check of the cost level, not a calibration.')
p('Economic parameters', 'Heading2')
p('Values are read from config/economics/*.json at build time; each value’s source is recorded there [23]. Status: data = official statistics or own site data; literature = published analysis; assumption = documented modelling choice approved by the user; scenario = not a claim about reality.')
def _fmt(x):
    if isinstance(x, list): return ', '.join(_fmt(y) for y in x)
    if isinstance(x, str): return x
    if isinstance(x, float) and x < 1: return f'{x:g}'
    return f'{x:,.0f}' if isinstance(x, (int, float)) and x >= 1000 else f'{x:g}'
rows = []
for name, prm in params.items():
    rows.append((name.replace('_', ' '), _fmt(prm.value) if prm.status != 'missing' else '—', prm.unit, prm.status))
table(['Parameter', 'Value', 'Unit', 'Status'], rows, [3600, 1500, 3300, 1200])

# ---------------------------------------------------------------- 10 sensitivity and break-even
page('10. Sensitivity analysis and break-even sweep')
p('10.1 Sensitivity cases, prices and switching values', 'Heading2')
p('config/economics/sensitivity.json holds the two main assumptions of the thesis (the cases: the removal exponent at a low and a high value, and the closed-unit mortality) and the factors: the real discount rate at 4% and 10% and every cost at plus and minus 20% (feed, licence capacity, the closed unit’s investment and maintenance, the submergence extra investment and the open-net cage and site investment), a modelling choice. Each is evaluated one at a time by run_assumption_sensitivity.py, on the reported treatments (historical replay) and on the synthetic schedules of the break-even sweep (Section 10.2), so that every case gives each alternative’s LCOP gap to conventional and its break-even burden. An economic case reprices the base biology with parameter overrides; a price factor scales the parameters matching its name patterns by one multiplier k = level value / base value of its reference parameter (a pattern that matches nothing raises an error). A biological case changes a strategy setting and reruns only the strategies it concerns; the others, conventional included, keep their base result. Site values are formed as in the base case: the mean gap over a site’s cycles and the median break-even burden over its uncensored cycles. run_sensitivity.py reprices the price-factor levels for the strategy accounts and computes the switching values of the investment factors.')
table(['Case', 'Assumption', 'Change', 'Base', 'Sensitivity value'],
      [(c['label'], c.get('assumption') or '—',
        '; '.join(f'{k} = {_fmt(v)}' for k, v in (c.get('economic', {}).get('set') or c.get('biology')).items()),
        c['base'], c.get('alternative') or c['label'].split(': ')[-1]) for c in SENSITIVITY_CASES],
      [2200, 900, 2900, 1700, 1900])
def level_text(f, level):
    if level not in f:
        return '—'
    lv = f[level]
    k = lv.get('multiplier', None)
    text = f'× {k:g}' if k is not None else f'{_fmt(lv["value"])} (× {lv["value"] / val(f["reference"]):.2f})'
    if lv.get('set'):
        text += '; ' + '; '.join(f'{n} = {_fmt(v)}' for n, v in lv['set'].items())
    return text
table(['Factor', 'Parameters scaled', 'Low', 'High'],
      [(f['label'], ', '.join(f['parameters']), level_text(f, 'low'), level_text(f, 'high'))
       for f in sensitivity['factors'] if 'low' in f or 'high' in f],
      [2200, 3200, 2100, 2100])
p('Switching value, for ' + ' and '.join(f['label'].lower() for f in sensitivity['factors'] if 'switching' in f) + '. With all else at the base, the gap Δ(k) = LCOP_alt(k) − LCOP_conv(k) is linear in the investment multiplier k, so the switching multiplier is solved exactly from the base and from k = 2; it is reported as unreachable (never) if Δ does not depend on k or the solution is negative. At site level it is solved from the site’s mean gap and mean slope over its cycles (exact, as a mean of linear functions).')
eq(sub('Δ','alt'),'(k) = ',sub('Δ','alt'),'(1) + ',sub('s','alt'),'(k − 1) ;   ',sup('k','*'),' = 1 − ',frac(seq(sub('Δ','alt'),'(1)'),sub('s','alt')),' ;   ',sub('s','alt'),' = ',sub('Δ','alt'),'(2) − ',sub('Δ','alt'),'(1)')
p('Investment × treatment burden. The semi-closed investment and the costs proportional to it (capital charge and maintenance) enter linearly, with present value PV_inv = s_alt · PV_kg in the base. Combined with the break-even sweep (Section 10.2), LCOP_alt(n, m) = LCOP_alt(n) + (m − 1) PV_inv / PV_kg(n) for burden n and investment multiplier m. PV_inv does not depend on n: the semi-closed unit keeps no treatments, so its biology and occupancy are the same in every run of the sweep (checked: the semi-closed LCOP at n = 0 equals the base LCOP in every cycle).')
p('10.2 Break-even treatment burden', 'Heading2')
p(f'run_breakeven.py replaces each cycle’s reported treatments by a synthetic schedule and finds the burden at which an alternative costs the same as conventional production. For n = {BURDENS.start}, {BURDENS.start + BURDENS.step}, …, {BURDENS.stop - 1} treatment weeks per year, k_n weeks of the conventional run without treatments (T_w weeks long) receive one national-average treatment each (Section 4.3). The weeks are those with the highest 1–15 m copepodid density among all weeks of the conventional run at n = 0, extension weeks included: the modelled fish are at the site in those weeks, and the rule that extension weeks carry no treatments concerns only the historical replay, where no records exist for them. Everything else is site-specific, and the strategies apply their usual rules: submerged keeps a share s of the scheduled weeks and, of the removed ones, a share f as a freshwater treatment (s + (1 − s)f in expectation); semi-closed keeps none; the split moves to a scheduled week within its window. The run with n = 0 has no treatments at all.')
p('Treatments slow growth, so the conventional cycle gets longer as n rises while the scheduled weeks stay at k_n; the burden is therefore measured as the treatment weeks per year with fish that the conventional cohort actually receives, r_n, the measure of Chapter 5 and of the sites’ reported burden (median r_n in the current run outputs is ' + f'{median(SWEEP_RATE[10]):.1f} at n = 10 and {median(SWEEP_RATE[SWEEP_TOP]):.1f} at n = {SWEEP_TOP}' + '). The same r_n is the burden axis for every strategy at that level.')
eq(sub('k','n'),' = round',par(frac(seq('n ',sub('T','w')),'52')),' ;   ',sub('r','n'),' = 52 ',frac(sub('K','conv,n'),sub('F','conv,n')),' ;   ',sub('Δ','n'),' = ',sub('LCOP','alt,n'),' − ',sub('LCOP','conv,n'),' ;   ',sup('r','*'),' = ',sub('r','i−1'),' + ',par(sub('r','i'),' − ',sub('r','i−1')),frac(sub('Δ','i−1'),seq(sub('Δ','i−1'),' − ',sub('Δ','i'))))
p('K_conv,n is the number of treatment weeks and F_conv,n the number of weeks with fish in the conventional run at level n. r* is the first crossing of zero, interpolated linearly between grid points; it is 0 if the alternative is already cheaper without treatments, and there is none if it never becomes cheaper within the sweep, which reaches ' + f'{min(SWEEP_RATE[SWEEP_TOP]):.0f}–{max(SWEEP_RATE[SWEEP_TOP]):.0f}' + ' treatment weeks per year. The search stops at the first level where the alternative or conventional no longer reaches harvest within the input; a cycle without a crossing before that level is censored there and left out of the distribution of r*, rather than counted as none. A site’s break-even burden is the median over its uncensored cycles.')
p('10.3 Check of the pre-2024 averages', 'Heading2')
p('run_averages_check.py tests the fill-in of Section 4.3. For every compared cycle stocked from 2024 it runs all strategies twice: with the records as reported, and with the same records in the pre-2024 format (thermal, mechanical, freshwater and “annen behandling” rewritten as “ikke-medikamentell”, cage counts dropped). If the averages are adequate, costs and cycle lengths should be close. Output: results/simulation/runs/averages_check.csv and averages_check_summary.csv.')

# ---------------------------------------------------------------- 11 assumptions and limitations
page('11. Main assumptions and limitations')
for text in [
    'Treatment history is exogenous. The model has no lice population, no treatment trigger and no efficacy or resistance; alternative technologies change the history only by removing reported treatment records by fixed rules (Section 8).',
    f'Before 2024 the method of non-medicinal treatments and the cage count of partial treatments are filled with 2024–25 averages (coverage {c.partial_site_coverage:.3f}); the same coverage is used for partial records without a count after 2024. Coverage is a share of the site’s positions and is applied to the modelled cohort as if it were representative of the site. At sites without a NYTEK certificate the positions are estimated from MTB (median error about 25% at NYTEK sites), and MTB is today’s register value applied to past cycles.',
    'Same-week records are combined by the maximum rule, which may understate repeated handling.',
    'Splitting and transfer add no mortality; only fasting and the well-boat cost. This favours the strategies that move fish.',
    'Freshwater records are never removed in the submerged cage but always removed in the semi-closed unit. The submerged exposure rests on the lice model to 19 m and on the exponent β.',
    'Oxygen is not modelled and added oxygen is not costed; air supply for the submerged cage and feed-barge energy are not costed. The semi-closed unit is priced at a supplier budget price assumed to include mooring and the inner net.',
    'Background mortality is constant per week; real mortality varies with age and season. Semi-closed mortality (2% over 78 weeks) is an assumption.',
    'The growth formula is Skretting’s own model, received without a stated range of validity; growth is held at the temperature limits outside 1–20 °C. FCR is shared and provisional.',
    f'Extension weeks past observed fallowing (up to {MAX_EXTENSION}; cycles used only if conventional harvests within {PLAUSIBLE_EXTENSION}) are treatment-free in the historical replay; the synthetic break-even schedules may place treatments in them (Section 10.2). The site biomass check uses Naveide’s MTB for every site.',
    'Economics assumes identical repeating cycles, one discount rate, one yield and price for all strategies and no quality difference; the nursery’s idle time is assumed to serve other cohorts; a cohort carries two thirds of a site’s shared costs.',
]: p(text)

# ---------------------------------------------------------------- 12 implementation map and references
page('12. Implementation map and references')
table(['Part', 'Repository source'], [
    ('Site inputs, cycle selection, treatment averages', 'build_site_inputs.py → data/sites/site_weeks.csv, cycles.csv, treatment_averages.json; fetch_preventlice.py → data/PreventLice/'),
    ('Shared parameters', 'src/aquaculture_model/config.py (ModelConfig)'),
    ('Site records, cycle detection', 'src/aquaculture_model/io.py, cycles.py'),
    ('Growth formula, fasting, growth loss after treatment', 'src/aquaculture_model/growth.py (daily_growth_percent, potential_gain, growth_retention)'),
    ('Treatment methods, coverage, weekly aggregation, record editing', 'src/aquaculture_model/treatments.py (METHODS, treatment_events, weekly_treatments, clear_treatments, keep_records)'),
    ('Background and treatment mortality', 'src/aquaculture_model/mortality.py'),
    ('Cohort engine: growth, deaths, split, capacity, harvest', 'src/aquaculture_model/cohort.py (run_cohort, summarise, split_week, check_stocking, CROWDING)'),
    ('Strategy settings and depth temperature', 'src/production_strategies/base.py, conventional.py; config/scenarios/strategies.json'),
    ('Submerged and semi-closed treatment rules', 'src/production_strategies/submerged.py, semi_closed.py'),
    ('Staged transfer', 'src/production_strategies/staged.py; config/scenarios/staged.json'),
    ('Cycle loop, run horizon, comparison table', 'src/scenarios/runner.py, cycle_report.py'),
    ('Biology → economics interface', 'src/scenarios/economic_input.py'),
    ('Ledger, annuities, metrics', 'src/economics/cashflows.py, metrics.py, parameters.py; config/economics/shared.json, technologies.json, production_areas.json'),
    ('Sensitivity cases, price factors, switching values', 'src/economics/sensitivity.py; config/economics/sensitivity.json; run_assumption_sensitivity.py, run_sensitivity.py, run_results.py → results/simulation/; src/results/sensitivity.py'),
    ('Detailed cost components (strategy accounts)', 'src/economics/components.py'),
    ('All cycles; shared run functions', 'run_all.py (simulate, costs, complete_cycles, EXAMPLE_CYCLE, EXAMPLE_CYCLES) → results/simulation/runs/'),
    ('Break-even sweep', 'run_breakeven.py → results/simulation/runs/'),
    ('Pre-2024 averages check', 'run_averages_check.py → results/simulation/runs/'),
    ('Site-level results, tables and figures', 'run_results.py; src/results/ (sites.py, decisions.py, tables.py, figures.py, context.py, style.py, report.py) → results/simulation/'),
    ('Gallery of cycle figures (inspection only)', 'run_examples.py → results/simulation/examples/'),
    ('Background figure (Chapter 2), planned fallow', 'run_background_figures.py → results/background/; fetch_mattilsynet_driftsplaner.py → data/mattilsynet/'),
    ('This document', 'docs/build_supervisor_model.py'),
], [3400, 6200])
p('References', 'Heading2')
for ref in [
    '[1] BarentsWatch fish-health API: weekly lice reports and treatment records 2019–2025; NYTEK installation certificates (production-unit positions). Raw copies in stage1/data/raw.',
    '[2] Walde, C.S., Bang Jensen, B., Stormoen, M., Asche, F., Misund, B. & Pettersen, J.M. (2023). Prev. Vet. Med. 221:106062, Table 2. doi:10.1016/j.prevetmed.2023.106062.',
    '[3] Oliveira, V.H.S. et al. (2021). Factors associated with baseline mortality in Norwegian Atlantic salmon farming. Scientific Reports 11:14702, Table 1.',
    '[4] Albretsen, J., Sandvik, A.D., Barrett, L.T. & Oldham, T. (2023). PreventLice environmental and lice-larvae dataset. Zenodo. doi:10.5281/zenodo.7587506.',
    '[5] Myksvoll, M.S. et al. (2018). Evaluation of a national operational salmon lice monitoring system. PLoS ONE 13:e0201338. doi:10.1371/journal.pone.0201338.',
    '[6] Skretting (2026), growth model (specific growth rate per day by weight and temperature), confidential; meeting with Marat Kashafutdinov, Skretting, 7 December 2026.',
    '[7] Brønnbåtveilederen, section 3.6 (fasting before handling); Sjømat Norge (2020), Tiltaksveileder, section 6.5 (50 degree-days before slaughter).',
    '[8] Fiskeridirektoratet, biomass statistics per county (biostat-total-flk), harvested kg and fish of salmon 2021–2025; own calculation.',
    '[9] Fiskeridirektoratet case 17/11183 and Mattilsynet: dispensation for Aquatraz G1–G4 (one cycle per unit, at most 400,000 fish and 45 kg/m³); Aquatraz G3 report p. 9.',
    '[10] Seafarming Systems. Aquatraz semi-closed fish cage, C2 specification and budget price: https://seafarmingsystems.com/en/aquatraz-semi-closed-fish-cage/',
    '[11] Sandstad et al. (2022). Aquatrazprosjektet – sluttrapport.',
    '[12] Akvakulturdriftsforskriften (FOR-2008-06-17-822) §§ 4 nr. 8, 40, 47–48b, 47a.',
    '[13] Mattilsynet, open aquaculture API, active driftsplaner, retrieved 6 October 2026; Mattilsynet (2020), Retningslinje for saksbehandling av søknader om kortere brakklegging, p. 3; Lerøy Vest, Tubmerd green-licence reports 2018 and 2020.',
    '[14] Mowi (2024). Integrated Annual Report 2023, Note 8 (WACC); Finansdepartementet (2021), Rundskriv R-109/2021 (4%).',
    '[15] Nærings- og fiskeridepartementet (10 September 2026), fixed price for capacity growth 2026; (19 June 2026), traffic-light colours 2026; produksjonsområdeforskriften (FOR-2017-01-16-61) §§ 9, 12–15.',
    '[16] Oppedal, F. et al. (2017). Snorkel technology to reduce sea lice infestations. Pest Management Science 73:1935–1943. doi:10.1002/ps.4560.',
    '[17] Sandvik, A.D. et al. (2020). Prediction of the salmon lice infestation pressure in a Norwegian fjord. ICES J. Mar. Sci. 77:746–756. doi:10.1093/icesjms/fsz256.',
    '[18] Aldrin, M. et al. (2013). PLoS ONE 8:e64039; Aldrin, M. et al. (2017). Ecological Modelling 359:333–348.',
    '[19] Oldham, T. et al. (2022). Combined effects of lice-preventive measures in a commercial production cycle. Aquaculture 563:738902.',
    '[20] Atlantis Subsea Farming AS (2021), final report, development licences; Barrett, L.T. et al. (2020), Rev. Aquacult. 12:2527–2543; Sievers, M. et al. (2018), Aquacult. Environ. Interact. 10:501–510; Warren-Myers, F. et al. (2022), Aquaculture 548:737570.',
    '[21] Coates, A., Johnsen, I.A., Dempster, T. & Phillips, B.L. (2021). Evolutionary Applications 14:2025–2038. doi:10.1111/eva.13255.',
    '[22] Nilsen, A. et al. (2017). Aquaculture 466:41–50. doi:10.1016/j.aquaculture.2016.09.009.',
    '[23] Economic sources (Fiskeridirektoratet, Lønnsomhetsundersøkelse for produksjon av laks og regnbueørret 2025, publ. 29.10.2026, and earlier years; key figures; Bjørndal & Tusvik 2018, SNF 07/18; Iversen et al. 2017, Nofima 24/2017; NS 9417:2023; SSB CPI 03014 and 09364): full strings per value in config/economics/*.json.',
    '[24] Fiskeridirektoratet, Akvakulturregisteret: site capacity (MTB) per site, stage1/data/raw/akvakulturregisteret.geojson.',
    '[25] Hamre, L.A., Bui, S., Oppedal, F., Skern-Mauritzen, R. & Dalvin, S. (2019). Development of the salmon louse Lepeophtheirus salmonis parasitic stages in temperatures ranging from 3 to 24 °C. Aquaculture Environment Interactions 11:429–443, Tables 2–3. doi:10.3354/aei00320.',
    '[26] Stien, A., Bjørn, P.A., Heuch, P.A. & Elston, D.A. (2005). Population dynamics of salmon lice Lepeophtheirus salmonis on Atlantic salmon and sea trout. Marine Ecology Progress Series 290:263–275, Table 3.',
    '[27] Ytrestøyl, T. et al. (2023). The smolt are larger now than previously, but are they stronger? Nofima, 15 June 2023; FHF project Surveying the knowledge: the production of large salmon smolt. https://nofima.com/results/the-smolt-are-larger-now-than-previously-but-are-they-stronger/',
]: p(ref, 'Reference')

# ---------------------------------------------------------------- write the package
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

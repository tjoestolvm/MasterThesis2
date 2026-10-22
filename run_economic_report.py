"""Interactive report of the EAV-optimal harvest and transfer rules (no model is re-run here).

Reads outputs/optimisation/<site>/cycle_<N>/report_data.json and monte_carlo.json
(written by run_optimisation.py) and writes one self-contained page,
outputs/economics/economic_report.html, with filters for location (site and cycle) and
salmon price, a slider per cost factor including capex per technology (within the Monte
Carlo bounds), the economic life of every investment component and the discount rate.
The page rebuilds each rule's ledger from its economic skeleton. For the chosen settings
it shows, per strategy, the rule with the highest EAV, the
EAV landscape over all rules, the weekly biology, costs, lice treatments, FCR and phase
times of the optimal rule, and the Monte Carlo distribution of EAV.
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from economics.cashflows import CATEGORIES
from economics import skeleton
from economics.skeleton import FACTORS
from economics.parameters import load_parameters, value
from aquaculture_model import ModelConfig
from optimisation.cost_uncertainty import check_settings
from optimisation import treatment_plan
from optimisation.policy_grid import PARAMETER_FILES, build_context, load_settings

RUNS = ROOT / "outputs/optimisation"
OUT = ROOT / "outputs/economics/economic_report.html"
TEMPLATE = ROOT / "src/economics/report_template.html"

# scenario_id: (Norwegian label, colour, dashed); table and drawing order is the dict order.
STRATEGIES = {
    "conventional_matched": ("Åpen merd", "#2b2b29", False),
    "submerged": ("Nedsenkbar merd", "#2a78d6", False),
    "semi_closed": ("Semi-lukket", "#1baf7a", False),
    "semi_closed_to_open": ("Semi-lukket → åpen", "#eb6834", True),
    "semi_closed_to_submerged": ("Semi-lukket → nedsenkbar", "#8b5cf6", True),
}
COST_LABELS = {
    "smolts": "Smolt", "feed": "Fôr", "treatments": "Lusebehandling", "harvest": "Slakt og frakt",
    "other_operating": "Annen drift og forsikring", "labour": "Lønn",
    "infrastructure_capital": "Kapitalkostnad (annuitet)",
    "infrastructure_operation": "Vedlikehold og energi", "licence": "Lisens (MTB)",
    "transfer": "Overføring (fase 1 → 2)",
}
assert set(COST_LABELS) == set(CATEGORIES)
# Technology per stage, for how each strategy's treatment schedule is derived.
TECHNOLOGY = {"conventional_matched": ["conventional"], "submerged": ["submerged"], "semi_closed": ["semi_closed"],
              "semi_closed_to_open": ["semi_closed", "conventional"],
              "semi_closed_to_submerged": ["semi_closed", "submerged"]}
# Treatment categories of the biology (aquaculture_model.treatments): label, colour,
# description, and the ModelConfig suffix of its fasting days / post-treatment TGC loss
# and of its excess daily mortality (None: not applied).
TREATMENT_TYPES = {
    "mechanical": ("Mekanisk", "#d97706", "Lusa spyles eller børstes av fisken mens den pumpes gjennom en avluser "
                   "(for eksempel Hydrolicer eller FLS).", "mechanical", "mechanical"),
    "thermal": ("Termisk", "#dc2626", "Fisken pumpes gjennom lunkent vann (ca. 28–34 °C) i under ett minutt "
                "(for eksempel Thermolicer eller Optilicer).", "thermal", "thermal"),
    "freshwater": ("Ferskvann", "#0891b2", "Fisken holdes i ferskvann i noen timer, i brønnbåt eller presenning.",
                   "freshwater", "freshwater"),
    "hydrogen_peroxide": ("Hydrogenperoksid (bad)", "#7c3aed", "Badebehandling med hydrogenperoksid i brønnbåt "
                          "eller presenning.", "bath", "hydrogen_peroxide"),
    "medicinal": ("Legemiddel (bad)", "#db2777", "Badebehandling med legemiddel (azametifos, cypermetrin, "
                  "deltametrin eller imidakloprid).", "bath", "medicinal"),
    "feed": ("Fôrbehandling", "#ca8a04", "Legemiddel i fôret (for eksempel emamektinbenzoat) i om lag en uke, "
             "uten trenging eller håndtering: ingen fasting, ingen redusert vekst og ingen ekstra dødelighet.", "feed", "feed"),
    "unresolved": ("Uavklart", "#6b7280", "Rapportert behandling der metoden eller midlet ikke kan bestemmes "
                   "entydig. Regnes som mekanisk (fra 20.10.2026), så typen vises ikke lenger.", "bath", None),
}


FACTOR_LABELS = {
    "feed": "Fôr", "smolts": "Smolt", "treatments": "Lusebehandling", "harvest": "Slakt og frakt",
    "other_operating": "Annen drift og forsikring", "labour": "Lønn",
    "capex_conventional": "Capex åpen merd", "capex_submerged": "Capex nedsenkbar merd",
    "capex_semi_closed": "Capex semi-lukket enhet", "capex_site": "Capex lokalitet",
    "maintenance_energy": "Vedlikehold og energi", "licence": "Lisens (MTB)", "transfer": "Overføring (fase 1 → 2)",
}
assert set(FACTOR_LABELS) == set(FACTORS)
# Investment components (economics.skeleton.basis item ids): label and which plants use them.
ITEM_LABELS = {
    "site.feed_barge": ("Fôrflåte", "alle lokaliteter"), "site.workboat": ("Arbeidsbåt", "alle lokaliteter"),
    "conventional.ring_and_mooring": ("Ring og fortøyning", "åpen og nedsenkbar merd"),
    "conventional.net": ("Not", "åpen og nedsenkbar merd"),
    "conventional.equipment": ("Utstyr", "åpen og nedsenkbar merd"),
    "submerged.submergence_extra": ("Nedsenkingsutstyr", "nedsenkbar merd"),
    "semi_closed.cage": ("Semi-lukket enhet med fortøyning", "semi-lukket"),
}
LIFE_OPTIONS = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30]
RATE_OPTIONS = [0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10, 0.11, 0.12]


def cost_basis(params, econ):
    """Base unit costs behind each cost factor, shown under its slider. Each line is
    {value, decimals, unit}; the page multiplies the value by the slider."""
    v = lambda k: value(params, k)
    line = lambda x, d, unit: dict(value=x, decimals=d, unit=unit)
    items = econ["items"]
    per_cage = lambda tech: sum(items[i]["investment"] for i in econ["tech_items"][tech]) / 1e6
    share = lambda key: 100 * econ["maintenance_share"][key]
    return {
        "feed": [line(v("feed_price_nok_per_kg"), 2, "kr per kg fôr")],
        "smolts": [line(v("smolt_price_nok_per_fish"), 2, "kr per smolt (150 g)")],
        "treatments": [line(v("treatment_cost_nok_per_cage_treatment"), 0, "kr per behandlet merd og uke")],
        "harvest": [line(v("harvest_cost_nok_per_kg_gutted"), 2, "kr per kg sløyd")],
        "other_operating": [line(v("other_operating_cost_nok_per_kg_gutted"), 2, "kr per kg sløyd, annen drift"),
                            line(v("insurance_nok_per_kg_gutted"), 2, "kr per kg sløyd, forsikring")],
        "labour": [line(v("labour_cost_nok_per_fte"), 0,
                        f"kr per årsverk, {v('site_fte'):g} årsverk per lokalitet "
                        f"(+{v('semi_closed.extra_fte_per_site'):g} med semi-lukket)")],
        "capex_conventional": [line(per_cage("conventional"), 2, "mill. kr investering per åpen merd")],
        "capex_submerged": [line(per_cage("submerged"), 2, "mill. kr investering per nedsenkbar merd")],
        "capex_semi_closed": [line(per_cage("semi_closed"), 1, "mill. kr investering per semi-lukket enhet")],
        "capex_site": [line(sum(items[i]["investment"] for i in econ["site_items"]) / 1e6, 1,
                            "mill. kr investering per lokalitet (fôrflåte og arbeidsbåt)")],
        "maintenance_energy": [
            line(share("conventional"), 1, "% av investeringen per år i vedlikehold, åpen og nedsenkbar merd"),
            line(share("semi_closed"), 1, "% for semi-lukket enhet"),
            line(v("electricity_price_nok_per_kwh"), 2, "kr per kWh strøm")],
        "licence": [line(v("mtb_price_nok_per_tonne"), 0, "kr per tonn MTB (kostnad = pris × rente per år)")],
        "transfer": [line(v("transfer_cost_nok_per_transfer"), 0, "kr per overføring (brønnbåt, fase 1 → 2)")],
    }


def treatment_meta(params):
    from aquaculture_model.growth import recovery_rate_factor
    cfg = ModelConfig()
    out = []
    for tid, (label, color, text, effect, mortality) in TREATMENT_TYPES.items():
        days = getattr(cfg, f"fasting_days_{effect}")
        delta = getattr(cfg, f"delta_tgc_{effect}")
        loss = (None if mortality is None else
                1 - math.exp(-cfg.treatment_mortality_days * getattr(cfg, f"mortality_daily_{mortality}")))
        out.append(dict(id=tid, label=label, color=color, text=text, fasting_days=days, delta_tgc=delta,
                        growth_loss=1 - recovery_rate_factor(delta, cfg),
                        mortality_share=loss, mortality_days=cfg.treatment_mortality_days))
    return dict(types=out, cost_per_cage=value(params, "treatment_cost_nok_per_cage_treatment"))


def add_schedules(run):
    """Every input week's treatments per strategy (and stage), for the editable grid."""
    plan = (dict(site=run["site"], cycle=run["cycle"], name=run["scenario"], changes=run["treatment_plan"])
            if run.get("scenario") else None)
    ctx = build_context(ROOT, run["site"], run["cycle"], plan)
    run["schedules"] = treatment_plan.schedules(ctx["prepared"], ctx["staged"], ctx["cfg"])
    first = next(iter(ctx["prepared"].values()))[0]
    first = first[0] if isinstance(first, tuple) else first
    run["input_weeks"] = len(first)
    run["observed_weeks"] = int((~first["beyond_observed_fallow"].astype(bool)).sum())
    run.setdefault("scenario", None)
    run.setdefault("treatment_plan", [])


def collect():
    runs, skipped = [], []
    sites = json.loads((ROOT / "config/sites.json").read_text(encoding="utf-8"))
    for site in sites:
        # cycle_<N> (observed treatments) first, then cycle_<N>_<plan> (user treatment plans).
        order = lambda p: (int(p.name.split("_")[1]), "_".join(p.name.split("_")[2:]))
        for folder in sorted((RUNS / site).glob("cycle_*"), key=order):
            manifest = folder / "run_manifest.json"
            data = folder / "report_data.json"
            if not (manifest.is_file() and data.is_file()):
                skipped.append(f"{site}/{folder.name}: no optimisation output")
                continue
            if json.loads(manifest.read_text(encoding="utf-8")).get("status") != "complete":
                skipped.append(f"{site}/{folder.name}: optimisation not complete")
                continue
            run = json.loads(data.read_text(encoding="utf-8"))
            mc = folder / "monte_carlo.json"
            run["monte_carlo"] = json.loads(mc.read_text(encoding="utf-8")) if mc.is_file() else None
            add_schedules(run)
            runs.append(run)
    return runs, skipped


def main():
    runs, skipped = collect()
    if not runs:
        raise SystemExit("No completed optimisation runs; run run_optimisation.py first")
    meta = build_meta()
    payload = json.dumps(dict(runs=runs, meta=meta), ensure_ascii=False, separators=(",", ":"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload.replace("</", "<\\/"))
    OUT.write_text(html, encoding="utf-8")
    for r in runs:
        print(f"{r['name']}, syklus {r['cycle']}: {len(r['grid'])} regler")
    for s in skipped:
        print("Skipped", s)
    print(f"Report: {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


def build_meta():
    """Labels, colours, cost structure and treatment types shared by the report pages."""
    params = load_parameters(*(ROOT / f for f in PARAMETER_FILES))
    low, high = check_settings(load_settings(ROOT)["cost_uncertainty"])
    econ = skeleton.basis(params)
    assert set(ITEM_LABELS) == set(econ["items"]), "label every investment component"
    for i, (label, used) in ITEM_LABELS.items():
        econ["items"][i].update(label=label, used_by=used)
    meta = dict(strategies=[dict(id=k, label=v[0], color=v[1], dashed=v[2], technology=TECHNOLOGY[k])
                            for k, v in STRATEGIES.items()],
                categories=list(CATEGORIES), cost_labels=COST_LABELS, cost_range=[low, high],
                factors=list(FACTORS), factor_labels=FACTOR_LABELS, cost_basis=cost_basis(params, econ),
                groups={g: dict(category=c, factors=list(f)) for g, (c, f) in skeleton.GROUPS.items()},
                econ=econ, life_options=sorted(set(LIFE_OPTIONS) | {i["life"] for i in econ["items"].values()}),
                rate_options=sorted(set(RATE_OPTIONS) | {econ["r"]}),
                treatments=treatment_meta(params), plan_types=list(treatment_plan.TYPES),
                partial_coverage=ModelConfig().partial_site_coverage,
                yield_factor=value(params, "live_to_gutted_yield"),
                generated=pd.Timestamp.now().strftime("%d.%m.%Y %H:%M"))
    return meta


if __name__ == "__main__":
    main()

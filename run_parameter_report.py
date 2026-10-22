"""Overview of every cost and model parameter the analysis uses, read straight from the
configuration (so it never goes out of date):

    python run_parameter_report.py      -> outputs/economics/parameter_report.html

Sections: shared economics, infrastructure per technology (with the annual capital charge),
sites, biology (growth, feed, mortality, treatments), strategies, and the optimisation
settings (rule grid, prices, Monte Carlo, sensitivity cases).
"""
from dataclasses import fields, replace
from datetime import datetime
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from aquaculture_model.config import ModelConfig
from aquaculture_model.growth import recovery_rate_factor
from economics.pages import esc, page

OUT = ROOT / "outputs/economics/parameter_report.html"
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8-sig"))


def nb(x, d=0):
    """Norwegian number format."""
    if isinstance(x, bool):
        return "ja" if x else "nei"
    if isinstance(x, (int, float)):
        s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
        return s
    return esc(x)


def chip(status):
    names = {"data": "data", "literature": "litteratur", "assumption": "antakelse"}
    return f'<span class="chip {esc(status)}">{names.get(status, esc(status))}</span>' if status else ""


def table(head, rows, num_cols=()):
    h = "".join(f'<th class="{"num" if i in num_cols else ""}">{esc(c)}</th>' for i, c in enumerate(head))
    body = []
    for r in rows:
        if isinstance(r, str):
            body.append(f'<tr class="grp"><td colspan="{len(head)}">{esc(r)}</td></tr>')
            continue
        body.append("<tr>" + "".join(
            f'<td class="{"num" if i in num_cols else ("src" if head[i] == "Kilde" else "")}">{c}</td>' for i, c in enumerate(r)) + "</tr>")
    return f'<div class="table-wrap"><table><thead><tr>{h}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def card(anchor, title, note, inner):
    return f'<section class="card" id="{anchor}"><h2>{esc(title)}</h2><p class="note">{note}</p>{inner}</section>'


def annuity(r, n):
    return 1 / n if r == 0 else r / (1 - (1 + r) ** -n)


def main():
    shared = load("config/economics/shared.json")
    tech = load("config/economics/technologies.json")
    site_econ = load("config/economics/sites.json")["sites"]
    sites = load("config/sites.json")
    opt = load("config/optimisation.json")
    sens = load("config/economics/sensitivity.json")
    scen = {s["scenario_id"]: s for s in load("config/scenarios/naveide.json")}
    staged = {sid: load(f"config/scenarios/{sid}.json") for sid in ("semi_closed_to_open", "semi_closed_to_submerged")}
    r = shared["discount_rate_real_annual"]["value"]
    sections = []

    # 1. Shared economics -------------------------------------------------------
    labels = {
        "discount_rate_real_annual": ("Diskonteringsrente (real, per år)", lambda v: f"{nb(100 * v, 1)} %"),
        "live_to_gutted_yield": ("Sløyd vekt per kg levende vekt", lambda v: f"{nb(v, 3)} kg/kg"),
        "price_scenarios_nok_per_kg_gutted": ("Prisscenarioer i eldre rapporter", lambda v: ", ".join(nb(x) for x in v) + " kr/kg sløyd"),
        "feed_price_nok_per_kg": ("Fôrpris", lambda v: f"{nb(v, 2)} kr/kg fôr"),
        "transfer_cost_nok_per_transfer": ("Overføring fra semi-lukket til fase 2", lambda v: f"{nb(v)} kr per overføring"),
        "smolt_price_nok_per_fish": ("Smolt (150 g)", lambda v: f"{nb(v, 2)} kr per fisk"),
        "harvest_cost_nok_per_kg_gutted": ("Slakt og frakt", lambda v: f"{nb(v, 2)} kr/kg sløyd"),
        "insurance_nok_per_kg_gutted": ("Forsikring", lambda v: f"{nb(v, 2)} kr/kg sløyd"),
        "other_operating_cost_nok_per_kg_gutted": ("Annen drift", lambda v: f"{nb(v, 2)} kr/kg sløyd"),
        "treatment_cost_nok_per_cage_treatment": ("Lusebehandling", lambda v: f"{nb(v)} kr per behandlet merd per behandlingsuke"),
        "site_fte": ("Årsverk per lokalitet", lambda v: f"{nb(v)} årsverk"),
        "labour_cost_nok_per_fte": ("Lønnskostnad per årsverk", lambda v: f"{nb(v)} kr per år"),
        "electricity_price_nok_per_kwh": ("Strøm", lambda v: f"{nb(v, 2)} kr/kWh"),
        "mtb_price_nok_per_tonne": ("Lisens (MTB): pris per tonn", lambda v: f"{nb(v)} kr/tonn" + (" (ikke med i denne versjonen)" if v == 0 else f" × {nb(100 * r, 1)} % = {nb(v * r)} kr per tonn per år")),
    }
    rows = []
    for k, p in shared.items():
        if k.startswith("_") or not isinstance(p, dict):
            continue
        lab, fmt = labels.get(k, (k, lambda v: nb(v)))
        rows.append([esc(lab), fmt(p["value"]), chip(p.get("status")), esc(p.get("source", ""))])
    sections.append(card("okonomi", "Felles kostnader og økonomi",
                         "Alle beløp i faste 2024-kroner. Kostnader per kg gjelder sløyd vekt (1 kg sløyd = 1,125 kg rund = 1,2 kg levende).",
                         table(["Parameter", "Verdi", "Type", "Kilde"], rows)))

    # 2. Infrastructure ----------------------------------------------------------
    cfg0 = replace(ModelConfig(), **load(sites["naveide"]["setup"]))
    cages = {"conventional": cfg0.cages, "submerged": cfg0.cages, "semi_closed": scen["semi_closed"].get("cages", cfg0.cages)}
    tech_names = {"site": "Lokalitet (felles)", "conventional": "Åpen merd", "submerged": "Nedsenkbar merd", "semi_closed": "Semi-lukket enhet"}
    comp_names = {"feed_barge": "Fôrflåte", "workboat": "Arbeidsbåt", "ring_and_mooring": "Ring og fortøyning", "net": "Not",
                  "equipment": "Utstyr", "submergence_extra": "Nedsenking (tillegg per merd)", "cage": "Semi-lukket enhet inkl. fortøyning"}
    rows = []
    for t, name in tech_names.items():
        block = tech[t]
        items = block if t == "site" else block.get("per_cage", {})
        per = "per lokalitet" if t == "site" else "per merd"
        rows.append(f"{name}" + ("" if t == "site" else f" · {cages[t]} merder i modellen" + (" (pluss komponentene i åpen merd)" if t == "submerged" else "")))
        for comp, d in items.items():
            if not isinstance(d, dict) or "investment_nok" not in d:
                continue
            inv, life = d["investment_nok"], d["economic_life_years"]
            rows.append([esc(comp_names.get(comp, comp)), f"{nb(inv['value'])} kr {per}", f"{nb(life['value'])} år",
                         f"{nb(inv['value'] * annuity(r, life['value']))} kr/år", chip(inv.get("status")), esc(inv.get("source", ""))])
        share = tech["site_maintenance_share_of_investment_per_year"] if t == "site" else block.get("maintenance_share_of_investment_per_year")
        if share:
            rows.append(["Vedlikehold", f"{nb(100 * share['value'], 1)} % av investeringen per år", "", "", chip(share.get("status")), esc(share.get("source", ""))])
        if t != "site":
            for key, lab, fmt in [("energy_kwh_per_cage_year", "Energi", lambda v: f"{nb(v)} kWh per merd per år"),
                                  ("extra_fte_per_site", "Ekstra årsverk", lambda v: f"{nb(v)} årsverk"),
                                  ("meets_closed_unit_conditions", "Oppfyller kravene til lukket enhet (rødt område)", lambda v: "ja" if v else "nei")]:
                d = block.get(key)
                if d:
                    rows.append([esc(lab), fmt(d["value"]), "", "", chip(d.get("status")), esc(d.get("source", ""))])
    sections.append(card("infrastruktur", "Infrastruktur og kapital",
                         f"Investeringer og økonomisk levetid. Årlig kapitalkostnad er annuiteten ved {nb(100 * r, 1)} % realrente (investering × r / (1 − (1 + r)<sup>−n</sup>)). Hvert anlegg betales bare i ukene det er i bruk.",
                         table(["Komponent", "Investering", "Levetid", "Kapitalkostnad", "Type", "Kilde"], rows, num_cols=(1, 2, 3))))

    # 3. Sites ------------------------------------------------------------------
    rows = []
    for k, s in sites.items():
        if not isinstance(s, dict) or "setup" not in s:
            continue
        setup = load(s["setup"])
        c = replace(ModelConfig(), **setup)
        e = site_econ.get(k, {})
        rows.append([esc(s.get("name", k)), nb(s["locality_id"]), nb(c.initial_fish), f"{nb(c.initial_weight_g)} g", nb(c.cages),
                     f"{nb(c.cage_volume_m3)} m³", f"{nb(c.site_mab_kg / 1000)} t",
                     f"{nb(e['fallow_weeks']['value'])} uker" if "fallow_weeks" in e else "–",
                     f"{nb(100 * e['red_area_capacity_cut_share']['value'], 0)} %" if "red_area_capacity_cut_share" in e else "–",
                     esc(s.get("provenance", ""))])
    sections.append(card("lokaliteter", "Lokaliteter og utsett",
                         "Felles oppsett for sammenligningen: samme antall fisk, smoltvekt og merder ved alle lokalitetene. MTB er lokalitetens tillatte biomasse. Kapasitetskutt i rødt område kan bare brukes i lukkede enheter.",
                         table(["Lokalitet", "Nr.", "Smolt", "Smoltvekt", "Merder", "Merdvolum", "MTB", "Brakklegging", "Kutt i rødt område", "Kilde"],
                               rows, num_cols=(1, 2, 3, 4, 5, 6, 7, 8))))

    # 4. Biology ----------------------------------------------------------------
    c = cfg0
    fcr = (f"fast {nb(c.fcr, 2)} kg fôr per kg tilvekst" if c.fcr_source == "constant"
           else "vektavhengig fra veksttabellen (0,81 ved 100 g til 1,35 ved 5,5 kg)")
    rows = ["Vekst og fôr",
            ["Vekst", "Skretting-tabellen, 100–5 500 g og 5–15 °C; utenfor bruker modellen grenseverdien", "Føsund og Strandkleiv (2021), vedlegg B"],
            ["Fôrfaktor (biologisk)", fcr, "Kombo uten lisens og fast FCR: 1,25 gir økonomisk FCR nær næringens 1,30 (Fiskeridirektoratet 2024)" if c.fcr_source == "constant" else "Skretting-tabellen"],
            ["Største slaktevekt i rutenettet", "5,5 kg (tabellen slutter der)", "Veksttabellen"],
            "Dødelighet",
            ["Grunndødelighet", f"{nb(1000 * c.baseline_monthly_mortality, 1)} døde per 1 000 fisk per måned, flat ukerisiko: {nb(100 * c.baseline_cycle_mortality, 1)} % over {nb(c.mortality_reference_weeks)} uker", "Oliveira mfl. (2021), snitt 2014–2019; flat som i Walde mfl. (2023)"],
            ["Semi-lukket grunndødelighet", f"{nb(100 * scen['semi_closed'].get('baseline_cycle_mortality', c.baseline_cycle_mortality), 0)} %", "Modellantakelse"],
            ["Dødelighet etter behandling", f"virker i {nb(c.treatment_mortality_days)} døgn etter hver behandling", "Walde mfl. (2023), tabell 2"],
            "Anlegg og regelverk",
            ["Største tetthet", f"{nb(c.max_density_kg_m3)} kg/m³ (semi-lukket {nb(scen['semi_closed'].get('max_density_kg_m3', c.max_density_kg_m3))} kg/m³)", "Akvakulturdriftsforskriften"],
            ["Største antall fisk per merd", nb(c.max_fish_per_cage), "Akvakulturdriftsforskriften"],
            ["Fasting før slakt", f"{nb(c.harvest_fasting_days)} døgn", "Modellantakelse"],
            ["Slakteregel", "hele kohorten slaktes første uke snittvekten når slaktevekten", "Modellvalg"]]
    sections.append(card("biologi", "Biologi",
                         "Verdiene modellen bruker for den felles sammenligningen (oppsettet for Naveide; de andre lokalitetene har samme oppsett bortsett fra MTB).",
                         table(["Parameter", "Verdi", "Kilde"], rows)))

    methods = [("Termisk", c.fasting_days_thermal, c.delta_tgc_thermal, c.mortality_daily_thermal),
               ("Mekanisk", c.fasting_days_mechanical, c.delta_tgc_mechanical, c.mortality_daily_mechanical),
               ("Ferskvann", c.fasting_days_freshwater, c.delta_tgc_freshwater, c.mortality_daily_freshwater),
               ("Bad med hydrogenperoksid", c.fasting_days_bath, c.delta_tgc_hydrogen_peroxide, c.mortality_daily_hydrogen_peroxide),
               ("Bad med legemiddel (og bad med ukjent middel)", c.fasting_days_bath, c.delta_tgc_medicinal, c.mortality_daily_medicinal),
               ("Fôrbehandling", getattr(c, "fasting_days_feed", 0.0), getattr(c, "delta_tgc_feed", 0.0), getattr(c, "mortality_daily_feed", 0.0))]
    rows = [[m, f"{nb(f, 0)} døgn", f"{nb(100 * (1 - recovery_rate_factor(d, c)), 1)} % ({nb(d, 3)})" if d < 0 else "–", f"{nb(1e4 * mr, 2)}", f"{nb(100 * (1 - (1 - mr) ** c.treatment_mortality_days), 2)} %"] for m, f, d, mr in methods]
    rules = ("<ul>"
             f"<li><b>Omfang:</b> «hele lokaliteten» = 100 %, «antall merder: n» = n av {nb(c.cages)} merder, «deler av lokaliteten» og ukjent omfang = {nb(100 * c.partial_site_coverage)} %.</li>"
             "<li><b>Uavklart metode eller middel</b> regnes som mekanisk, og uka merkes i rapporten.</li>"
             "<li><b>Flere behandlinger samme uke:</b> største omfang, lengste fasting og største vekttap gjelder (ikke summert).</li>"
             f"<li><b>Kostnad:</b> {nb(shared['treatment_cost_nok_per_cage_treatment']['value'])} kr per behandlet merd per behandlingsuke.</li>"
             "<li><b>Per teknologi:</b> åpen merd beholder alle rapporterte behandlinger; nedsenkbar beholder andelen R<sup>0,5</sup> av avlusingene, der R er smittepresset i dybden 15–30 m mot 1–15 m; semi-lukket har aldri behandlinger.</li></ul>")
    sections.append(card("behandlinger", "Lusebehandlinger",
                         "Virkning per metode. Fasting i døgnene før behandlingen og ΔTGC er fra Walde mfl. (2023, tabell 2). Uka etter behandlingen vokser den behandlede delen med Skrettings daglige vekstrate ganget med (2,8 + ΔTGC) / 2,8, der 2,8 er TGC-en Walde måler endringen mot. Ekstra dødelighet virker på fisken i merdene som behandles.",
                         table(["Metode", "Fasting", "Lavere vekstrate uka etter (ΔTGC)", "Ekstra daglig dødelighet (per 10 000)", f"Tap over {nb(c.treatment_mortality_days)} døgn"],
                               rows, num_cols=(1, 2, 3, 4)) + rules))

    # 5. Strategies --------------------------------------------------------------
    sname = {"conventional_matched": "Åpen merd", "submerged": "Nedsenkbar merd", "semi_closed": "Semi-lukket"}
    lice = {"conventional": "alle rapporterte behandlinger", "submerged": "andelen R^0,5 av avlusingene", "semi_closed": "ingen"}
    rows = []
    for sid, s in scen.items():
        rows.append([esc(sname.get(sid, sid)), f"{s['depth_min_m']}–{s['depth_max_m']} m" if s["depth_min_m"] != s["depth_max_m"] else f"{s['depth_min_m']} m",
                     nb(s.get("cages", cfg0.cages)), f"{nb(s.get('cage_volume_m3', cfg0.cage_volume_m3))} m³",
                     f"{nb(s.get('max_density_kg_m3', cfg0.max_density_kg_m3))} kg/m³", esc(lice[s["technology"]]),
                     f"{nb(s['minimum_site_depth_m'])} m" if s.get("minimum_site_depth_m") else "–"])
    for sid, s in staged.items():
        growout = "åpen merd" if s["growout_scenario_id"] == "conventional_matched" else "nedsenkbar merd"
        rows.append([esc(f"Semi-lukket → {growout}"), "fase 1: 35 m, fase 2 som " + growout,
                     f"fase 1: {nb(s['nursery_cages'])}", "", "", f"fase 1 ingen, fase 2 som {growout}",
                     f"overføringsvekt optimeres; {nb(s['transfer_fasting_days'])} døgn fasting ved overføring; høyst {nb(s['nursery_max_fish_per_cage'])} fisk i fase 1"])
    sections.append(card("strategier", "Strategier",
                         "Temperaturen er snittet over dybdebåndet fra PreventLice-dataene. Semi-lukket henter vann fra 35 m.",
                         table(["Strategi", "Dybde (temperatur)", "Merder", "Volum", "Tetthet", "Lusebehandlinger", "Krav og merknad"], rows)))

    # 6. Optimisation -----------------------------------------------------------
    mc = opt["cost_uncertainty"]
    rows = [["Mål", "Høyest EAV (årlig ekvivalent verdi) ved valgt pris"],
            ["Slaktevekter", ", ".join(nb(x, 2) for x in opt["harvest_weights_kg"]) + " kg"],
            ["Overføringsvekter (to-fase)", ", ".join(nb(x) for x in opt["transfer_weights_g"]) + " g"],
            ["Laksepriser", ", ".join(nb(x) for x in opt["price_grid_nok_per_kg_gutted"]) + f" kr/kg sløyd (grunnpris {nb(opt['default_price_nok_per_kg_gutted'])})"],
            ["Fast referanseregel («dagens regel»)", f"slakt ved {nb(opt['reference_rule']['harvest_weight_kg'], 1)} kg, overføring ved {nb(opt['reference_rule']['transfer_weight_g'])} g: regelen fra Kombo, ikke optimert"],
            ["Forlengelse etter observert brakklegging", f"høyst {nb(opt['max_extension_weeks'])} uker, uten behandlinger"],
            ["Monte Carlo på kostnadene", f"{nb(mc['draws'])} trekk, hver kostnadsfaktor uavhengig {mc['distribution']} mellom {nb(100 * mc['low'])} og {nb(100 * mc['high'])} %"],
            ["Følsomhetstilfeller", "; ".join(esc(cse["label"]) for cse in sens["cases"])]]
    sections.append(card("optimering", "Optimering", "Rutenettet av regler som prøves for hver strategi og syklus, og innstillingene for usikkerhet.",
                         table(["Innstilling", "Verdi"], rows)))

    toc = '<section class="card toc">' + "".join(f'<a href="#{a}">{t}</a>' for a, t in [
        ("okonomi", "Økonomi"), ("infrastruktur", "Infrastruktur"), ("lokaliteter", "Lokaliteter"), ("biologi", "Biologi"),
        ("behandlinger", "Lusebehandlinger"), ("strategier", "Strategier"), ("optimering", "Optimering")]) + "</section>"
    html = page("Parametere og kostnader", "Parametere og kostnader i modellen",
                f"Kombo uten lisens og fast FCR · lest fra konfigurasjonen {datetime.now():%d.%m.%Y %H:%M}",
                [("Økonomisk rapport →", "economic_report.html"), ("Optimum etter pris →", "price_optimum_report.html")],
                toc + "\n".join(sections) + '<footer>Laget av run_parameter_report.py fra config/ og src/aquaculture_model/config.py.</footer>')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"Report: {OUT}")


if __name__ == "__main__":
    main()

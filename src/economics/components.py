"""Detailed cost components for the strategy accounts, from the ledger itself.

The ledger reports capital, maintenance-and-energy and labour as single items. Each is split by
removing one group of parameters at a time (investments of the site, the open-net cages, the
submergence equipment and the semi-closed unit; the electricity price; the extra staff) and taking
the difference. The ledger is linear in each of these groups, so the split is exact and the
components add up to the ledger's items. Other operating costs and insurance are both per kg
round weight and are split by their rates.
"""
from .sensitivity import costs, scaled
from .parameters import value

INVESTMENT_GROUPS = {"site": ["site.*.investment_nok"],
                     "cages": ["conventional.per_cage.*.investment_nok"],
                     "submergence": ["submerged.per_cage.*.investment_nok"],
                     "semi_closed_unit": ["semi_closed.per_cage.*.investment_nok"]}
COMPONENTS = (["feed", "smolts", "treatments", "lice_prevention", "well_boat", "harvest", "other_operating",
               "insurance", "labour_base", "labour_extra_staff"]
              + [f"capital_{g}" for g in INVESTMENT_GROUPS] + [f"maintenance_{g}" for g in INVESTMENT_GROUPS]
              + ["energy", "licence"])


def detailed(rows, plants, params, production_area):
    """{scenario_id: {component: present value (NOK), 'pv_round_kg': ...}} for one cycle's economic input."""
    def pv(result, item):
        return result[f"lcop_{item}"] * result["pv_round_kg"]
    base = costs(rows, plants, params, production_area)
    without = {g: costs(rows, plants, scaled(params, patterns, 0.0, "component split"), production_area)
               for g, patterns in INVESTMENT_GROUPS.items()}
    no_energy = costs(rows, plants, scaled(params, ["electricity_price_nok_per_kwh"], 0.0, "component split"),
                      production_area)
    no_extra = costs(rows, plants, scaled(params, ["*.extra_fte_per_site"], 0.0, "component split"), production_area)
    other, insurance = (value(params, "other_operating_cost_nok_per_kg_round"), value(params, "insurance_nok_per_kg_round"))
    out = {}
    for sid, b in base.items():
        c = {item: pv(b, item) for item in ["feed", "smolts", "treatments", "lice_prevention", "well_boat",
                                            "harvest", "licence"]}
        operating = pv(b, "other_operating")
        c["other_operating"] = operating * other / (other + insurance)
        c["insurance"] = operating * insurance / (other + insurance)
        c["labour_extra_staff"] = pv(b, "labour") - pv(no_extra[sid], "labour")
        c["labour_base"] = pv(b, "labour") - c["labour_extra_staff"]
        c["energy"] = pv(b, "infrastructure_operation") - pv(no_energy[sid], "infrastructure_operation")
        for g in INVESTMENT_GROUPS:
            c[f"capital_{g}"] = pv(b, "infrastructure_capital") - pv(without[g][sid], "infrastructure_capital")
            c[f"maintenance_{g}"] = pv(b, "infrastructure_operation") - pv(without[g][sid], "infrastructure_operation")
        total = sum(c.values())
        if abs(total - b["pv_cost_nok"]) > 1e-6 * max(1.0, b["pv_cost_nok"]):
            raise ValueError(f"{sid}: cost components ({total:,.0f}) do not add up to the ledger ({b['pv_cost_nok']:,.0f})")
        out[sid] = {**{k: c[k] for k in COMPONENTS}, "pv_round_kg": b["pv_round_kg"]}
    return out

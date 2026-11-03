"""Cage accounting for one cohort: splitting and the whole-cohort harvest.

Uses the shared growth function and the treatment and mortality rates of the biological
template (biology.run_simulation). The cohort is stocked in `stocked_cages` cages and, when
that is fewer than `cages`, split into all cages once it reaches the split weight. The whole
cohort is harvested in the first week whose fasting-adjusted mean weight reaches the target.
"""
import math
import numpy as np
import pandas as pd
from .biology import run_simulation
from .growth import weekly_growth_g

# Treatments that crowd the fish, so a split can be done in the same operation.
CROWDING = {"thermal", "mechanical", "freshwater", "nonmedicinal_average", "national_average"}


def harvest_fasting(cfg, temperature_c):
    """Days without feed before harvest: degree-days / temperature, at most 7 (fixed days if no degree-days)."""
    if cfg.harvest_fasting_degree_days is None:
        return cfg.harvest_fasting_days
    return min(7.0, cfg.harvest_fasting_degree_days / max(float(temperature_c), 1e-9))


def split_week(sources, t, cfg):
    """Week of the split when the cohort first reaches the split weight in week t.

    The first week in t .. t + split_window_weeks with a crowding treatment, otherwise week t.
    """
    for k in range(t, min(t + cfg.split_window_weeks + 1, len(sources))):
        if CROWDING & {m.strip() for m in str(sources[k].get("treatment_methods", "")).split("|")}:
            return k
    return t


def _validate(cfg):
    dd = cfg.harvest_fasting_degree_days
    if dd is not None and (not math.isfinite(dd) or dd < 0):
        raise ValueError("Harvest fasting degree-days must be non-negative and finite")
    if not math.isfinite(cfg.harvest_weight_g) or cfg.harvest_weight_g <= 0:
        raise ValueError("Harvest target must be positive and finite")
    if not math.isfinite(cfg.harvest_fasting_days) or not 0 <= cfg.harvest_fasting_days <= 7:
        raise ValueError("Harvest fasting must be between zero and seven days")
    if not isinstance(cfg.cages, int) or cfg.cages < 1:
        raise ValueError("Cages must be a positive integer")
    if not isinstance(cfg.stocked_cages, int) or not 1 <= cfg.stocked_cages <= cfg.cages:
        raise ValueError("Stocked cages must be an integer between one and the number of cages")
    if not 0 <= cfg.split_fasting_days <= 7:
        raise ValueError("Split fasting must be between zero and seven days")


def _advance(fish, weight, source, selected, cfg, operation_fasting=0.0):
    """One week for every occupied cage; `selected` cages fast before harvest."""
    gain = np.zeros(cfg.cages)
    weight_outside = np.zeros(cfg.cages, dtype=bool)
    for i in np.flatnonzero(fish > 0):
        args = (weight[i], source['temperature_c'], cfg,
                source['post_effect_from_previous_week_coverage'],
                source['post_effect_from_previous_week_delta_tgc'])
        q, d = source['treatment_coverage'], source['fasting_days']
        h = max(harvest_fasting(cfg, source['temperature_c']) if i in selected else 0.,
                source.get('additional_fasting_days', 0.), operation_fasting)
        _, gain[i] = weekly_growth_g(*args, q, d, additional_fasting_days=h)
        if cfg.growth_engine == 'skretting_table':
            from .table_growth import weekly_table_growth
            _, audit = weekly_table_growth(weight[i], source['temperature_c'], cfg)
            weight_outside[i] = audit['growth_weight_outside_table']
    end_weight = weight + gain
    baseline = fish*source['baseline_mortality_rate']
    treatment = (fish-baseline)*source['treatment_mortality_rate']
    surviving = fish-baseline-treatment
    peak_biomass = fish*np.maximum(weight, end_weight)/1000
    density_ok = bool(np.all(peak_biomass/cfg.cage_volume_m3 <= cfg.max_density_kg_m3+cfg.constraint_tolerance))
    count_ok = bool(np.all(fish <= cfg.max_fish_per_cage+cfg.constraint_tolerance))
    mab_ok = bool(peak_biomass.sum() <= cfg.site_mab_kg+cfg.constraint_tolerance)
    status = 'capacity_infeasible' if not (density_ok and count_ok and mab_ok) else ''
    return dict(gain=gain, weight=end_weight, baseline=baseline, treatment=treatment, weight_outside=weight_outside,
                surviving=surviving, peak_biomass=peak_biomass, density_ok=density_ok,
                count_ok=count_ok, mab_ok=mab_ok, status=status)


def run_cage_harvest(data, cfg, *, biological_template=None):
    """Weekly cohort results and a one-row summary, from stocking to harvest or the end of the input."""
    _validate(cfg)
    template = (run_simulation(data, cfg, stop_at_harvest=False, stop_at_constraint=False)
                if biological_template is None else biological_template)
    sources = template.to_dict('records')
    fish = np.zeros(cfg.cages)
    fish[:cfg.stocked_cages] = cfg.initial_fish/cfg.stocked_cages
    weight = np.full(cfg.cages, cfg.initial_weight_g, dtype=float)
    planned_split = None if cfg.stocked_cages < cfg.cages else -1  # -1: no split
    rows = []
    status = 'target_not_reached_within_input'
    for t, source in enumerate(sources):
        mean_start = float(np.average(weight, weights=fish))
        if planned_split is None and mean_start >= cfg.split_weight_g:
            planned_split = split_week(sources, t, cfg)
        splitting = t == planned_split
        operation = cfg.split_fasting_days if splitting else 0.
        # Same-week fasting-adjusted prediction only; no future scheduling.
        occupied_ids = list(np.flatnonzero(fish > 0))
        candidate = _advance(fish, weight, source, occupied_ids, cfg, operation)
        planned = float(np.average(candidate['weight'], weights=fish)) >= cfg.harvest_weight_g
        selected = occupied_ids if planned else []
        step = candidate if planned else _advance(fish, weight, source, [], cfg, operation)
        gain, w1, surviving = step['gain'], step['weight'], step['surviving']
        # A violation remains visible and cannot be erased by an end-week sale.
        harvested = np.zeros(cfg.cages)
        if not step['status']:
            harvested[selected] = surviving[selected]
        end_fish = surviving-harvested
        hb = harvested*w1/1000
        b0, bpre, bend = fish*weight/1000, surviving*w1/1000, end_fish*w1/1000
        growth = fish*gain/1000
        dead_b = (step['baseline']+step['treatment'])*w1/1000
        occupied = end_fish > 0
        final = harvested.sum() > 0 and not occupied.any()
        # Empty site: retain the last pre-harvest mean as a diagnostic only.
        mean_end = float(np.average(w1, weights=end_fish if occupied.any() else surviving))
        moved_fish = 0.
        if splitting and occupied.any():
            # Spread the cohort evenly over all cages; the fish in the new cages are moved.
            moved_fish = end_fish.sum()*(cfg.cages-cfg.stocked_cages)/cfg.cages
            end_fish = np.full(cfg.cages, end_fish.sum()/cfg.cages)
            w1 = np.full(cfg.cages, mean_end)
            occupied = end_fish > 0
        row = source.copy()
        row.update(weight_start_g=mean_start, weight_end_g=mean_end,
            actual_gain_g=float(np.average(gain, weights=fish)),
            fish_start=fish.sum(), fish_end=end_fish.sum(), biomass_start_kg=b0.sum(),
            baseline_deaths=step['baseline'].sum(), treatment_deaths=step['treatment'].sum(),
            biomass_before_mortality_kg=(fish*w1/1000).sum(),
            peak_biomass_kg=step['peak_biomass'].sum(),
            pre_mortality_mab_ok=step['mab_ok'], pre_mortality_density_ok=step['density_ok'],
            fish_before_harvest=surviving.sum(), biomass_before_harvest_kg=bpre.sum(),
            biomass_end_kg=bend.sum(), biomass_end_t=bend.sum()/1000,
            biomass_growth_kg=growth.sum(), feed_kg=np.maximum(0,cfg.fcr*growth).sum(),
            mortality_biomass_kg=dead_b.sum(),
            harvested_fish=harvested.sum(), harvested_biomass_kg=hb.sum(),
            harvest_date=source['state_date'] if harvested.any() else pd.NaT,
            harvest_mean_weight_kg=hb.sum()/harvested.sum() if harvested.any() else float('nan'),
            split=splitting, operation_fasting_days=operation,
            moved_fish=moved_fish, moved_biomass_kg=moved_fish*mean_end/1000,
            occupied_cages=int(occupied.sum()),
            fish_per_cage=float(end_fish[occupied].mean()) if occupied.any() else 0.,
            density_kg_m3=float((end_fish*w1/1000/cfg.cage_volume_m3).max()),
            max_fish_per_occupied_cage=float(end_fish.max()),
            fish_count_ok=step['count_ok'], density_ok=step['density_ok'], mab_ok=step['mab_ok'],
            harvest_reached=final, policy_capacity_violation=step['status']=='capacity_infeasible',
            policy_violation=step['status'],
            biomass_accounting_residual_kg=b0.sum()+growth.sum()-dead_b.sum()-hb.sum()-bend.sum())
        if cfg.growth_engine == 'skretting_table':
            # Replace the unharvested template's weight audit with actual cages.
            row['growth_weight_outside_table'] = bool(step['weight_outside'].any())
            row['growth_weight_outside_table_cages'] = int(step['weight_outside'].sum())
        rows.append(row)
        fish, weight = end_fish, w1
        if step['status'] or final:
            status = step['status'] or 'harvested'
            break
    result = pd.DataFrame(rows)
    for name in ['baseline_deaths','treatment_deaths','harvested_fish','harvested_biomass_kg','feed_kg']:
        result['cumulative_'+name] = result[name].cumsum()
    last = result.iloc[-1]
    nf, biomass = result.harvested_fish.sum(), result.harvested_biomass_kg.sum()
    split_rows = result.loc[result.split]
    summary = pd.DataFrame([dict(policy_status=status,
        observed_start_date=result.date.iloc[0], end_date=last.state_date, simulated_weeks=len(result),
        harvest_date=last.state_date if status=='harvested' else pd.NaT,
        harvest_mean_weight_kg=biomass/nf if nf else float('nan'),
        harvested_fish=nf, harvested_biomass_kg=biomass,
        remaining_fish=last.fish_end, remaining_biomass_kg=last.biomass_end_kg,
        occupied_cages=last.occupied_cages, final_cohort_weight_kg=last.weight_end_g/1000,
        split_date=split_rows.state_date.iloc[0] if len(split_rows) else pd.NaT,
        split_weight_kg=split_rows.weight_end_g.iloc[0]/1000 if len(split_rows) else float('nan'),
        split_with_treatment=bool(len(split_rows) and split_rows.treatment_count.iloc[0] > 0),
        cumulative_baseline_deaths=result.baseline_deaths.sum(),
        cumulative_treatment_deaths=result.treatment_deaths.sum(), cumulative_feed_kg=result.feed_kg.sum(),
        first_capacity_violation_date=last.state_date if status=='capacity_infeasible' else pd.NaT,
        accounting_residual_fish=cfg.initial_fish-last.fish_end-result.baseline_deaths.sum()-result.treatment_deaths.sum()-nf)])
    return result, summary

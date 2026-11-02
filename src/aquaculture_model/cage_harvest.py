"""Shared cage accounting for whole-cohort and legacy cage-by-cage harvesting.

Uses the existing growth function and the historical engine's treatment/mortality
probabilities. No fish are redistributed when a cage is emptied. Planning uses
known replay inputs, not a fitted forecast or an economic optimisation.
"""
import math
import numpy as np
import pandas as pd
from .biology import run_simulation
from .growth import weekly_growth_g
from .table_growth import fcr_at


class SharedRows(list):
    """Row list kept in DataFrame.attrs. pandas deep-copies attrs on every operation;
    the rows are only read where they were stored, so copies share them (same results,
    much faster)."""
    def __deepcopy__(self, memo):
        return self


def harvest_fasting(cfg, temperature_c):
    """Days without feed before harvest: harvest_fasting_degree_days / temperature (at most
    seven days) when set, otherwise the fixed harvest_fasting_days."""
    dd = cfg.harvest_fasting_degree_days
    if dd is None:
        return cfg.harvest_fasting_days
    t = float(temperature_c)
    return 7.0 if not math.isfinite(t) or t <= 0 else min(7.0, dd / t)


def _validate(cfg):
    dd = cfg.harvest_fasting_degree_days
    if dd is not None and (not math.isfinite(dd) or dd < 0):
        raise ValueError("Harvest fasting degree-days must be non-negative and finite")
    if cfg.harvest_policy == "whole_cohort":
        if not math.isfinite(cfg.harvest_weight_g) or cfg.harvest_weight_g <= 0:
            raise ValueError("Harvest target must be positive and finite")
        if not math.isfinite(cfg.harvest_fasting_days) or not 0 <= cfg.harvest_fasting_days <= 7:
            raise ValueError("Harvest fasting must be between zero and seven days")
        if not isinstance(cfg.cages, int) or cfg.cages < 1:
            raise ValueError("Cages must be a positive integer")
        return
    if not isinstance(cfg.cages, int) or cfg.cages < 1:
        raise ValueError("Cages must be a positive integer")
    if (not isinstance(cfg.harvest_cages_per_week, int)
            or isinstance(cfg.harvest_cages_per_week, bool)
            or cfg.harvest_cages_per_week < 1):
        raise ValueError("Harvest cages per week must be a positive integer")
    if not math.isfinite(cfg.harvest_fasting_days) or not 0 <= cfg.harvest_fasting_days <= 7:
        raise ValueError("Harvest fasting must be between zero and seven days")
    if (not all(math.isfinite(v) for v in (cfg.minimum_partial_harvest_weight_g, cfg.harvest_weight_g))
            or not 0 < cfg.minimum_partial_harvest_weight_g <= cfg.harvest_weight_g):
        raise ValueError("Harvest weight window must be positive and ordered")
    cap = cfg.harvest_max_batch_biomass_kg
    if cap is not None and (not math.isfinite(cap) or cap <= 0):
        raise ValueError("Harvest batch biomass limit must be positive or None")


def _selection(fish, weight, cfg):
    # Equal cages break ties by cage number; no selective sorting within a cage.
    eligible = [i for i in range(cfg.cages)
                if fish[i] > 0 and weight[i] >= cfg.minimum_partial_harvest_weight_g]
    return sorted(eligible, key=lambda i: (-weight[i], i))[:cfg.harvest_cages_per_week]


def _advance(fish, weight, source, selected, cfg):
    gain = np.zeros(cfg.cages)
    weight_outside = np.zeros(cfg.cages, dtype=bool)
    for i in np.flatnonzero(fish > 0):
        args = (weight[i], source['temperature_c'], cfg,
                source['post_effect_from_previous_week_coverage'],
                source['post_effect_from_previous_week_delta_tgc'])
        q, d = source['treatment_coverage'], source['fasting_days']
        h = max(harvest_fasting(cfg, source['temperature_c']) if i in selected else 0.,
                source.get('additional_fasting_days', 0.))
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
    window_ok = cfg.harvest_policy == 'whole_cohort' or bool(np.all(end_weight[fish > 0] <= cfg.harvest_weight_g+cfg.constraint_tolerance))
    transport_ok = cfg.harvest_policy == 'whole_cohort' or cfg.harvest_max_batch_biomass_kg is None or all(
        surviving[i]*end_weight[i]/1000 <= cfg.harvest_max_batch_biomass_kg+cfg.constraint_tolerance for i in selected)
    status = ('capacity_infeasible' if not (density_ok and count_ok and mab_ok)
              else 'harvest_window_infeasible' if not window_ok
              else 'transport_infeasible' if not transport_ok else '')
    return dict(gain=gain, weight=end_weight, baseline=baseline, treatment=treatment, weight_outside=weight_outside,
                surviving=surviving, peak_biomass=peak_biomass, density_ok=density_ok,
                count_ok=count_ok, mab_ok=mab_ok, status=status)


def _delay_is_unsafe(fish, weight, sources, cfg):
    """Test deferring the first collection by one week, then clearing in slots.

    Look ahead at most ceil(occupied cages / weekly slots)+1 weeks. No inputs
    beyond the supplied active period are fabricated. Current-week peaks never
    credit current-week deaths; subsequent weeks use projected surviving fish.
    """
    fish, weight = fish.copy(), weight.copy()
    horizon = math.ceil(np.count_nonzero(fish)/cfg.harvest_cages_per_week)+1
    for offset, source in enumerate(sources[:horizon]):
        selected = _selection(fish, weight, cfg) if offset else []
        step = _advance(fish, weight, source, selected, cfg)
        if step['status']:
            return True
        fish, weight = step['surviving'].copy(), step['weight']
        fish[selected] = 0
        if not fish.any():
            break
    return False


def run_cage_harvest(data, cfg, *, biological_template=None):
    _validate(cfg)
    template = (run_simulation(data, cfg, stop_at_harvest=False, stop_at_constraint=False)
                if biological_template is None else biological_template)
    sources = template.to_dict('records')
    fish = np.full(cfg.cages, cfg.initial_fish/cfg.cages, dtype=float)
    weight = np.full(cfg.cages, cfg.initial_weight_g, dtype=float)
    rows, cages = [], []
    clearance_started = False
    status = 'target_not_reached_within_input'
    for t, source in enumerate(sources):
        if cfg.harvest_policy == 'whole_cohort':
            # Same-week fasting-adjusted prediction only; no future scheduling.
            occupied_ids = list(np.flatnonzero(fish > 0))
            candidate = _advance(fish, weight, source, occupied_ids, cfg)
            planned = float(np.average(candidate['weight'], weights=fish)) >= cfg.harvest_weight_g
            selected = occupied_ids if planned else []
            step = candidate if planned else _advance(fish, weight, source, [], cfg)
        else:
            eligible = _selection(fish, weight, cfg)
            selected = eligible if eligible and (clearance_started or any(weight[i] >= cfg.harvest_weight_g for i in eligible)
                                                or _delay_is_unsafe(fish, weight, sources[t:], cfg)) else []
            step = _advance(fish, weight, source, selected, cfg)
        gain, w1, surviving = step['gain'], step['weight'], step['surviving']
        # A violation remains visible and cannot be erased by an end-week sale.
        harvested = np.zeros(cfg.cages)
        if not step['status']:
            harvested[selected] = surviving[selected]
        end_fish = surviving-harvested
        hb = harvested*w1/1000
        b0, bpre, bend = fish*weight/1000, surviving*w1/1000, end_fish*w1/1000
        growth = fish*gain/1000
        # Weight-dependent FCR at each cage's mid-week mean weight.
        feed = np.maximum(0, fcr_at((weight+w1)/2, cfg)*growth)
        dead_b = (step['baseline']+step['treatment'])*w1/1000
        occupied = end_fish > 0
        final = harvested.sum() > 0 and not occupied.any()
        mean_start = float(np.average(weight, weights=fish))
        # Empty site: retain the last pre-harvest mean as a diagnostic only.
        mean_end = float(np.average(w1, weights=end_fish if occupied.any() else surviving))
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
            biomass_growth_kg=growth.sum(), feed_kg=feed.sum(),
            mortality_biomass_kg=dead_b.sum(),
            harvested_fish=harvested.sum(), harvested_biomass_kg=hb.sum(),
            harvest_cage_count=int(np.count_nonzero(harvested)),
            harvested_cage_ids='|'.join(str(i+1) for i in np.flatnonzero(harvested)),
            harvest_date=source['state_date'] if harvested.any() else pd.NaT,
            harvest_mean_weight_kg=hb.sum()/harvested.sum() if harvested.any() else float('nan'),
            harvest_fasting_cage_count=len(selected), occupied_cages=int(occupied.sum()),
            fish_per_cage=float(end_fish[occupied].mean()) if occupied.any() else 0.,
            density_kg_m3=float((bend/cfg.cage_volume_m3).max()),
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
        for i in range(cfg.cages):
            cages.append(dict(date=source['date'], state_date=source['state_date'], cage_id=i+1,
                fish_start=fish[i], weight_start_g=weight[i], weight_end_g=w1[i],
                fish_end=end_fish[i], biomass_end_kg=bend[i],
                baseline_deaths=step['baseline'][i], treatment_deaths=step['treatment'][i],
                feed_kg=feed[i], biomass_growth_kg=growth[i],
                mortality_biomass_kg=dead_b[i], peak_biomass_kg=step['peak_biomass'][i],
                density_end_kg_m3=bend[i]/cfg.cage_volume_m3,
                harvest_fasting_days=harvest_fasting(cfg, source['temperature_c']) if i in selected else 0.,
                harvested_fish=harvested[i], harvested_biomass_kg=hb[i],
                occupied=bool(occupied[i])))
        fish, weight = end_fish, w1
        clearance_started |= bool(harvested.any())
        if step['status'] or final:
            status = step['status'] or 'harvested'
            break
    result = pd.DataFrame(rows)
    for name in ['baseline_deaths','treatment_deaths','harvested_fish','harvested_biomass_kg','feed_kg']:
        result['cumulative_'+name] = result[name].cumsum()
    last = result.iloc[-1]
    nf, biomass = result.harvested_fish.sum(), result.harvested_biomass_kg.sum()
    summary = pd.DataFrame([dict(policy=cfg.harvest_policy, policy_status=status,
        observed_start_date=result.date.iloc[0], end_date=last.state_date, simulated_weeks=len(result),
        first_harvest_date=result.harvest_date.min(), harvest_date=last.state_date if status=='harvested' else pd.NaT,
        harvest_mean_weight_kg=biomass/nf if nf else float('nan'),
        minimum_harvest_weight_kg=result.harvest_mean_weight_kg.min(),
        maximum_harvest_weight_kg=result.harvest_mean_weight_kg.max(),
        harvest_operation_count=int(result.harvested_fish.gt(0).sum()) if cfg.harvest_policy == 'whole_cohort' else int(result.harvest_cage_count.sum()),
        harvested_cage_count=int(result.harvest_cage_count.sum()),
        harvested_fish=nf, harvested_biomass_kg=biomass,
        remaining_fish=last.fish_end, remaining_biomass_kg=last.biomass_end_kg,
        occupied_cages=last.occupied_cages, final_cohort_weight_kg=last.weight_end_g/1000,
        cumulative_baseline_deaths=result.baseline_deaths.sum(),
        cumulative_treatment_deaths=result.treatment_deaths.sum(), cumulative_feed_kg=result.feed_kg.sum(),
        first_capacity_violation_date=last.state_date if status=='capacity_infeasible' else pd.NaT,
        first_policy_violation_date=last.state_date if last.policy_violation else pd.NaT,
        accounting_residual_fish=cfg.initial_fish-last.fish_end-result.baseline_deaths.sum()-result.treatment_deaths.sum()-nf)])
    result.attrs['cage_results'] = SharedRows(cages)
    return result, summary

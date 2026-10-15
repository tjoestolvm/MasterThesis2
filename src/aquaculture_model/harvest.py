"""Shared operational harvest policies; historical policies retained for regression."""
import math
import pandas as pd
from .constraints import constraint_status
from .biology import run_simulation
from .table_growth import fcr_at


def apply_final_harvest(replay, cfg):
    """Convert a biological trajectory into an operational ledger.

    A potential pre-mortality capacity exceedance takes precedence over harvest,
    including in the same weekly interval. No intraweek threshold ordering is
    inferred. Infeasible runs stop with fish still present and no invented sale.
    """
    if cfg.initial_weight_g >= cfg.harvest_weight_g:
        raise ValueError("This grow-out policy requires initial weight below harvest target")
    result = replay.copy()
    if result.empty:
        raise ValueError("Empty biological replay")
    violation = (~result.pre_mortality_mab_ok | ~result.pre_mortality_density_ok
                 | ~result.fish_count_ok | ~result.mab_ok | ~result.density_ok)
    terminal = violation | result.harvest_reached
    positions = [i for i, flag in enumerate(terminal) if flag]
    end = positions[0] if positions else len(result)-1
    result = result.iloc[:end+1].copy()
    result["policy_capacity_violation"] = violation.iloc[:end+1].to_numpy()
    result["fish_before_harvest"] = result.fish_end
    result["biomass_before_harvest_kg"] = result.biomass_end_kg
    result["harvested_fish"] = 0.0
    result["harvested_biomass_kg"] = 0.0
    bad = bool(result.policy_capacity_violation.iloc[-1])
    harvested = bool(result.harvest_reached.iloc[-1]) and not bad
    status = "capacity_infeasible" if bad else "harvested" if harvested else "target_not_reached_within_input"
    if harvested:
        index = result.index[-1]
        result.loc[index,"harvested_fish"] = result.loc[index,"fish_before_harvest"]
        result.loc[index,"harvested_biomass_kg"] = result.loc[index,"biomass_before_harvest_kg"]
        for field in ["fish_end","biomass_end_kg","biomass_end_t","fish_per_cage","density_kg_m3"]:
            result.loc[index,field] = 0.0
    for name in ["baseline_deaths","treatment_deaths","harvested_fish","harvested_biomass_kg","feed_kg"]:
        result["cumulative_"+name] = result[name].cumsum()
    last = result.iloc[-1]
    summary = pd.DataFrame([dict(
        policy="full_clearance_at_target", policy_status=status,
        observed_start_date=result.date.iloc[0], end_date=last.state_date,
        simulated_weeks=len(result), harvest_date=last.state_date if harvested else pd.NaT,
        harvest_mean_weight_kg=last.weight_end_g/1000 if harvested else float("nan"),
        harvested_fish=result.harvested_fish.sum(), harvested_biomass_kg=result.harvested_biomass_kg.sum(),
        remaining_fish=last.fish_end, remaining_biomass_kg=last.biomass_end_kg,
        final_cohort_weight_kg=last.weight_end_g/1000,
        cumulative_baseline_deaths=result.baseline_deaths.sum(),
        cumulative_treatment_deaths=result.treatment_deaths.sum(), cumulative_feed_kg=result.feed_kg.sum(),
        first_capacity_violation_date=last.state_date if bad else pd.NaT,
        accounting_residual_fish=cfg.initial_fish-last.fish_end-result.baseline_deaths.sum()-result.treatment_deaths.sum()-result.harvested_fish.sum(),
    )])
    return result, summary


def run_operational(data, cfg):
    if cfg.harvest_policy in ("whole_cohort", "cage_by_cage"):
        from .cage_harvest import run_cage_harvest
        return run_cage_harvest(data, cfg)
    if cfg.harvest_policy == "capacity_partial":
        return run_partial_harvest(data, cfg)
    if cfg.harvest_policy != "final_only":
        raise ValueError("Unknown harvest_policy")
    # Reuse the unchanged biology up to its first end-state stop. The policy also
    # truncates at an earlier pre-mortality violation if necessary.
    replay = run_simulation(data, cfg)
    return apply_final_harvest(replay, cfg)



def run_partial_harvest(data, cfg):
    """Proportional start-week partial harvest using a deterministic one-week forecast.

    The shared engine supplies weight gains and mortality probabilities. They
    currently do not depend on fish count, so that trajectory is reused while
    population, feed, biomass and constraints are recomputed after each removal.
    This separation must be revisited if density-dependent biology is introduced.
    """
    if not math.isfinite(cfg.minimum_partial_harvest_weight_g) or not (
        0 < cfg.minimum_partial_harvest_weight_g <= cfg.harvest_weight_g
    ):
        raise ValueError("Minimum partial harvest weight must be positive and at most target")
    if cfg.initial_weight_g >= cfg.harvest_weight_g:
        raise ValueError("This grow-out policy requires initial weight below harvest target")
    template = run_simulation(data, cfg, stop_at_harvest=True, stop_at_constraint=False)
    fish = float(cfg.initial_fish)
    rows = []
    status = "target_not_reached_within_input"
    for source in template.to_dict("records"):
        row = source.copy()
        start = fish
        w0, w1 = row["weight_start_g"], row["weight_end_g"]
        peak_weight = max(w0, w1)
        projected = constraint_status(start, peak_weight, cfg)
        needs_removal = not all(projected[k] for k in ("mab_ok", "density_ok", "fish_count_ok"))
        partial = 0.0
        if needs_removal and w0 >= cfg.minimum_partial_harvest_weight_g:
            max_fish = min(cfg.site_mab_kg*1000/peak_weight,
                cfg.max_density_kg_m3*cfg.cages*cfg.cage_volume_m3*1000/peak_weight,
                cfg.max_fish_per_cage*cfg.cages)
            # Round toward safety at the floating-point boundary, not a policy buffer.
            partial = max(0.0, start - math.nextafter(max_fish, 0.0))
        growing_fish = start - partial
        base_deaths = growing_fish*row["baseline_mortality_rate"]
        treatment_deaths = (growing_fish-base_deaths)*row["treatment_mortality_rate"]
        preharvest_fish = growing_fish-base_deaths-treatment_deaths
        pre = constraint_status(growing_fish, peak_weight, cfg)
        closing = constraint_status(preharvest_fish, w1, cfg)
        bad = not all(pre[k] and closing[k] for k in ("mab_ok","density_ok","fish_count_ok"))
        final = preharvest_fish if row["harvest_reached"] and not bad else 0.0
        fish = preharvest_fish-final
        partial_biomass = partial*w0/1000
        final_biomass = final*w1/1000
        growth = growing_fish*row["actual_gain_g"]/1000
        dead_biomass = (base_deaths+treatment_deaths)*w1/1000
        end_status = constraint_status(fish,w1,cfg)
        row.update(
            fish_start=start, biomass_start_kg=start*w0/1000,
            projected_biomass_without_partial_harvest_kg=start*peak_weight/1000,
            fish_after_partial_harvest=growing_fish,
            partial_harvested_fish=partial, partial_harvested_biomass_kg=partial_biomass,
            partial_harvest_date=row["date"] if partial>0 else pd.NaT,
            final_harvested_fish=final, final_harvested_biomass_kg=final_biomass,
            final_harvest_date=row["state_date"] if final>0 else pd.NaT,
            harvested_fish=partial+final, harvested_biomass_kg=partial_biomass+final_biomass,
            baseline_deaths=base_deaths, treatment_deaths=treatment_deaths,
            mortality_biomass_kg=dead_biomass,
            fish_before_harvest=preharvest_fish, biomass_before_harvest_kg=preharvest_fish*w1/1000,
            fish_end=fish, biomass_end_kg=fish*w1/1000, biomass_end_t=fish*w1/1e6,
            biomass_before_mortality_kg=growing_fish*w1/1000,
            pre_mortality_mab_ok=pre["mab_ok"], pre_mortality_density_ok=pre["density_ok"],
            fish_per_cage=end_status["fish_per_cage"], density_kg_m3=end_status["density_kg_m3"],
            fish_count_ok=closing["fish_count_ok"], density_ok=closing["density_ok"], mab_ok=closing["mab_ok"],
            biomass_growth_kg=growth, feed_kg=max(0.0,fcr_at((w0+w1)/2,cfg)*growth),
            policy_capacity_violation=bad,
            biomass_accounting_residual_kg=start*w0/1000+growth-dead_biomass-partial_biomass-final_biomass-fish*w1/1000,
        )
        rows.append(row)
        if bad:
            status="capacity_infeasible"
            break
        if final>0:
            status="harvested"
            break
    result=pd.DataFrame(rows)
    for column in ["baseline_deaths","treatment_deaths","harvested_fish","harvested_biomass_kg","feed_kg"]:
        result["cumulative_"+column]=result[column].cumsum()
    last=result.iloc[-1]
    total_fish=result.harvested_fish.sum()
    total_biomass=result.harvested_biomass_kg.sum()
    dates=list(result.partial_harvest_date.dropna())+list(result.final_harvest_date.dropna())
    summary=pd.DataFrame([dict(
        policy="capacity_partial_then_final", policy_status=status,
        minimum_partial_harvest_weight_kg=cfg.minimum_partial_harvest_weight_g/1000,
        observed_start_date=result.date.iloc[0],end_date=last.state_date,simulated_weeks=len(result),
        first_harvest_date=min(dates) if dates else pd.NaT,
        harvest_date=last.state_date if status=="harvested" else pd.NaT,
        harvest_mean_weight_kg=total_biomass/total_fish if total_fish else float("nan"),
        harvested_fish=total_fish,harvested_biomass_kg=total_biomass,
        partial_harvest_week_count=int(result.partial_harvested_fish.gt(0).sum()),
        partial_harvested_fish=result.partial_harvested_fish.sum(),
        partial_harvested_biomass_kg=result.partial_harvested_biomass_kg.sum(),
        final_harvested_biomass_kg=result.final_harvested_biomass_kg.sum(),
        remaining_fish=last.fish_end,remaining_biomass_kg=last.biomass_end_kg,
        final_cohort_weight_kg=last.weight_end_g/1000,
        cumulative_baseline_deaths=result.baseline_deaths.sum(),
        cumulative_treatment_deaths=result.treatment_deaths.sum(),cumulative_feed_kg=result.feed_kg.sum(),
        first_capacity_violation_date=last.state_date if status=="capacity_infeasible" else pd.NaT,
        accounting_residual_fish=cfg.initial_fish-last.fish_end-result.baseline_deaths.sum()-result.treatment_deaths.sum()-total_fish,
    )])
    return result,summary

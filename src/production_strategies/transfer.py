"""Conservative same-locality cohort allocation at a weekly transfer boundary."""
import numpy as np
from aquaculture_model.constraints import constraint_status


def allocate_transfer(fish, weight_g, receiving_cfg):
    """Return equal receiving-cage counts only if all receiving limits pass.

    No extra mortality or biomass removal: this is an internal transfer, not a
    harvest. Vessel throughput and transport losses are not modelled here.
    """
    status = constraint_status(fish, weight_g, receiving_cfg)
    feasible = all(status[k] for k in ('mab_ok','density_ok','fish_count_ok'))
    return (np.full(receiving_cfg.cages, fish/receiving_cfg.cages) if feasible else None), status

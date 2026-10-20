"""Full-cycle protected production; no transfer or intrinsic biological bonus."""
from .submerged import prepare as prepare_schedule


def prepare(active, profile, strategy, cfg):
    if strategy.technology != "semi_closed":
        raise ValueError("Expected a semi_closed strategy")
    return prepare_schedule(active, profile, strategy, cfg, remove_all_eligible=True, remove_all=True)

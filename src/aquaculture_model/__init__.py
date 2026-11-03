"""Shared biological engine for the salmon production-strategy comparison."""
from .config import ModelConfig
from .cohort import run_cohort, summarise
from .cycles import detect_cycles

__all__ = ["ModelConfig", "run_cohort", "summarise", "detect_cycles"]

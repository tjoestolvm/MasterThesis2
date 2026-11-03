"""Shared biological engine for the salmon production-strategy comparison."""
from .config import ModelConfig
from .biology import run_simulation
from .validation import detect_cycles

__all__ = ["ModelConfig", "run_simulation", "detect_cycles"]

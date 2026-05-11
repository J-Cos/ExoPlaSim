"""
T42 configuration for ExoPlaSim experiments.

Identical to config.py but with T42-specific parameters:
  - Resolution: T42 (64×128 Gaussian grid, ~2.8°)
  - Timestep: 15 min (required for NVEG=2 stability at T42)
  - CPUs: 16 (compiled executable available)

All other settings (TARGET_VARS, configure_model, configure_postprocessor)
are imported from the base config to avoid duplication.
"""
from lib.config import (TARGET_VARS, REQUIRED_VARS,
                         configure_model as _configure_model_base,
                         configure_postprocessor)

# T42 overrides
RESOLUTION = 'T42'
NCPUS = 16
TIMESTEP = 15.0   # 15 min: conservative for T42+NVEG=2
PRECISION = 8


def configure_model(model, **kwargs):
    """Apply T42 configuration.

    Temporarily patches the module-level TIMESTEP used by the base
    configure_model, then delegates to it.
    """
    import lib.config as _cfg
    _orig_ts = _cfg.TIMESTEP
    _cfg.TIMESTEP = TIMESTEP
    try:
        _configure_model_base(model, **kwargs)
    finally:
        _cfg.TIMESTEP = _orig_ts

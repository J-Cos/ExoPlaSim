"""
Shared configuration for ExoPlaSim experiments.

Central place for default model parameters, target variable lists,
and model configuration helpers.
"""

# Diagnostic variables extracted by pyburn
TARGET_VARS = [
    'ts',         # surface temperature (code 139) — required by integritycheck()
    'tas',        # surface air temperature (code 167)
    'pr',         # precipitation (code 142)
    'tauu',       # eastward wind stress (code 180)
    'tauv',       # northward wind stress (code 181)
    'ps',         # surface pressure (code 134)
    'lsm',        # land-sea mask (code 172)
    'dforest',    # forest fraction (code 212)
    'dwmax',      # bucket depth (code 229)
    'drhs',       # stomatal conductance (code 213)
    'alb',        # surface albedo (code 175)
    'z0',         # surface roughness (code 173)
    'mrso',       # deep soil moisture (code 232)
    'evap',       # evaporation (code 182)
    'vegplantc',  # standing biomass carbon (code 304)
    'vegnpp',     # net primary production (code 301)
]

# Required variables that must always be present
REQUIRED_VARS = {'ts', 'lsm', 'tas', 'dforest', 'vegplantc', 'vegnpp'}

# Model defaults
RESOLUTION = 'T21'
NCPUS = 8
TIMESTEP = 30.0  # 30 min: stable for T21+NVEG=2 (45 was marginal)
PRECISION = 8


def configure_model(model, vegetation=True, snapshots=0,
                    nperturb=0, ndeforest=False,
                    frac_harvest_global=0.0, frac_harvest_local=0.0,
                    harvest_mode=1, co2_rate=0.0,
                    restartfile=None):
    """Apply standard configuration to an ExoPlaSim model instance.

    Parameters
    ----------
    model : exoplasim.Model
        The model instance to configure.
    vegetation : bool
        Enable SIMBA biosphere module.
    snapshots : int
        Number of snapshot outputs (0 = disabled).
    nperturb : int
        Master perturbation switch (0=off, 1=on).
    ndeforest : bool
        Enable the deforestation mask in SIMBA.
    frac_harvest_global : float
        Global NPP harvest fraction (0-1).
    frac_harvest_local : float
        Local NPP harvest in masked cells (0-1).
    harvest_mode : int
        1=relative (frac of current NPP), 2=absolute (frac of reference NPP).
    co2_rate : float
        CO2 increase per year (ppmv/yr).
    restartfile : str or None
        Path to a restart file to initialise from (e.g. from a burn-in run).
    """
    other_args = {}
    if ndeforest:
        other_args['NDEFOREST@vegmod_namelist'] = 1
    if nperturb:
        other_args['NPERTURB@vegmod_namelist'] = 1
        other_args['FRAC_HARVEST_GLOBAL@vegmod_namelist'] = frac_harvest_global
        other_args['FRAC_HARVEST_LOCAL@vegmod_namelist'] = frac_harvest_local
        other_args['HARVEST_MODE@vegmod_namelist'] = harvest_mode
        other_args['CO2_RATE@vegmod_namelist'] = co2_rate

    model.configure(
        timestep=TIMESTEP,
        vegetation=2 if vegetation else 0,
        noutput=True,
        snapshots=snapshots,
        restartfile=restartfile,
        otherargs=other_args if other_args else {},
    )


def configure_postprocessor(model, variables=None):
    """Apply standard postprocessor configuration.

    Parameters
    ----------
    model : exoplasim.Model
        The model instance.
    variables : list, optional
        Variable list. Defaults to TARGET_VARS.
    """
    model.cfgpostprocessor(variables=variables or TARGET_VARS)

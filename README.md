# ExoPlaSim Congo Deforestation Experiment

An idealised experiment framework for studying the climate feedbacks of Congo Basin deforestation using [ExoPlaSim](https://github.com/alphaparrot/ExoPlaSim), a fast spectral GCM with interactive biosphere coupling (SIMBA).

## Quick Start

```bash
# 1. Compile the Fortran model (one-time)
python3 compile.py --resolution T21 --ncpus 8

# 2. Run a 250-year burn-in to equilibrate carbon pools
python3 experiments/burnin.py --years 250

# 3. Run the 100-year control vs deforestation experiment
python3 experiments/deforest_100yr.py --years 100
```

---

## Directory Structure

```
exoplasim/
├── compile.py                  # Fortran compilation driver
│
├── lib/                        # Shared Python library
│   ├── config.py               # Central configuration (resolution, timestep, etc.)
│   ├── diagnostics.py          # Seasonal averaging, anomalies, zonal means
│   └── masking.py              # Congo Basin mask generation (resolution-aware)
│
├── experiments/                # Experiment orchestrators
│   ├── burnin.py               # 250-year spin-up (saves restart files)
│   ├── deforest_100yr.py       # 100-year control vs deforested (from restart)
│   ├── quick_test.py           # Fast 10-year cold-start test
│   └── output/                 # Quick-test visualisation output
│   └── output_100yr/           # 100-year experiment visualisation output
│
├── viz/                        # Visualisation modules
│   ├── climate_maps.py         # Temperature, precipitation, wind stress maps
│   ├── biosphere_maps.py       # Forest cover, soil moisture, ET, carbon maps
│   └── comparison_maps.py      # Side-by-side anomaly maps (deforested - control)
│
├── scripts/                    # Utility scripts
│   ├── validate_burnin.py      # Post-run validation of burn-in output
│   ├── monitor_burnin.py       # Live decade-by-decade visualisation during runs
│   └── burnin_viz/             # Auto-generated maps from monitor (yr9, yr19, ...)
│
├── tests/
│   └── test_integration.py     # Integration test for the pipeline
│
├── exoplasim/                  # ExoPlaSim source (forked)
│   ├── __init__.py             # Python API (Model class)
│   ├── pyburn.py               # Postprocessor (Fortran → .npz)
│   ├── most_compiler_mpi       # MPI compiler wrapper
│   └── plasim/src/             # Modified Fortran source
│       ├── simba.f90           # SIMBA biosphere (deforestation mask + NPP harvest)
│       ├── outmod.f90          # Output module (added dforest, drhs codes)
│       ├── plasimmod.f90       # Global arrays (added aadrhs accumulator)
│       ├── oceanmod.f90        # Mixed-layer ocean (slab, no Q-flux)
│       ├── icemod.f90          # Thermodynamic sea ice
│       ├── fluxmod.f90         # Surface layer scheme
│       └── landmod.f90         # Land surface model
│
├── burnin_restart/             # Equilibrated restart state (from burnin.py)
│   ├── plasim_restart          # Final atmosphere/land/veg/ice/ocean binary state
│   ├── ice_output              # Ice model diagnostic output
│   ├── ocean_output            # Ocean model diagnostic output
│   ├── burnin_meta.json        # Run metadata (resolution, timestep, elapsed time)
│   └── MOST_REST.00000–00249   # Per-year restart snapshots (branch from any year)
│
├── burnin_output/              # Post-processed burn-in output
│   └── burnin.npz             # Final-year climatology (.npz archive)
│
├── ctrl_100yr_output/          # Control experiment output (after deforest_100yr.py)
├── deforest_100yr_output/      # Deforested experiment output
├── control_output/             # Quick-test control output
└── deforested_output/          # Quick-test deforested output
```

---

## Model Configuration

All default parameters are centralised in `lib/config.py`:

| Parameter    | Value | Notes                                        |
| :----------- | :---- | :------------------------------------------- |
| Resolution   | T21   | 32×64 Gaussian grid (~5.6° × 5.6°)          |
| Timestep     | 30 min| Stable for NVEG=2 (45 min was marginal)      |
| Precision    | 8     | Double precision (prevents FPE in SIMBA)      |
| CPUs         | 8     | MPI processes per simulation                  |
| Vegetation   | NVEG=2| Interactive biosphere coupling (SIMBA)        |
| Ocean        | NOCEAN=1 | Interactive slab ocean (50m mixed layer)   |
| Ice          | NICE=1| Interactive thermodynamic sea ice              |
| Q-flux       | NFLUKO=0 | No ocean heat transport correction         |

### Output Variables

| Variable     | Code | Description                    | Units          |
| :----------- | :--- | :----------------------------- | :------------- |
| `tas`        | 167  | Surface air temperature        | K              |
| `ts`         | 139  | Surface temperature            | K              |
| `pr`         | 142  | Precipitation                  | kg m⁻² s⁻¹    |
| `evap`       | 182  | Evaporation                    | kg m⁻² s⁻¹    |
| `ps`         | 134  | Surface pressure               | Pa             |
| `lsm`        | 172  | Land-sea mask                  | 0–1            |
| `tauu/tauv`  | 180/181 | Wind stress                 | Pa             |
| `alb`        | 175  | Surface albedo                 | 0–1            |
| `z0`         | 173  | Surface roughness length       | m              |
| `dforest`    | 212  | Forest fraction                | 0–1            |
| `dwmax`      | 229  | Soil bucket depth              | m              |
| `drhs`       | 213  | Stomatal conductance           | 0–1            |
| `mrso`       | 232  | Deep soil moisture             | m              |
| `vegplantc`  | 304  | Standing biomass carbon        | kg C m⁻²       |
| `vegnpp`     | 301  | Net primary production         | kg C m⁻² s⁻¹   |

---

## Experiment Workflow

### Phase 1: Compilation

```bash
python3 compile.py --resolution T21 --ncpus 8
```

Compiles the modified Fortran source with `gfortran` + OpenMPI. Key modifications to the upstream ExoPlaSim source:

- **`simba.f90`**: Added `ndeforest` mask reader, `nperturb` NPP harvesting framework, numerical guards on LAI and q10 exponents
- **`outmod.f90`** / **`plasimmod.f90`**: Added `dforest` (code 212) and `drhs` (code 213) output streams
- **`pyburn.py`**: Registered codes 212, 213, 229 in the postprocessor library

### Phase 2: Burn-in (250 years)

```bash
python3 experiments/burnin.py --years 250
```

Runs a control simulation from cold-start initial conditions. The interactive biosphere (NVEG=2) needs ~100–200 years to equilibrate standing carbon pools. Saves:

- `burnin_restart/plasim_restart` — the restart file for downstream experiments
- `burnin_restart/MOST_REST.XXXXX` — per-year snapshots for branching
- `burnin_output/burnin.npz` — final-year postprocessed climatology

**Runtime**: ~220 minutes on 8 cores.

### Phase 3: Deforestation Experiment (100 years)

```bash
python3 experiments/deforest_100yr.py --years 100
```

Launches two parallel simulations from the same equilibrated restart:

1. **Control**: standard Earth, no perturbation
2. **Deforested**: 100% NPP harvest in the Congo Basin via the SIMBA `nperturb` framework

Both share identical initial conditions, so anomalies (`deforested − control`) isolate the climate response to deforestation.

**Runtime**: ~200 minutes (two parallel 100-year runs sharing 16 cores).

### Phase 4: Visualisation

Automatically generated at the end of each experiment run. Can also be triggered manually using the modules in `viz/`:

- `viz/climate_maps.py` — temperature, precipitation, wind stress
- `viz/biosphere_maps.py` — forest cover, ET, soil moisture, carbon
- `viz/comparison_maps.py` — side-by-side anomaly maps

---

## Deforestation Mechanism

The perturbation is applied inside the SIMBA biosphere solver (`simba.f90`), not as an external boundary condition override. This ensures the climate feedbacks emerge organically:

1. A binary mask (`deforest_mask.bin`) identifies Congo Basin grid cells
2. At every timestep, SIMBA calculates new vegetation carbon from mortality and NPP
3. For masked cells with `nperturb=1` and `frac_harvest_local=1.0`, all NPP is removed
4. The biophysical fields (albedo, roughness length, stomatal conductance) respond dynamically through SIMBA's internal transfer functions
5. The atmosphere sees the changed surface properties and adjusts moisture recycling, boundary layer dynamics, and radiation

This approach is physically more realistic than directly overwriting albedo or roughness, because it preserves the coupling between carbon stocks and surface energy balance.

---

## T42 Resolution Experiments

A full set of T42 scripts is provided for higher-resolution (~2.8°) experiments. They are functionally identical to the T21 scripts but use different configuration and output directories.

### T42 vs T21 Configuration

| Parameter | T21 | T42 |
|-----------|-----|-----|
| Grid | 32×64 (~5.6°) | 64×128 (~2.8°) |
| Grid cells | 2,048 | 8,192 |
| Timestep | 30 min | 15 min |
| CPUs | 8 | 16 |
| Congo mask cells | 12 (0.6%) | ~48 (0.6%) |

### T42 Scripts

| Script | Purpose | Estimated Runtime |
|--------|---------|-------------------|
| `experiments/burnin_t42.py` | 250-year spin-up | **18–25 hours** (16 cores) |
| `experiments/deforest_100yr_t42.py` | 100-year ctrl vs deforested | **12–18 hours** (2 × 16 cores) |
| `scripts/monitor_burnin_t42.py` | Live decadal visualisation | runs alongside burn-in |

### T42 Output Directories

| Directory | Contents |
|-----------|----------|
| `burnin_t42_restart/` | Equilibrated restart + yearly snapshots |
| `burnin_t42_output/` | Final-year postprocessed climatology |
| `ctrl_t42_100yr_output/` | T42 control experiment output |
| `deforest_t42_100yr_output/` | T42 deforested experiment output |
| `experiments/output_t42_100yr/` | T42 comparison maps |
| `scripts/burnin_t42_viz/` | T42 decadal monitoring maps |

### Quick Start (T42)

```bash
# 1. Compile for T42 (if not already done)
python3 compile.py --resolution T42 --ncpus 16

# 2. Run T42 burn-in (~20 hours)
nohup python3 experiments/burnin_t42.py --years 250 > burnin_t42.log 2>&1 &

# 3. Monitor (optional, in a separate terminal)
python3 scripts/monitor_burnin_t42.py

# 4. After burn-in completes, run the deforestation experiment (~15 hours)
nohup python3 experiments/deforest_100yr_t42.py --years 100 > deforest_t42.log 2>&1 &
```

### Runtime Estimation

The T42 cost relative to T21 scales as:

- **Grid points**: 4× (8192 vs 2048)
- **Timestep halved**: 2× more steps per year (15 min vs 30 min)
- **CPUs doubled**: ~2× speedup (16 vs 8, assuming good MPI scaling)
- **Net factor**: 4 × 2 / 2 = **~4× slower per wall-clock year**

T21 burn-in took 218 min for 250 years (0.87 min/yr). At ~4× that gives **~3.5 min/yr** for T42, or **~875 min (~14.5 hours)** for a 250-year burn-in. With imperfect MPI scaling and spectral transform overhead, expect **18–25 hours** as a conservative estimate on 16 cores.

---

## Known Limitations

1. **No ocean heat transport (Q-flux)**: The slab ocean runs without flux correction (`nfluko=0`), causing multi-decadal hemispheric temperature oscillations. This doesn't affect anomaly analysis (both runs share the same oscillation) but means absolute temperatures aren't Earth-like.

2. **T21 resolution**: The ~5.6° grid is too coarse for regional detail. T42 scripts are provided for ~2.8° resolution experiments.

3. **Single-year postprocessing**: The `model.finalize()` method without `allyears=True` only saves the last year's output. For time-series analysis, either use `allyears=True` or read the per-year `MOST.XXXXX.npz` files from the working directory before cleanup.

4. **Unit conventions**: Pyburn stores precipitation in **m/s** (not kg/m²/s) and surface pressure in **hPa** (not Pa). The visualisation scripts handle these conversions correctly.

---

## Dependencies

- Python 3.10+
- NumPy, Matplotlib, Cartopy
- gfortran, OpenMPI (`libopenmpi-dev`)
- ExoPlaSim (bundled as submodule in `exoplasim/`)

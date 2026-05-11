#!/usr/bin/env python3
"""
Deforestation experiment: 100-year control vs deforested, starting from
an equilibrated burn-in restart state.

Both simulations branch from the same restart file (produced by burnin.py)
so they share identical initial conditions. The deforested run applies
100% NPP harvesting in the Congo Basin via the SIMBA perturbation
framework.

Outputs:
  ctrl_100yr_output/     — 100-year control .npz archive
  deforest_100yr_output/ — 100-year deforested .npz archive
  experiments/output_100yr/ — comparison and seasonal maps

Usage:
    python experiments/deforest_100yr.py [--years 100] [--restart burnin_restart/plasim_restart]
"""
import os
import sys
import shutil
import argparse
import json
import numpy as np
import concurrent.futures

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.masking import make_grid, congo_basin_mask, write_fortran_mask
from lib.config import (TARGET_VARS, RESOLUTION, NCPUS, TIMESTEP, PRECISION,
                         configure_model, configure_postprocessor)
from lib.diagnostics import jja_indices, djf_indices

import exoplasim as exo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'output_100yr')

# Default restart path (from burnin.py output)
DEFAULT_RESTART = os.path.join(BASE_DIR, 'burnin_restart', 'plasim_restart')


def generate_congo_mask(workdir):
    """Generate and write the Congo Basin deforestation mask."""
    lat, lon = make_grid(RESOLUTION)
    mask = congo_basin_mask(lat, lon)
    mask_path = os.path.join(workdir, 'deforest_mask.bin')
    write_fortran_mask(mask, mask_path)
    n_cells = mask.sum()
    print(f"  Congo mask: {n_cells} cells deforested "
          f"({100 * n_cells / mask.size:.1f}% of global grid)")
    return mask


def run_simulation(name, workdir, output_name, years, restart_path,
                   deforest=False):
    """Run a single ExoPlaSim simulation from a restart file.

    Parameters
    ----------
    name : str
        Simulation name.
    workdir : str
        Working directory for the Fortran model.
    output_name : str
        Output directory name.
    years : int
        Number of years to simulate.
    restart_path : str
        Absolute path to the burn-in restart file.
    deforest : bool
        If True, enable deforestation mask.
    """
    print(f"\n{'='*60}")
    print(f"Running: {name} ({'DEFORESTED' if deforest else 'CONTROL'})")
    print(f"  Resolution: {RESOLUTION}, CPUs: {NCPUS}, Years: {years}")
    print(f"  Restart from: {restart_path}")
    print(f"{'='*60}")

    # Clean previous state
    for d in [workdir, output_name]:
        if os.path.exists(d):
            shutil.rmtree(d)

    # Create model
    model = exo.Model(
        workdir=workdir,
        modelname=name,
        resolution=RESOLUTION,
        ncpus=NCPUS,
        precision=PRECISION,
        recompile=False,
    )

    # If deforesting, write the mask file into the working directory
    if deforest:
        generate_congo_mask(workdir)

    # Configure — pass restart file so both sims start from equilibrium
    configure_model(
        model,
        vegetation=True,
        snapshots=0,
        restartfile=restart_path,
        nperturb=1 if deforest else 0,
        ndeforest=deforest,
        frac_harvest_local=1.0 if deforest else 0.0,
    )
    configure_postprocessor(model)

    # Run
    model.run(years=years, crashifbroken=False)
    model.finalize(output_name)

    print(f"  Output saved to {output_name}/")
    return output_name


def run_visualizations(ctrl_output, exp_output, years):
    """Generate standard visualization outputs."""
    from viz.climate_maps import plot_climate_maps
    from viz.biosphere_maps import plot_biosphere_maps
    from viz.comparison_maps import plot_comparison_maps

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    ctrl_npz = os.path.join(ctrl_output, 'control.npz')
    exp_npz = os.path.join(exp_output, 'deforested.npz')

    d = np.load(ctrl_npz)
    nt = d['tas'].shape[0]
    jja = jja_indices(nt)
    djf = djf_indices(nt)

    print(f"\nGenerating visualizations...")
    print(f"  Time steps: {nt}, JJA={jja}, DJF={djf}")

    # Climate maps
    for season_name, indices in [('JJA', jja), ('DJF', djf)]:
        plot_climate_maps(ctrl_npz, f'{season_name} (Control)', indices,
                          os.path.join(OUTPUT_DIR,
                                       f'ctrl_climate_{season_name}.png'))
        plot_climate_maps(exp_npz, f'{season_name} (Deforested)', indices,
                          os.path.join(OUTPUT_DIR,
                                       f'deforest_climate_{season_name}.png'))

        # Biosphere maps
        plot_biosphere_maps(ctrl_npz, f'{season_name} (Control)', indices,
                            os.path.join(OUTPUT_DIR,
                                         f'ctrl_biosphere_{season_name}.png'))
        plot_biosphere_maps(exp_npz, f'{season_name} (Deforested)', indices,
                            os.path.join(OUTPUT_DIR,
                                         f'deforest_biosphere_{season_name}.png'))

        # Comparison/anomaly maps
        plot_comparison_maps(ctrl_npz, exp_npz, season_name, indices,
                             os.path.join(OUTPUT_DIR,
                                          f'comparison_{season_name}.png'))

    print(f"\nAll visualizations saved to {OUTPUT_DIR}/")


def main():
    parser = argparse.ArgumentParser(
        description='100-year deforestation experiment from burn-in restart')
    parser.add_argument('--years', type=int, default=100,
                        help='Simulation years (default: 100)')
    parser.add_argument('--restart', type=str, default=DEFAULT_RESTART,
                        help='Path to burn-in restart file')
    args = parser.parse_args()

    restart_path = os.path.abspath(args.restart)
    if not os.path.exists(restart_path):
        print(f"ERROR: Restart file not found: {restart_path}")
        print("Run experiments/burnin.py first to generate the restart state.")
        sys.exit(1)

    print("=" * 60)
    print("DEFORESTATION EXPERIMENT — 100-YEAR FROM BURN-IN")
    print("=" * 60)
    print(f"Restart file: {restart_path}")
    print(f"Years: {args.years}")
    print("NOTE: Run compile.py first if Fortran source has changed.")

    ctrl_workdir = os.path.join(BASE_DIR, 'work_ctrl_100yr')
    exp_workdir = os.path.join(BASE_DIR, 'work_deforest_100yr')
    ctrl_output = 'ctrl_100yr_output'
    exp_output = 'deforest_100yr_output'

    # Run control and deforested in parallel
    print("Launching control and deforested simulations in parallel...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as executor:
        f_ctrl = executor.submit(
            run_simulation, 'control', ctrl_workdir, ctrl_output,
            args.years, restart_path, False)
        f_exp = executor.submit(
            run_simulation, 'deforested', exp_workdir, exp_output,
            args.years, restart_path, True)

        ctrl_dir = f_ctrl.result()
        exp_dir = f_exp.result()

    # Generate visualizations
    run_visualizations(ctrl_dir, exp_dir, args.years)

    # Validation
    print("\n" + "=" * 60)
    print("VALIDATION")
    print("=" * 60)
    ctrl = np.load(os.path.join(ctrl_dir, 'control.npz'))
    exp = np.load(os.path.join(exp_dir, 'deforested.npz'))

    lat, lon = make_grid(RESOLUTION)
    mask = congo_basin_mask(lat, lon)

    for var in ['vegplantc', 'vegnpp', 'dforest', 'tas']:
        if var in ctrl.files and var in exp.files:
            ctrl_mean = np.mean(ctrl[var], axis=0)
            exp_mean = np.mean(exp[var], axis=0)
            ctrl_congo = ctrl_mean[mask].mean()
            exp_congo = exp_mean[mask].mean()
            anomaly = exp_congo - ctrl_congo
            print(f"  {var:12s} — Congo mean:  "
                  f"control={ctrl_congo:.6f}  "
                  f"deforested={exp_congo:.6f}  "
                  f"anomaly={anomaly:+.6f}")

    print("\n100-year deforestation experiment complete.")


if __name__ == '__main__':
    main()

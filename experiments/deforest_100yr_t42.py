#!/usr/bin/env python3
"""
T42 Deforestation experiment: 100-year control vs deforested at T42 resolution.

Starts from the T42 burn-in restart. Runs both simulations in parallel
(16 CPUs each, so 32 total).

Outputs:
  ctrl_t42_100yr_output/     — control .npz archive
  deforest_t42_100yr_output/ — deforested .npz archive
  experiments/output_t42_100yr/ — comparison maps

Usage:
    python experiments/deforest_100yr_t42.py [--years 100] [--restart burnin_t42_restart/plasim_restart]

Estimated runtime: ~12–18 hours on 32 cores (2 × 16).
"""
import os
import sys
import shutil
import argparse
import numpy as np
import concurrent.futures

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.masking import make_grid, congo_basin_mask, write_fortran_mask
from lib.config_t42 import (RESOLUTION, NCPUS, TIMESTEP, PRECISION,
                              configure_model, configure_postprocessor)
from lib.diagnostics import jja_indices, djf_indices

import exoplasim as exo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          'output_t42_100yr')

DEFAULT_RESTART = os.path.join(BASE_DIR, 'burnin_t42_restart', 'plasim_restart')


def generate_congo_mask(workdir):
    """Generate and write the Congo Basin deforestation mask at T42."""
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
    """Run a single T42 ExoPlaSim simulation from a restart file."""
    print(f"\n{'='*60}")
    print(f"Running: {name} ({'DEFORESTED' if deforest else 'CONTROL'})")
    print(f"  Resolution: {RESOLUTION}, CPUs: {NCPUS}, Years: {years}")
    print(f"  Restart from: {restart_path}")
    print(f"{'='*60}")

    for d in [workdir, output_name]:
        if os.path.exists(d):
            shutil.rmtree(d)

    model = exo.Model(
        workdir=workdir,
        modelname=name,
        resolution=RESOLUTION,
        ncpus=NCPUS,
        precision=PRECISION,
        recompile=False,
    )

    if deforest:
        generate_congo_mask(workdir)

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

    ctrl_npz = os.path.join(ctrl_output, 'control_t42.npz')
    exp_npz = os.path.join(exp_output, 'deforested_t42.npz')

    d = np.load(ctrl_npz)
    nt = d['tas'].shape[0]
    jja = jja_indices(nt)
    djf = djf_indices(nt)

    print(f"\nGenerating T42 visualizations...")
    print(f"  Time steps: {nt}, JJA={jja}, DJF={djf}")

    for season_name, indices in [('JJA', jja), ('DJF', djf)]:
        plot_climate_maps(ctrl_npz, f'{season_name} T42 (Control)', indices,
                          os.path.join(OUTPUT_DIR,
                                       f'ctrl_climate_{season_name}.png'))
        plot_climate_maps(exp_npz, f'{season_name} T42 (Deforested)', indices,
                          os.path.join(OUTPUT_DIR,
                                       f'deforest_climate_{season_name}.png'))
        plot_biosphere_maps(ctrl_npz, f'{season_name} T42 (Control)', indices,
                            os.path.join(OUTPUT_DIR,
                                         f'ctrl_biosphere_{season_name}.png'))
        plot_biosphere_maps(exp_npz, f'{season_name} T42 (Deforested)', indices,
                            os.path.join(OUTPUT_DIR,
                                         f'deforest_biosphere_{season_name}.png'))
        plot_comparison_maps(ctrl_npz, exp_npz, season_name, indices,
                             os.path.join(OUTPUT_DIR,
                                          f'comparison_{season_name}.png'))

    print(f"\nAll T42 visualizations saved to {OUTPUT_DIR}/")


def main():
    parser = argparse.ArgumentParser(
        description='T42 100-year deforestation experiment from burn-in restart')
    parser.add_argument('--years', type=int, default=100,
                        help='Simulation years (default: 100)')
    parser.add_argument('--restart', type=str, default=DEFAULT_RESTART,
                        help='Path to T42 burn-in restart file')
    args = parser.parse_args()

    restart_path = os.path.abspath(args.restart)
    if not os.path.exists(restart_path):
        print(f"ERROR: Restart file not found: {restart_path}")
        print("Run experiments/burnin_t42.py first.")
        sys.exit(1)

    print("=" * 60)
    print("T42 DEFORESTATION EXPERIMENT — 100-YEAR FROM BURN-IN")
    print("=" * 60)
    print(f"Restart file: {restart_path}")
    print(f"Years: {args.years}")

    ctrl_workdir = os.path.join(BASE_DIR, 'work_ctrl_t42_100yr')
    exp_workdir = os.path.join(BASE_DIR, 'work_deforest_t42_100yr')
    ctrl_output = 'ctrl_t42_100yr_output'
    exp_output = 'deforest_t42_100yr_output'

    print("Launching T42 control and deforested simulations in parallel...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as executor:
        f_ctrl = executor.submit(
            run_simulation, 'control_t42', ctrl_workdir, ctrl_output,
            args.years, restart_path, False)
        f_exp = executor.submit(
            run_simulation, 'deforested_t42', exp_workdir, exp_output,
            args.years, restart_path, True)

        ctrl_dir = f_ctrl.result()
        exp_dir = f_exp.result()

    run_visualizations(ctrl_dir, exp_dir, args.years)

    # Validation
    print("\n" + "=" * 60)
    print("VALIDATION")
    print("=" * 60)
    ctrl = np.load(os.path.join(ctrl_dir, 'control_t42.npz'))
    exp = np.load(os.path.join(exp_dir, 'deforested_t42.npz'))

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

    print("\nT42 100-year deforestation experiment complete.")


if __name__ == '__main__':
    main()

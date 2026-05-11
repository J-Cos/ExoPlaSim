#!/usr/bin/env python3
"""
Quick test: idealised Congo deforestation experiment (1-year validation).

Runs two T42 ExoPlaSim simulations side by side:
  1. Control:     standard Earth with SIMBA biosphere
  2. Deforested:  same, but with dcveg/dcsoil zeroed in the Congo Basin

This validates the full pipeline:
  - Fortran recompilation with the modified SIMBA
  - Congo mask generation and binary file I/O
  - Model configuration and execution
  - Post-processing and visualization

Usage:
    python experiments/quick_test.py [--years N]
"""
import os
import sys
import shutil
import argparse
import numpy as np

# Ensure we can import from lib/ and viz/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.masking import make_grid, congo_basin_mask, write_fortran_mask
from lib.config import (TARGET_VARS, RESOLUTION, NCPUS, TIMESTEP, PRECISION,
                        configure_model, configure_postprocessor)
from lib.diagnostics import jja_indices, djf_indices

# Lazy import exoplasim (it's slow to load)
import exoplasim as exo


OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output')


def generate_congo_mask(workdir):
    """Generate and write the Congo Basin deforestation mask binary file.

    Parameters
    ----------
    workdir : str
        Model working directory where deforest_mask.bin will be placed.

    Returns
    -------
    mask : ndarray
        The 2D mask array.
    """
    lat, lon = make_grid(RESOLUTION)
    mask = congo_basin_mask(lat, lon)
    mask_path = os.path.join(workdir, 'deforest_mask.bin')
    write_fortran_mask(mask, mask_path)
    n_cells = mask.sum()
    print(f"  Congo mask: {n_cells} cells deforested "
          f"({100 * n_cells / mask.size:.1f}% of global grid)")
    return mask


def run_simulation(name, workdir, years, deforest=False):
    """Run a single ExoPlaSim simulation.

    Parameters
    ----------
    name : str
        Simulation name (used for output directory).
    workdir : str
        Working directory for the Fortran model.
    years : int
        Number of years to simulate.
    deforest : bool
        If True, enable deforestation mask.

    Returns
    -------
    output_dir : str
        Path to the output directory containing the .npz archive.
    """
    print(f"\n{'='*60}")
    print(f"Running: {name} ({'DEFORESTED' if deforest else 'CONTROL'})")
    print(f"  Resolution: {RESOLUTION}, CPUs: {NCPUS}, Years: {years}")
    print(f"{'='*60}")

    output_name = f"{name}_output"

    # Clean previous run
    for d in [workdir, output_name]:
        if os.path.exists(d):
            shutil.rmtree(d)

    # Create model — recompile=False (pre-compiled synthetically in main)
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

    # Configure
    # Configure — pass perturbation params for deforested runs
    configure_model(model, vegetation=True, snapshots=0,
                    nperturb=1 if deforest else 0,
                    ndeforest=deforest,
                    frac_harvest_local=1.0 if deforest else 0.0)
    configure_postprocessor(model)

    # Run
    model.run(years=years, crashifbroken=False)
    model.finalize(output_name)

    print(f"  Output saved to {output_name}/")
    return output_name


def run_visualizations(ctrl_output, exp_output, years):
    """Generate standard visualization outputs.

    Parameters
    ----------
    ctrl_output, exp_output : str
        Paths to control and experiment output directories.
    years : int
        Number of years simulated (for metadata).
    """
    from viz.climate_maps import plot_climate_maps
    from viz.biosphere_maps import plot_biosphere_maps
    from viz.comparison_maps import plot_comparison_maps

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    ctrl_npz = os.path.join(ctrl_output, 'control.npz')
    exp_npz = os.path.join(exp_output, 'deforested.npz')

    # Get season indices
    d = np.load(ctrl_npz)
    nt = d['tas'].shape[0]
    jja = jja_indices(nt)
    djf = djf_indices(nt)

    print(f"\nGenerating visualizations...")
    print(f"  Time steps: {nt}, JJA={jja}, DJF={djf}")

    # Climate maps
    plot_climate_maps(ctrl_npz, 'JJA (Control)', jja,
                      os.path.join(OUTPUT_DIR, 'ctrl_climate_JJA.png'))
    plot_climate_maps(exp_npz, 'JJA (Deforested)', jja,
                      os.path.join(OUTPUT_DIR, 'deforest_climate_JJA.png'))

    # Biosphere maps
    plot_biosphere_maps(ctrl_npz, 'JJA (Control)', jja,
                        os.path.join(OUTPUT_DIR, 'ctrl_biosphere_JJA.png'))
    plot_biosphere_maps(exp_npz, 'JJA (Deforested)', jja,
                        os.path.join(OUTPUT_DIR, 'deforest_biosphere_JJA.png'))

    # Comparison/anomaly maps
    plot_comparison_maps(ctrl_npz, exp_npz, 'JJA', jja,
                         os.path.join(OUTPUT_DIR, 'comparison_JJA.png'))

    print(f"\nAll visualizations saved to {OUTPUT_DIR}/")


def main():
    parser = argparse.ArgumentParser(description='Quick test: Congo deforestation')
    parser.add_argument('--years', type=int, default=1,
                        help='Simulation years (default: 1)')
    args = parser.parse_args()

    print("=" * 60)
    print("IDEALISED DEFORESTATION EXPERIMENT — QUICK TEST")
    print("=" * 60)
    print("NOTE: Run compile.py first if Fortran source has changed.")

    import concurrent.futures
    print("Launching control and deforested simulations in parallel...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as executor:
        f_ctrl = executor.submit(run_simulation, 'control', 'work_control', args.years, False)
        f_exp = executor.submit(run_simulation, 'deforested', 'work_deforested', args.years, True)
        
        ctrl_dir = f_ctrl.result()
        exp_dir = f_exp.result()

    # Generate visualizations
    run_visualizations(ctrl_dir, exp_dir, args.years)

    # Validation: check deforestation worked
    print("\n" + "=" * 60)
    print("VALIDATION")
    print("=" * 60)
    ctrl = np.load(os.path.join(ctrl_dir, 'control.npz'))
    exp = np.load(os.path.join(exp_dir, 'deforested.npz'))

    lat, lon = make_grid(RESOLUTION)
    mask = congo_basin_mask(lat, lon)

    for var in ['vegplantc', 'vegnpp', 'vegf']:
        if var in ctrl.files and var in exp.files:
            ctrl_mean = np.mean(ctrl[var], axis=0)
            exp_mean = np.mean(exp[var], axis=0)
            ctrl_congo = ctrl_mean[mask].mean()
            exp_congo = exp_mean[mask].mean()
            print(f"  {var:12s} — Congo mean:  control={ctrl_congo:.6f}"
                  f"  deforested={exp_congo:.6f}")

    print("\nQuick test complete.")


if __name__ == '__main__':
    main()

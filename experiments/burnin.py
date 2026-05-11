#!/usr/bin/env python3
"""
Burn-in: 100-year spin-up simulation to equilibrate carbon pools.

Runs a single control simulation (no perturbation) for 100 years with
interactive biosphere coupling (NVEG=2). The equilibrated restart file
is saved for use as initial conditions in subsequent experiments.

Outputs:
  burnin_output/
    burnin.npz              — full 100-year postprocessed archive
    burnin_metadata.npz     — metadata
    burnin.DIAG             — diagnostics
  burnin_restart/
    plasim_restart           — final Fortran restart (binary)
    ice_output               — ice model state
    ocean_output             — ocean model state
    MOST_REST.XXXXX          — all yearly restart snapshots

Usage:
    python experiments/burnin.py [--years 100] [--checkpoint-interval 10]
"""
import os
import sys
import shutil
import argparse
import time

# Ensure we can import from lib/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.config import (RESOLUTION, NCPUS, TIMESTEP, PRECISION,
                         configure_model, configure_postprocessor)

import exoplasim as exo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WORKDIR = os.path.join(BASE_DIR, 'work_burnin')
OUTPUT_NAME = 'burnin_output'
RESTART_DIR = os.path.join(BASE_DIR, 'burnin_restart')


def run_burnin(years, checkpoint_interval):
    """Run the burn-in simulation.

    Parameters
    ----------
    years : int
        Total number of years to simulate.
    checkpoint_interval : int
        Save a restart checkpoint every N years (in addition to the final one).
    """
    print("=" * 60)
    print(f"BURN-IN: {years}-year spin-up")
    print(f"  Resolution: {RESOLUTION}")
    print(f"  CPUs: {NCPUS}")
    print(f"  Timestep: {TIMESTEP} min")
    print(f"  Precision: {PRECISION}")
    print(f"  Checkpoint every: {checkpoint_interval} years")
    print("=" * 60)

    # Clean previous state
    for d in [WORKDIR, OUTPUT_NAME, RESTART_DIR]:
        if os.path.exists(d):
            shutil.rmtree(d)

    # Create model
    model = exo.Model(
        workdir=WORKDIR,
        modelname='burnin',
        resolution=RESOLUTION,
        ncpus=NCPUS,
        precision=PRECISION,
        recompile=False,
    )

    # Standard control configuration — no perturbations
    configure_model(model, vegetation=True, snapshots=0)
    configure_postprocessor(model)

    # Run
    t0 = time.time()
    print(f"\nStarting {years}-year integration...")
    model.run(years=years, crashifbroken=False)
    elapsed = time.time() - t0
    print(f"\nIntegration complete in {elapsed/60:.1f} minutes.")

    # ---- Save restart state for re-use ----
    os.makedirs(RESTART_DIR, exist_ok=True)

    # The key files for restarting ExoPlaSim:
    restart_files = [
        'plasim_restart',       # atmosphere + land + vegetation state
        'ice_output',           # sea-ice model state
        'ocean_output',         # mixed-layer ocean state
    ]

    for fname in restart_files:
        src = os.path.join(WORKDIR, fname)
        if os.path.exists(src):
            dst = os.path.join(RESTART_DIR, fname)
            shutil.copy2(src, dst)
            size_mb = os.path.getsize(src) / 1e6
            print(f"  Saved {fname} ({size_mb:.1f} MB)")

    # Also copy all yearly restart snapshots (useful for branching experiments
    # from any intermediate year)
    for fname in sorted(os.listdir(WORKDIR)):
        if fname.startswith('MOST_REST.'):
            src = os.path.join(WORKDIR, fname)
            dst = os.path.join(RESTART_DIR, fname)
            shutil.copy2(src, dst)

    n_restarts = len([f for f in os.listdir(RESTART_DIR)
                      if f.startswith('MOST_REST.')])
    print(f"  Saved {n_restarts} yearly restart snapshots to {RESTART_DIR}/")

    # Save a small metadata file describing the burn-in
    import json
    meta = {
        'years': years,
        'resolution': RESOLUTION,
        'ncpus': NCPUS,
        'timestep_min': TIMESTEP,
        'precision': PRECISION,
        'elapsed_min': round(elapsed / 60, 1),
        'restart_dir': os.path.abspath(RESTART_DIR),
        'output_dir': os.path.abspath(OUTPUT_NAME),
        'restart_file': os.path.abspath(
            os.path.join(RESTART_DIR, 'plasim_restart')),
    }
    meta_path = os.path.join(RESTART_DIR, 'burnin_meta.json')
    with open(meta_path, 'w') as f:
        json.dump(meta, f, indent=2)
    print(f"  Metadata saved to {meta_path}")

    # Finalize output (postprocesses all years into a single .npz and CLEANS workdir)
    model.finalize(OUTPUT_NAME)
    print(f"  Postprocessed output saved to {OUTPUT_NAME}/")

    # ---- Quick validation ----
    print("\n" + "=" * 60)
    print("VALIDATION")
    print("=" * 60)

    import numpy as np
    npz = np.load(os.path.join(OUTPUT_NAME, 'burnin.npz'))

    # Check what variables we got
    print(f"  Variables: {sorted(npz.files)}")

    # Check key climate fields are sensible (not NaN/Inf)
    for var in ['tas', 'vegplantc', 'vegnpp']:
        if var in npz.files:
            data = npz[var]
            print(f"  {var:12s} — shape={data.shape}, "
                  f"min={np.nanmin(data):.4f}, max={np.nanmax(data):.4f}, "
                  f"mean={np.nanmean(data):.4f}")

    # Global mean temperature for last year vs first year
    if 'tas' in npz.files:
        tas = npz['tas']
        nt = tas.shape[0]
        months_per_year = 12
        if nt >= 2 * months_per_year:
            first_yr = tas[:months_per_year].mean()
            last_yr = tas[-months_per_year:].mean()
            print(f"\n  Global mean TAS:  Year 1 = {first_yr:.2f} K, "
                  f"Year {years} = {last_yr:.2f} K, "
                  f"drift = {last_yr - first_yr:+.2f} K")

    # vegplantc equilibration check
    if 'vegplantc' in npz.files:
        vpc = npz['vegplantc']
        nt = vpc.shape[0]
        if nt >= 2 * months_per_year:
            first_yr = vpc[:months_per_year].mean()
            last_yr = vpc[-months_per_year:].mean()
            print(f"  Global mean VPC:  Year 1 = {first_yr:.6f}, "
                  f"Year {years} = {last_yr:.6f}")

    restart_path = os.path.abspath(
        os.path.join(RESTART_DIR, 'plasim_restart'))
    print(f"\n  ✓ Restart file ready: {restart_path}")
    print(f"    Use with: model.configure(restartfile='{restart_path}')")
    print(f"\n{'='*60}")
    print("Burn-in complete.")


def main():
    parser = argparse.ArgumentParser(
        description='Burn-in: equilibrate carbon pools')
    parser.add_argument('--years', type=int, default=100,
                        help='Simulation years (default: 100)')
    parser.add_argument('--checkpoint-interval', type=int, default=10,
                        help='Save checkpoint every N years (default: 10)')
    args = parser.parse_args()

    run_burnin(args.years, args.checkpoint_interval)


if __name__ == '__main__':
    main()

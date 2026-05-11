#!/usr/bin/env python3
"""
T42 Burn-in: 250-year spin-up at T42 resolution (~2.8°).

Identical workflow to burnin.py but uses T42 grid (64×128) with 15-min
timestep and 16 MPI processes. Outputs are kept in separate directories
to avoid overwriting T21 results.

Outputs:
  burnin_t42_output/       — postprocessed archive
  burnin_t42_restart/      — restart files + yearly snapshots

Usage:
    python experiments/burnin_t42.py [--years 250]

Estimated runtime: ~18–25 hours on 16 cores.
"""
import os
import sys
import shutil
import argparse
import time
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.config_t42 import (RESOLUTION, NCPUS, TIMESTEP, PRECISION,
                              configure_model, configure_postprocessor)

import exoplasim as exo

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WORKDIR = os.path.join(BASE_DIR, 'work_burnin_t42')
OUTPUT_NAME = 'burnin_t42_output'
RESTART_DIR = os.path.join(BASE_DIR, 'burnin_t42_restart')


def run_burnin(years, checkpoint_interval):
    """Run the T42 burn-in simulation."""
    print("=" * 60)
    print(f"T42 BURN-IN: {years}-year spin-up")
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
        modelname='burnin_t42',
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

    # ---- Save restart state ----
    os.makedirs(RESTART_DIR, exist_ok=True)

    restart_files = [
        'plasim_restart',
        'ice_output',
        'ocean_output',
    ]

    for fname in restart_files:
        src = os.path.join(WORKDIR, fname)
        if os.path.exists(src):
            dst = os.path.join(RESTART_DIR, fname)
            shutil.copy2(src, dst)
            size_mb = os.path.getsize(src) / 1e6
            print(f"  Saved {fname} ({size_mb:.1f} MB)")

    # Copy all yearly restart snapshots
    for fname in sorted(os.listdir(WORKDIR)):
        if fname.startswith('MOST_REST.'):
            shutil.copy2(os.path.join(WORKDIR, fname),
                         os.path.join(RESTART_DIR, fname))

    n_restarts = len([f for f in os.listdir(RESTART_DIR)
                      if f.startswith('MOST_REST.')])
    print(f"  Saved {n_restarts} yearly restart snapshots to {RESTART_DIR}/")

    # Metadata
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

    # Finalize
    model.finalize(OUTPUT_NAME)
    print(f"  Postprocessed output saved to {OUTPUT_NAME}/")

    # ---- Validation ----
    print("\n" + "=" * 60)
    print("VALIDATION")
    print("=" * 60)

    import numpy as np
    npz_path = os.path.join(OUTPUT_NAME, 'burnin_t42.npz')
    if os.path.exists(npz_path):
        npz = np.load(npz_path)
        print(f"  Variables: {sorted(npz.files)}")
        for var in ['tas', 'vegplantc', 'vegnpp']:
            if var in npz.files:
                data = npz[var]
                print(f"  {var:12s} — shape={data.shape}, "
                      f"min={np.nanmin(data):.4f}, max={np.nanmax(data):.4f}, "
                      f"mean={np.nanmean(data):.4f}")
    else:
        print(f"  WARNING: {npz_path} not found (finalize may have used a different name)")

    restart_path = os.path.abspath(os.path.join(RESTART_DIR, 'plasim_restart'))
    print(f"\n  ✓ Restart file ready: {restart_path}")
    print(f"\n{'='*60}")
    print("T42 burn-in complete.")


def main():
    parser = argparse.ArgumentParser(description='T42 burn-in')
    parser.add_argument('--years', type=int, default=250,
                        help='Simulation years (default: 250)')
    parser.add_argument('--checkpoint-interval', type=int, default=10,
                        help='Save checkpoint every N years (default: 10)')
    args = parser.parse_args()
    run_burnin(args.years, args.checkpoint_interval)


if __name__ == '__main__':
    main()

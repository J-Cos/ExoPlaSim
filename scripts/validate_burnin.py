#!/usr/bin/env python3
"""Validate the burn-in output and restart files."""
import os, sys, json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESTART_DIR = os.path.join(BASE, 'burnin_restart')
OUTPUT_DIR = os.path.join(BASE, 'burnin_output')

def main():
    print("=" * 60)
    print("BURN-IN VALIDATION")
    print("=" * 60)

    # 1. Check restart metadata
    meta_path = os.path.join(RESTART_DIR, 'burnin_meta.json')
    if os.path.exists(meta_path):
        with open(meta_path) as f:
            meta = json.load(f)
        print(f"\nMetadata:")
        for k, v in meta.items():
            print(f"  {k}: {v}")
    else:
        print("WARNING: burnin_meta.json not found")

    # 2. Check restart file exists
    restart = os.path.join(RESTART_DIR, 'plasim_restart')
    print(f"\nRestart file: {'PRESENT' if os.path.exists(restart) else 'MISSING'}")
    if os.path.exists(restart):
        print(f"  Size: {os.path.getsize(restart) / 1e6:.1f} MB")

    # 3. Count yearly snapshots
    snapshots = [f for f in os.listdir(RESTART_DIR) if f.startswith('MOST_REST.')]
    print(f"  Yearly snapshots: {len(snapshots)}")

    # 4. Validate postprocessed output
    npz_path = os.path.join(OUTPUT_DIR, 'burnin.npz')
    if not os.path.exists(npz_path):
        print(f"\nERROR: {npz_path} not found")
        return

    d = np.load(npz_path)
    print(f"\nPostprocessed output:")
    print(f"  Variables: {sorted(d.files)}")

    tas = d['tas']
    nt = tas.shape[0]
    months_per_year = 12
    n_years = nt // months_per_year
    print(f"  Time steps: {nt} ({n_years} years)")

    # First vs last year
    first_yr = tas[:months_per_year].mean()
    last_yr = tas[-months_per_year:].mean()
    print(f"\n  Global mean TAS:")
    print(f"    Year 1:   {first_yr:.2f} K ({first_yr - 273.15:.2f} °C)")
    print(f"    Year {n_years}: {last_yr:.2f} K ({last_yr - 273.15:.2f} °C)")
    print(f"    Drift:    {last_yr - first_yr:+.2f} K")

    if 'vegplantc' in d.files:
        vpc = d['vegplantc']
        first_vpc = vpc[:months_per_year].mean()
        last_vpc = vpc[-months_per_year:].mean()
        print(f"\n  Global mean vegplantc:")
        print(f"    Year 1:   {first_vpc:.6f} kg C m⁻²")
        print(f"    Year {n_years}: {last_vpc:.6f} kg C m⁻²")

    if 'pr' in d.files:
        pr = d['pr']
        first_pr = pr[:months_per_year].mean() * 86400 * 365.25
        last_pr = pr[-months_per_year:].mean() * 86400 * 365.25
        print(f"\n  Global mean precipitation:")
        print(f"    Year 1:   {first_pr:.1f} mm/yr")
        print(f"    Year {n_years}: {last_pr:.1f} mm/yr")

    print(f"\n{'='*60}")
    print("Validation complete.")
    print(f"Restart file ready at: {os.path.abspath(restart)}")

if __name__ == '__main__':
    main()

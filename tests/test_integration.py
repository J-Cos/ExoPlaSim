#!/usr/bin/env python3
"""
Integration test for the ExoPlaSim perturbation framework.

Runs control and deforested T42 simulations IN PARALLEL, then validates
that vegf ≈ 0 and vegplantc = 0 in deforested Congo Basin cells.

Usage: python tests/test_integration.py
Prereq: python compile.py
Runtime: ~10-15 min (parallel on 8 cores total)
"""
import os
import sys
import shutil
import numpy as np
import concurrent.futures

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.masking import make_t42_grid, congo_basin_mask, write_fortran_mask
from lib.config import RESOLUTION, NCPUS, configure_model, configure_postprocessor
import exoplasim as exo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


def clean(*dirs):
    for d in dirs:
        for suffix in ['', '_crashed']:
            p = d + suffix
            if os.path.exists(p):
                shutil.rmtree(p)


def run_one(name, workdir, outdir, deforest=False):
    """Run one simulation. Called in a subprocess."""
    clean(workdir, outdir, name)

    model = exo.Model(workdir=workdir, modelname=name,
                      resolution=RESOLUTION, ncpus=NCPUS,
                      precision=PRECISION, recompile=False)

    if deforest:
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon)
        write_fortran_mask(mask, os.path.join(workdir, 'deforest_mask.bin'))
        print(f"  [{name}] Wrote Congo mask: {mask.sum()} cells")

    configure_model(model, vegetation=True, snapshots=0,
                    nperturb=1 if deforest else 0,
                    ndeforest=deforest,
                    frac_harvest_local=1.0 if deforest else 0.0)
    configure_postprocessor(model)

    print(f"  [{name}] Starting 1-year simulation...")
    model.run(years=1, crashifbroken=True)
    model.finalize(outdir)
    print(f"  [{name}] Done.")
    return os.path.join(outdir, f'{name}.npz')


def main():
    lat, lon = make_t42_grid()
    mask = congo_basin_mask(lat, lon)

    print("=" * 50)
    print("INTEGRATION TEST: Parallel control + deforested")
    print("=" * 50)

    # Run both in parallel (4 cores each = 8 total)
    with concurrent.futures.ProcessPoolExecutor(max_workers=2) as ex:
        f_ctrl = ex.submit(run_one, 'ctrl', 'inttest_ctrl_wd',
                           'inttest_ctrl_out', False)
        f_def = ex.submit(run_one, 'defst', 'inttest_def_wd',
                          'inttest_def_out', True)
        ctrl_npz = f_ctrl.result()
        def_npz = f_def.result()

    # Validate control
    ctrl = np.load(ctrl_npz)
    ctrl_vegf = np.mean(ctrl['dforest'], axis=0)[mask].mean()
    ctrl_vegpc = np.mean(ctrl['vegplantc'], axis=0)[mask].mean()

    # Validate deforested
    exp = np.load(def_npz)
    def_vegf = np.mean(exp['dforest'], axis=0)[mask].mean()
    def_vegpc = np.mean(exp['vegplantc'], axis=0)[mask].mean()

    # Print results
    print("\n" + "=" * 50)
    print("RESULTS")
    print("=" * 50)
    print(f"  Control:     dforest={ctrl_vegf:.4f}  vegplantc={ctrl_vegpc:.6f}")
    print(f"  Deforested:  dforest={def_vegf:.4f}  vegplantc={def_vegpc:.6f}")
    print(f"  Δdforest:    {def_vegf - ctrl_vegf:+.4f}")
    print(f"  Δvegplantc:  {def_vegpc - ctrl_vegpc:+.6f}")

    # Assertions
    assert def_vegpc < 0.001, f"FAIL: vegplantc={def_vegpc} (expected ~0)"
    assert def_vegf < 0.05, f"FAIL: vegf={def_vegf} (expected ~0)"

    print("\n✓ All integration tests passed!")

    # Cleanup
    clean('inttest_ctrl_wd', 'inttest_ctrl_out',
          'inttest_def_wd', 'inttest_def_out', 'ctrl', 'defst')


if __name__ == '__main__':
    main()

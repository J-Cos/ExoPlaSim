#!/usr/bin/env python3
"""Monitor the T42 burn-in, generating maps every 10 simulated years."""
import os
import sys
import time
import glob

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.diagnostics import jja_indices
from viz.climate_maps import plot_climate_maps
from viz.biosphere_maps import plot_biosphere_maps

WORKDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       '..', 'work_burnin_t42')
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      'burnin_t42_viz')

os.makedirs(OUTDIR, exist_ok=True)


def monitor():
    print("Monitoring work_burnin_t42/ for every 10th year...")
    processed_decades = set()

    while True:
        npz_files = glob.glob(os.path.join(WORKDIR, "MOST.*.npz"))
        npz_files = [f for f in npz_files if 'metadata' not in f]
        completed_years = len(npz_files)

        max_decade = completed_years // 10

        for d in range(1, max_decade + 1):
            if d not in processed_decades:
                target_year = (d * 10) - 1
                target_file = os.path.join(WORKDIR,
                                           f"MOST.{target_year:05d}.npz")

                if os.path.exists(target_file):
                    print(f"Generating decade {d} "
                          f"(Year {target_year}) maps...")
                    try:
                        jja = [5, 6, 7]
                        c_out = os.path.join(
                            OUTDIR,
                            f'climate_yr{target_year}_JJA.png')
                        b_out = os.path.join(
                            OUTDIR,
                            f'biosphere_yr{target_year}_JJA.png')

                        if not os.path.exists(c_out):
                            plot_climate_maps(
                                target_file,
                                f'T42 Burn-in Year {target_year} (JJA)',
                                jja, c_out)
                        if not os.path.exists(b_out):
                            plot_biosphere_maps(
                                target_file,
                                f'T42 Burn-in Year {target_year} (JJA)',
                                jja, b_out)

                        processed_decades.add(d)
                    except Exception as e:
                        print(f"Error generating plots: {e}")

        if completed_years >= 250:
            print("Reached 250 years. Monitor exiting.")
            break

        time.sleep(30)


if __name__ == '__main__':
    monitor()

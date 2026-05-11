#!/usr/bin/env python3
"""
Full orchestrator for the idealised Congo deforestation experiment.

Runs large ensembles of Control vs Deforested simulations in parallel,
utilizing all available CPU cores.

Usage:
    python experiments/idealised_deforestation.py --years 50 --ensemble 5 --max-workers 8
"""
import os
import sys
import argparse
import concurrent.futures

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.config import NCPUS
from experiments.quick_test import run_simulation, run_visualizations

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--years', type=int, default=10,
                        help='Years to simulate per run')
    parser.add_argument('--ensemble', type=int, default=1,
                        help='Number of ensemble members per scenario')
    parser.add_argument('--cores-per-run', type=int, default=4,
                        help='MPI cores per simulation')
    parser.add_argument('--max-workers', type=int, default=8, 
                        help='Max parallel runs (e.g. 32 cores / 4 MPI cores = 8 max workers)')
    args = parser.parse_args()

    # Modify global config for this orchestrator
    import lib.config
    lib.config.NCPUS = args.cores_per_run

    print("=" * 60)
    print(f"FULL EXPERIMENT ORCHESTRATOR")
    print(f"Ensemble size: {args.ensemble}, Years: {args.years}")
    print(f"Running up to {args.max_workers} simulations simultaneously...")
    print("=" * 60)

    # Prepare tasks
    tasks = []
    for i in range(args.ensemble):
        tasks.append(('control', f'run_ctrl_{i}', f'work_ctrl_{i}', args.years, False))
        tasks.append(('deforested', f'run_def_{i}', f'work_def_{i}', args.years, True))

    output_dirs = {'control': [], 'deforested': []}

    # Execute in parallel
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.max_workers) as executor:
        future_to_task = {}
        for task in tasks:
            sim_type, name, workdir, years, deforest = task
            future = executor.submit(run_simulation, name, workdir, years, deforest)
            future_to_task[future] = (sim_type, name)

        for future in concurrent.futures.as_completed(future_to_task):
            sim_type, name = future_to_task[future]
            try:
                out_dir = future.result()
                output_dirs[sim_type].append(out_dir)
                print(f"[{name}] Completed successfully. Output in {out_dir}")
            except Exception as exc:
                print(f"[{name}] Generated an exception: {exc}")

    print("\nAll simulations completed.")
    
    # If ensemble == 1, we can run the standard visualization directly
    if args.ensemble == 1 and len(output_dirs['control']) == 1 and len(output_dirs['deforested']) == 1:
        run_visualizations(output_dirs['control'][0], output_dirs['deforested'][0], args.years)
    else:
        print("Ensemble analysis visualizations should be run using a separate ensemble analysis script.")


if __name__ == '__main__':
    main()

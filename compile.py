#!/usr/bin/env python3
"""
Compile the modified ExoPlaSim Fortran source.

Run this ONCE after modifying simba.f90 or any other Fortran source.
All experiment orchestrators use recompile=False and rely on this
pre-built executable.

Usage:
    python compile.py [--resolution T42] [--ncpus 4] [--precision 4]
"""
import os
import sys
import shutil
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exoplasim as exo

def main():
    parser = argparse.ArgumentParser(description='Compile ExoPlaSim Fortran')
    parser.add_argument('--resolution', default='T21')
    parser.add_argument('--ncpus', type=int, default=8)
    parser.add_argument('--precision', type=int, default=8,
                        help='4=single, 8=double (8 required for NVEG=2 multi-year)')
    args = parser.parse_args()

    workdir = '_compile_tmp'
    print(f"Compiling ExoPlaSim: {args.resolution}, {args.ncpus} CPUs, "
          f"precision={args.precision}")
    print("This may take 1-2 minutes...")

    model = exo.Model(
        workdir=workdir,
        resolution=args.resolution,
        ncpus=args.ncpus,
        precision=args.precision,
        recompile=True,
    )
    model.configure(vegetation=1)
    shutil.rmtree(workdir, ignore_errors=True)
    print("Compilation complete.")


if __name__ == '__main__':
    main()

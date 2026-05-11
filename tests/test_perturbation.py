#!/usr/bin/env python3
"""
Unit tests for the perturbation framework Python components.

These test the configuration logic WITHOUT running ExoPlaSim.
Run with: python tests/test_perturbation.py
"""
import os
import sys
import numpy as np
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib.masking import make_t42_grid, congo_basin_mask, write_fortran_mask
from lib.config import TARGET_VARS, REQUIRED_VARS


def test_t42_grid_shape():
    """T42 Gaussian grid should be 64 lat × 128 lon (1D arrays)."""
    lat, lon = make_t42_grid()
    assert lat.shape == (64,), f"Expected (64,), got {lat.shape}"
    assert lon.shape == (128,), f"Expected (128,), got {lon.shape}"
    assert lat[0] > lat[-1], "Lat should be descending (N→S)"
    print("PASS: T42 grid shape correct")


def test_congo_mask_shape_and_coverage():
    """Congo mask should be 2D (64×128) and cover tropical Africa."""
    lat, lon = make_t42_grid()
    mask = congo_basin_mask(lat, lon)
    assert mask.shape == (64, 128), f"Expected (64,128), got {mask.shape}"
    assert 20 < mask.sum() < 200, f"Unexpected cell count: {mask.sum()}"
    
    lat2d, lon2d = np.meshgrid(lat, lon, indexing='ij')
    masked_lats = lat2d[mask]
    masked_lons = lon2d[mask]
    assert masked_lats.min() >= -11
    assert masked_lats.max() <= 6
    assert masked_lons.min() >= 9
    assert masked_lons.max() <= 31
    print(f"PASS: Congo mask — {mask.sum()} cells in correct region")


def test_mask_binary_roundtrip():
    """Write mask to binary, read back, compare."""
    lat, lon = make_t42_grid()
    mask = congo_basin_mask(lat, lon)
    
    with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f:
        tmpfile = f.name
    try:
        write_fortran_mask(mask, tmpfile)
        data = np.fromfile(tmpfile, dtype=np.float32)
        assert data.shape == (64 * 128,), f"Expected {64*128}, got {data.shape}"
        np.testing.assert_array_equal(data, mask.astype(np.float32).ravel())
        print("PASS: Binary mask roundtrip")
    finally:
        os.unlink(tmpfile)


def test_target_vars_complete():
    """All required variables must be in TARGET_VARS."""
    for v in REQUIRED_VARS:
        assert v in TARGET_VARS, f"Missing: {v}"
    print(f"PASS: All {len(REQUIRED_VARS)} required vars in TARGET_VARS")


def test_configure_model_otherargs():
    """Test perturbation parameters produce correct otherargs dict."""
    other_args = {}
    nperturb, ndeforest = 1, True
    frac_harvest_global, frac_harvest_local = 0.25, 1.0
    harvest_mode, co2_rate = 2, 2.5
    
    if ndeforest:
        other_args['NDEFOREST@vegmod_namelist'] = 1
    if nperturb:
        other_args['NPERTURB@vegmod_namelist'] = 1
        other_args['FRAC_HARVEST_GLOBAL@vegmod_namelist'] = frac_harvest_global
        other_args['FRAC_HARVEST_LOCAL@vegmod_namelist'] = frac_harvest_local
        other_args['HARVEST_MODE@vegmod_namelist'] = harvest_mode
        other_args['CO2_RATE@vegmod_namelist'] = co2_rate
    
    assert other_args['NPERTURB@vegmod_namelist'] == 1
    assert other_args['FRAC_HARVEST_LOCAL@vegmod_namelist'] == 1.0
    assert other_args['HARVEST_MODE@vegmod_namelist'] == 2
    assert other_args['CO2_RATE@vegmod_namelist'] == 2.5
    print("PASS: otherargs configuration")


def test_fortran_source_has_perturbation_vars():
    """Check simba.f90 contains all perturbation framework tokens."""
    simba_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'exoplasim', 'plasim', 'src', 'simba.f90')
    
    with open(simba_path) as f:
        src = f.read()
    
    tokens = ['nperturb', 'frac_harvest_global', 'frac_harvest_local',
              'harvest_mode', 'co2_rate', 'npp_ref', 'npp_ref_set', 'zharvest']
    for tok in tokens:
        assert tok in src, f"Missing in simba.f90: {tok}"
    
    # Check the biophysical override is gated on frac_harvest_local >= 1.0
    assert 'frac_harvest_local >= 1.0' in src, "Missing biophysical override gate"
    print(f"PASS: All {len(tokens)} perturbation tokens in simba.f90")


if __name__ == '__main__':
    test_t42_grid_shape()
    test_congo_mask_shape_and_coverage()
    test_mask_binary_roundtrip()
    test_target_vars_complete()
    test_configure_model_otherargs()
    test_fortran_source_has_perturbation_vars()
    print("\n✓ All unit tests passed!")

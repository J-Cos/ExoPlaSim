"""Unit tests for lib/masking.py."""
import os
import tempfile
import numpy as np
import pytest
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lib.masking import (make_t42_grid, congo_basin_mask,
                         write_fortran_mask, apply_land_sea_mask)


class TestMakeT42Grid:
    def test_shape(self):
        lat, lon = make_t42_grid()
        assert lat.shape == (64,)
        assert lon.shape == (128,)

    def test_lat_range(self):
        lat, _ = make_t42_grid()
        assert lat[0] > 80  # starts near North Pole
        assert lat[-1] < -80  # ends near South Pole

    def test_lon_range(self):
        _, lon = make_t42_grid()
        assert lon[0] >= 0
        assert lon[-1] < 360


class TestCongoBasinMask:
    def test_shape(self):
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon)
        assert mask.shape == (64, 128)

    def test_mask_contains_congo(self):
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon)
        assert mask.sum() > 0, "Mask should contain at least some cells"

    def test_mask_excludes_poles(self):
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon)
        # First and last rows (near poles) should be False
        assert not mask[0, :].any(), "North pole should not be in Congo"
        assert not mask[-1, :].any(), "South pole should not be in Congo"

    def test_mask_excludes_americas(self):
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon)
        # Longitudes 270-360 (Americas, 0-360 convention) should be False
        lon_americas = lon > 270
        assert not mask[:, lon_americas].any()

    def test_custom_bounds(self):
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon, lat_north=0, lat_south=-5,
                                lon_west=15, lon_east=20)
        # Should be smaller than default mask
        default_mask = congo_basin_mask(lat, lon)
        assert mask.sum() < default_mask.sum()


class TestWriteFortranMask:
    def test_roundtrip(self):
        lat, lon = make_t42_grid()
        mask = congo_basin_mask(lat, lon)
        with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f:
            path = f.name
        try:
            write_fortran_mask(mask, path)
            # Read back
            data = np.fromfile(path, dtype=np.float32)
            assert data.shape == (64 * 128,)
            recovered = data.reshape(64, 128)
            np.testing.assert_array_equal(recovered, mask.astype(np.float32))
        finally:
            os.unlink(path)

    def test_file_size(self):
        mask = np.zeros((64, 128), dtype=np.float32)
        with tempfile.NamedTemporaryFile(suffix='.bin', delete=False) as f:
            path = f.name
        try:
            write_fortran_mask(mask, path)
            assert os.path.getsize(path) == 64 * 128 * 4  # float32
        finally:
            os.unlink(path)


class TestApplyLandSeaMask:
    def test_ocean_masked(self):
        data = np.ones((4, 4))
        lsm = np.array([[1, 1, 0, 0],
                         [1, 0, 0, 0],
                         [0, 0, 0, 0],
                         [1, 1, 1, 0]])
        masked = apply_land_sea_mask(data, lsm)
        assert masked.count() == 5  # 5 land cells
        assert masked.mask.sum() == 11  # 11 ocean cells

    def test_all_land(self):
        data = np.ones((4, 4))
        lsm = np.ones((4, 4))
        masked = apply_land_sea_mask(data, lsm)
        assert masked.count() == 16  # all visible

    def test_threshold(self):
        data = np.ones((2, 2))
        lsm = np.array([[0.3, 0.7], [0.5, 0.9]])
        masked = apply_land_sea_mask(data, lsm, threshold=0.5)
        assert masked.count() == 2  # only 0.7 and 0.9 pass

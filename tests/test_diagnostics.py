"""Unit tests for lib/diagnostics.py."""
import os
import sys
import tempfile
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lib.diagnostics import (compute_seasonal_mean, compute_anomaly,
                              zonal_mean_profile, jja_indices, djf_indices)


def _make_synthetic_npz():
    """Create a temporary synthetic .npz file for testing."""
    ntimes, nlat, nlon = 24, 8, 16
    lat = np.linspace(80, -80, nlat)
    lon = np.linspace(0, 345, nlon)

    # Temperature: linear gradient in latitude, slight seasonal cycle
    tas = np.zeros((ntimes, nlat, nlon))
    for t in range(ntimes):
        for j in range(nlat):
            tas[t, j, :] = 300 - 0.5 * abs(lat[j]) + 2 * np.sin(2 * np.pi * t / 12)

    pr = np.ones((ntimes, nlat, nlon)) * 1e-5
    vegf = np.ones((ntimes, nlat, nlon)) * 0.5

    path = tempfile.mktemp(suffix='.npz')
    np.savez(path, lat=lat, lon=lon, tas=tas, pr=pr, vegf=vegf, time=np.arange(ntimes))
    return path


class TestComputeSeasonalMean:
    def setup_method(self):
        self.path = _make_synthetic_npz()
        self.data = np.load(self.path)

    def teardown_method(self):
        os.unlink(self.path)

    def test_shape(self):
        result = compute_seasonal_mean(self.data, 'tas', [0, 1, 2])
        assert result.shape == (8, 16)

    def test_mean_correct(self):
        # Single timestep: mean == that timestep
        result = compute_seasonal_mean(self.data, 'tas', [0])
        np.testing.assert_array_almost_equal(result, self.data['tas'][0])

    def test_missing_variable(self):
        with pytest.raises(KeyError):
            compute_seasonal_mean(self.data, 'nonexistent', [0])

    def test_invalid_indices(self):
        with pytest.raises(ValueError):
            compute_seasonal_mean(self.data, 'tas', [100, 200])


class TestComputeAnomaly:
    def setup_method(self):
        self.path = _make_synthetic_npz()
        self.data = np.load(self.path)

    def teardown_method(self):
        os.unlink(self.path)

    def test_self_anomaly_zero(self):
        anom = compute_anomaly(self.data, self.data, 'tas', [0, 1, 2])
        np.testing.assert_array_almost_equal(anom, 0)

    def test_anomaly_shape(self):
        anom = compute_anomaly(self.data, self.data, 'vegf', [5, 6, 7])
        assert anom.shape == (8, 16)


class TestZonalMeanProfile:
    def setup_method(self):
        self.path = _make_synthetic_npz()
        self.data = np.load(self.path)

    def teardown_method(self):
        os.unlink(self.path)

    def test_shape(self):
        profile = zonal_mean_profile(self.data, 'tas')
        assert profile.shape == (8,)

    def test_with_months(self):
        profile = zonal_mean_profile(self.data, 'tas', [0, 1, 2])
        assert profile.shape == (8,)

    def test_pole_equator_gradient(self):
        profile = zonal_mean_profile(self.data, 'tas')
        # Our synthetic data has higher T near equator
        assert profile[3] > profile[0], "Equator should be warmer than pole"


class TestSeasonIndices:
    def test_jja_24months(self):
        idx = jja_indices(24)
        assert idx == [17, 18, 19]

    def test_jja_12months(self):
        idx = jja_indices(12)
        assert idx == [5, 6, 7]

    def test_djf_24months(self):
        idx = djf_indices(24)
        assert idx == [11, 12, 13]

    def test_djf_12months(self):
        idx = djf_indices(12)
        # last_yr_start = 0, so Dec = -1 (dropped), Jan = 0, Feb = 1
        idx = djf_indices(12)
        assert 0 in idx
        assert 1 in idx

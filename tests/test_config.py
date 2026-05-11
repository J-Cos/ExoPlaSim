"""Unit tests for lib/config.py."""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lib.config import TARGET_VARS, REQUIRED_VARS, RESOLUTION, NCPUS, TIMESTEP


class TestTargetVars:
    def test_contains_required(self):
        for var in REQUIRED_VARS:
            assert var in TARGET_VARS, f"Required variable '{var}' missing"

    def test_ts_present(self):
        assert 'ts' in TARGET_VARS, "ts required for integrity check"

    def test_lsm_present(self):
        assert 'lsm' in TARGET_VARS, "lsm required for land-sea masking"

    def test_no_duplicates(self):
        assert len(TARGET_VARS) == len(set(TARGET_VARS))


class TestDefaults:
    def test_resolution(self):
        assert RESOLUTION == 'T42'

    def test_ncpus(self):
        assert NCPUS >= 1

    def test_timestep(self):
        assert 15 <= TIMESTEP <= 60, "Timestep should be between 15-60 min"

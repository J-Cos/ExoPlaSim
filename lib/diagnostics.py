"""
Diagnostic analysis functions for ExoPlaSim output.

Provides seasonal averaging, anomaly computation, and zonal mean profiles.
"""
import numpy as np


def compute_seasonal_mean(data, var, month_indices):
    """Compute the mean of a variable over specified month indices.

    Parameters
    ----------
    data : dict-like (npz archive)
        Loaded .npz archive.
    var : str
        Variable name (e.g. 'tas', 'pr').
    month_indices : list of int
        0-based month indices to average over.

    Returns
    -------
    mean : ndarray, shape (nlat, nlon)
        Seasonal average.

    Raises
    ------
    KeyError
        If the variable is not found in the archive.
    """
    if var not in data.files:
        raise KeyError(f"Variable '{var}' not found. Available: {data.files}")
    arr = data[var]
    valid = [i for i in month_indices if 0 <= i < arr.shape[0]]
    if not valid:
        raise ValueError(f"No valid month indices in {month_indices} "
                         f"for array with {arr.shape[0]} timesteps")
    return np.mean(arr[valid], axis=0)


def compute_anomaly(exp_data, ctrl_data, var, month_indices):
    """Compute experiment minus control anomaly for a variable.

    Parameters
    ----------
    exp_data, ctrl_data : dict-like
        Loaded .npz archives for experiment and control.
    var : str
        Variable name.
    month_indices : list of int
        Months to average.

    Returns
    -------
    anomaly : ndarray, shape (nlat, nlon)
    """
    exp_mean = compute_seasonal_mean(exp_data, var, month_indices)
    ctrl_mean = compute_seasonal_mean(ctrl_data, var, month_indices)
    return exp_mean - ctrl_mean


def zonal_mean_profile(data, var, month_indices=None):
    """Compute the zonal (longitude-averaged) mean profile.

    Parameters
    ----------
    data : dict-like
        Loaded .npz archive.
    var : str
        Variable name.
    month_indices : list of int, optional
        If given, average over these months first. Otherwise use all.

    Returns
    -------
    profile : ndarray, shape (nlat,)
        Zonal mean as a function of latitude.
    """
    if month_indices:
        field = compute_seasonal_mean(data, var, month_indices)
    else:
        field = np.mean(data[var], axis=0)
    return np.mean(field, axis=1)


def jja_indices(ntimes, months_per_year=12):
    """Return JJA (June-July-August) indices for the last year.

    Parameters
    ----------
    ntimes : int
        Total number of timesteps.
    months_per_year : int
        Months per year (default 12).

    Returns
    -------
    indices : list of int
    """
    last_yr_start = ntimes - months_per_year
    return [last_yr_start + m for m in [5, 6, 7]]


def djf_indices(ntimes, months_per_year=12):
    """Return DJF (December-January-February) indices spanning year boundary.

    Parameters
    ----------
    ntimes : int
        Total number of timesteps.
    months_per_year : int
        Months per year (default 12).

    Returns
    -------
    indices : list of int
    """
    last_yr_start = ntimes - months_per_year
    idx = [last_yr_start - 1, last_yr_start, last_yr_start + 1]
    return [i for i in idx if 0 <= i < ntimes]

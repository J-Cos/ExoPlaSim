"""
Spatial masking utilities for ExoPlaSim experiments.

Provides functions to create geographical masks (Congo Basin, land-sea)
and write them in the flat binary format expected by the modified SIMBA module.
"""
import numpy as np


_GRIDS = {
    'T21': (32, 64),
    'T42': (64, 128),
}


def make_grid(resolution='T42'):
    """Return (lat, lon) arrays for a Gaussian grid.

    Parameters
    ----------
    resolution : str
        Spectral resolution ('T21' or 'T42').

    Returns
    -------
    lat : ndarray, shape (nlat,)
        Latitude in degrees, north-to-south (descending).
    lon : ndarray, shape (nlon,)
        Longitude in degrees, 0–360 convention.
    """
    nlat, nlon = _GRIDS[resolution]
    lat = np.linspace(87.86, -87.86, nlat)
    lon = np.linspace(0, 360 - 360 / nlon, nlon)
    return lat, lon


# Back-compat alias
def make_t42_grid():
    return make_grid('T42')


def congo_basin_mask(lat, lon, lat_north=5.0, lat_south=-10.0,
                     lon_west=10.0, lon_east=30.0):
    """Create a 2D boolean mask for the Congo Basin.

    Parameters
    ----------
    lat, lon : 1D arrays
        Grid latitude and longitude.
    lat_north, lat_south : float
        Northern and southern boundaries (degrees).
    lon_west, lon_east : float
        Western and eastern boundaries (degrees, 0–360 convention).

    Returns
    -------
    mask : ndarray, shape (len(lat), len(lon)), dtype bool
        True where the grid cell is inside the Congo Basin.
    """
    lat2d, lon2d = np.meshgrid(lat, lon, indexing='ij')
    mask = ((lat2d >= lat_south) & (lat2d <= lat_north) &
            (lon2d >= lon_west) & (lon2d <= lon_east))
    return mask


def write_fortran_mask(mask_2d, filepath):
    """Write a 2D mask as a flat Fortran direct-access binary file.

    The output is a single record of NLAT*NLON float32 values in
    row-major order (latitude varies first, matching Fortran's
    grid-point storage convention).

    Parameters
    ----------
    mask_2d : ndarray, shape (nlat, nlon), dtype bool or float
        The mask (0 = intact, 1 = deforested).
    filepath : str
        Output file path.
    """
    flat = np.asarray(mask_2d, dtype=np.float32).ravel()
    flat.tofile(filepath)


def apply_land_sea_mask(data_2d, lsm, threshold=0.5):
    """Mask ocean grid cells in a 2D field.

    Parameters
    ----------
    data_2d : ndarray, shape (nlat, nlon)
        Field to mask.
    lsm : ndarray, shape (nlat, nlon)
        Land-sea mask (1 = land, 0 = ocean).
    threshold : float
        Minimum land fraction to keep.

    Returns
    -------
    masked : numpy.ma.MaskedArray
        Data with ocean cells masked.
    """
    return np.ma.masked_where(lsm < threshold, data_2d)

"""
Climate map plotting for ExoPlaSim output.

Generates publication-quality maps of temperature, precipitation, and
surface wind stress from .npz archives.
"""
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature

sys.path.insert(0, '..')
from lib.diagnostics import compute_seasonal_mean


def plot_climate_maps(npz_path, season_name, month_indices, output_path):
    """Generate a 3-panel climate map (temperature, precipitation, wind).

    Parameters
    ----------
    npz_path : str
        Path to the .npz archive.
    season_name : str
        Season label for the title (e.g. 'JJA', 'DJF').
    month_indices : list of int
        Month indices to average.
    output_path : str
        Path to save the output PNG.
    """
    d = np.load(npz_path)
    lat = d['lat']
    lon = d['lon']

    # Wrap longitude to -180..180 for cartopy
    lon_plot = np.where(lon > 180, lon - 360, lon)
    sort_idx = np.argsort(lon_plot)
    lon_plot = lon_plot[sort_idx]

    tas = compute_seasonal_mean(d, 'tas', month_indices)[:, sort_idx] - 273.15
    pr = compute_seasonal_mean(d, 'pr', month_indices)[:, sort_idx] * 1000 * 365.25 * 86400
    tauu = compute_seasonal_mean(d, 'tauu', month_indices)[:, sort_idx]
    tauv = compute_seasonal_mean(d, 'tauv', month_indices)[:, sort_idx]

    fig, axes = plt.subplots(3, 1, figsize=(12, 14),
                             subplot_kw={'projection': ccrs.PlateCarree()})

    # Temperature
    cf = axes[0].pcolormesh(lon_plot, lat, tas, cmap='RdBu_r',
                            vmin=-30, vmax=40, shading='auto',
                            transform=ccrs.PlateCarree())
    axes[0].coastlines(linewidth=0.5)
    axes[0].set_title(f'Surface Air Temperature (°C) (tas) — {season_name}')
    plt.colorbar(cf, ax=axes[0], shrink=0.7)

    # Precipitation
    cf = axes[1].pcolormesh(lon_plot, lat, pr, cmap='YlGnBu',
                            vmin=0, vmax=4000, shading='auto',
                            transform=ccrs.PlateCarree())
    axes[1].coastlines(linewidth=0.5)
    axes[1].set_title(f'Precipitation (mm/yr equiv.) (pr) — {season_name}')
    plt.colorbar(cf, ax=axes[1], shrink=0.7)

    # Wind stress
    wind_mag = np.sqrt(tauu**2 + tauv**2)
    step = 4
    cf = axes[2].pcolormesh(lon_plot, lat, wind_mag, cmap='YlOrBr',
                            vmin=0, vmax=1.2, shading='auto',
                            transform=ccrs.PlateCarree())
    axes[2].quiver(lon_plot[::step], lat[::step],
                   tauu[::step, ::step], tauv[::step, ::step],
                   transform=ccrs.PlateCarree(), scale=15, width=0.002)
    axes[2].coastlines(linewidth=0.5)
    axes[2].set_title(f'Surface Wind Stress (tau) — {season_name}')
    plt.colorbar(cf, ax=axes[2], shrink=0.7)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved {output_path}")


if __name__ == '__main__':
    from lib.diagnostics import jja_indices, djf_indices
    npz = sys.argv[1] if len(sys.argv) > 1 else 'earth_t42_output/earth_t42.npz'
    d = np.load(npz)
    nt = d['tas'].shape[0]
    plot_climate_maps(npz, 'JJA', jja_indices(nt), 'climate_JJA.png')
    plot_climate_maps(npz, 'DJF', djf_indices(nt), 'climate_DJF.png')

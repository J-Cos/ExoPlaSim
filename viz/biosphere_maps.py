"""
Biosphere map plotting for ExoPlaSim output.

Generates land-masked maps of vegetation fraction, soil moisture,
evapotranspiration, plant carbon, and NPP.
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
from lib.masking import apply_land_sea_mask


def plot_biosphere_maps(npz_path, season_name, month_indices, output_path):
    """Generate a 5-panel biosphere map with land-sea masking.

    Parameters
    ----------
    npz_path : str
        Path to the .npz archive.
    season_name : str
        Season label (e.g. 'JJA').
    month_indices : list of int
        Month indices to average.
    output_path : str
        Path to save the output PNG.
    """
    d = np.load(npz_path)
    lat = d['lat']
    lon = d['lon']

    lon_plot = np.where(lon > 180, lon - 360, lon)
    sort_idx = np.argsort(lon_plot)
    lon_plot = lon_plot[sort_idx]

    # Land-sea mask
    if 'lsm' in d.files:
        lsm = np.mean(d['lsm'], axis=0)[:, sort_idx]
    else:
        lsm = np.ones((len(lat), len(lon_plot)))

    panels = [
        ('dforest', 'Forest Cover Fraction (dforest)', '0-1', 'YlGn', 0, 1),
        ('dwmax', 'Soil Bucket Depth (dwmax)', 'm', 'PuBu', 0, 0.5),
        ('drhs', 'Stomatal Conductance (drhs)', '0-1', 'YlGn', 0, 1),
        ('evap', 'Terrestrial Evapotranspiration', 'mm/day', 'Purples', 0, 7),
        ('vegplantc', 'Vegetation Plant Carbon', 'kg C m⁻²', 'YlGn', None, None),
    ]

    fig, axes = plt.subplots(len(panels), 1, figsize=(10, 4 * len(panels)),
                             subplot_kw={'projection': ccrs.PlateCarree()})
    fig.suptitle(f'Terrestrial Biosphere Dynamics — {season_name}',
                 fontsize=14, y=1.01)

    for i, (var, title, unit, cmap, vmin, vmax) in enumerate(panels):
        ax = axes[i]
        if var not in d.files:
            ax.set_title(f'{title} — NOT AVAILABLE')
            ax.coastlines()
            continue

        field = compute_seasonal_mean(d, var, month_indices)[:, sort_idx]

        # Unit conversions
        if var == 'evap':
            field = np.abs(field) * 86400 * 1000  # kg/m²/s → mm/day
        elif var == 'vegnpp':
            field = field * 31536000  # kg/m²/s → kg/m²/yr

        # Auto-scale if vmin/vmax not set
        if vmin is None:
            vmin = 0
        if vmax is None:
            vmax = float(np.nanmax(field)) * 1.05 if np.nanmax(field) > 0 else 1

        masked = apply_land_sea_mask(field, lsm)

        cf = ax.pcolormesh(lon_plot, lat, masked, cmap=cmap,
                           vmin=vmin, vmax=vmax, shading='auto',
                           transform=ccrs.PlateCarree())
        ax.coastlines(linewidth=0.5)
        ax.set_title(title)
        cbar = plt.colorbar(cf, ax=ax, shrink=0.7, pad=0.02)
        cbar.set_label(unit)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved {output_path}")


if __name__ == '__main__':
    from lib.diagnostics import jja_indices, djf_indices
    npz = sys.argv[1] if len(sys.argv) > 1 else 'earth_t42_output/earth_t42.npz'
    d = np.load(npz)
    nt = d['tas'].shape[0]
    plot_biosphere_maps(npz, 'JJA', jja_indices(nt), 'biosphere_JJA.png')
    plot_biosphere_maps(npz, 'DJF', djf_indices(nt), 'biosphere_DJF.png')

"""
Comparison maps: control vs experiment anomalies.

Generates side-by-side and anomaly maps showing the climate response
to deforestation.
"""
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import cartopy.crs as ccrs

sys.path.insert(0, '..')
from lib.diagnostics import compute_seasonal_mean, compute_anomaly
from lib.masking import apply_land_sea_mask, congo_basin_mask


def plot_comparison_maps(ctrl_path, exp_path, season_name, month_indices,
                         output_path):
    """Generate anomaly maps (experiment − control) with Congo Basin outline.

    Plots ΔT (°C), ΔP (mm/yr), Δvegf, ΔET, and ΔNPP.

    Parameters
    ----------
    ctrl_path, exp_path : str
        Paths to control and experiment .npz archives.
    season_name : str
        Season label.
    month_indices : list of int
        Month indices to average.
    output_path : str
        Output PNG path.
    """
    ctrl = np.load(ctrl_path)
    exp = np.load(exp_path)
    lat = ctrl['lat']
    lon = ctrl['lon']

    lon_plot = np.where(lon > 180, lon - 360, lon)
    sort_idx = np.argsort(lon_plot)
    lon_plot = lon_plot[sort_idx]

    # Congo Basin outline for visual reference
    congo = congo_basin_mask(lat, lon_plot)

    panels = [
        ('tas', 'ΔT (°C)', 'RdBu_r', -5, 5, lambda x: x - 273.15, lambda x: x - 273.15),
        ('pr', 'ΔP (mm/yr)', 'BrBG', -500, 500,
         lambda x: x * 1000 * 365.25 * 86400, lambda x: x * 1000 * 365.25 * 86400),
        ('dforest', 'ΔForest Fraction (dforest)', 'RdYlGn', -1, 1, None, None),
        ('dwmax', 'ΔBucket Depth (dwmax)', 'BrBG', -0.5, 0.5, None, None),
        ('drhs', 'ΔStomatal Conductance (drhs)', 'RdYlGn', -1, 1, None, None),
        ('alb', 'ΔAlbedo (dalb)', 'RdBu_r', -0.2, 0.2, None, None),
        ('z0', 'ΔRoughness Length (dz0)', 'PiYG', -3, 3, None, None),
    ]

    fig, axes = plt.subplots(len(panels), 2, figsize=(16, 4 * len(panels)),
                             subplot_kw={'projection': ccrs.PlateCarree()})
    fig.suptitle(f'Congo Deforestation Response — {season_name}',
                 fontsize=14, y=1.01)

    for i, (var, label, cmap, vmin, vmax, conv_ctrl, conv_exp) in enumerate(panels):
        # We need an ax per panel, wait, we have len(panels) rows.
        # But we need to make sure we index it correctly since we now have 7 panels!
        if var not in ctrl.files or var not in exp.files:
            for j in range(2):
                axes[i, j].set_title(f'{label} — NOT AVAILABLE')
                axes[i, j].coastlines()
            continue

        c = compute_seasonal_mean(ctrl, var, month_indices)[:, sort_idx]
        e = compute_seasonal_mean(exp, var, month_indices)[:, sort_idx]

        if conv_ctrl:
            c = conv_ctrl(c)
        if conv_exp:
            e = conv_exp(e)

        anom = e - c

        # Left: control field
        cf = axes[i, 0].pcolormesh(lon_plot, lat, c, cmap=cmap.replace('_r', '') if 'Br' in cmap else cmap,
                                    shading='auto', transform=ccrs.PlateCarree())
        axes[i, 0].coastlines(linewidth=0.5)
        axes[i, 0].contour(lon_plot, lat, congo.astype(float), levels=[0.5],
                           colors='red', linewidths=1.5, transform=ccrs.PlateCarree())
        axes[i, 0].set_title(f'Control: {label.replace("Δ", "")}')
        plt.colorbar(cf, ax=axes[i, 0], shrink=0.7)

        # Right: anomaly
        cf = axes[i, 1].pcolormesh(lon_plot, lat, anom, cmap=cmap,
                                    vmin=vmin, vmax=vmax, shading='auto',
                                    transform=ccrs.PlateCarree())
        axes[i, 1].coastlines(linewidth=0.5)
        axes[i, 1].contour(lon_plot, lat, congo.astype(float), levels=[0.5],
                           colors='red', linewidths=1.5, transform=ccrs.PlateCarree())
        axes[i, 1].set_title(f'Anomaly: {label}')
        plt.colorbar(cf, ax=axes[i, 1], shrink=0.7)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved {output_path}")


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python comparison_maps.py <control.npz> <experiment.npz>")
        sys.exit(1)
    from lib.diagnostics import jja_indices
    ctrl = np.load(sys.argv[1])
    nt = ctrl['tas'].shape[0]
    plot_comparison_maps(sys.argv[1], sys.argv[2], 'JJA', jja_indices(nt),
                         'comparison_JJA.png')

"""Shared helpers for BAK COMSOL post-processing scripts.

Provides:
- repo-root-aware data/figure paths (scripts work from any CWD)
- NumPy 1.x / 2.x compatible trapezoidal integration
- non-blocking figure display for headless/CI runs
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Union

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]


def data_dir(name: str) -> Path:
    """Return ``<repo>/data/<name>``, falling back to CWD if missing."""
    preferred = REPO_ROOT / "data" / name
    if preferred.is_dir():
        return preferred
    return Path(".")


def figures_dir(*parts: str) -> Path:
    """Return (and create) ``<repo>/figures/<parts...>``."""
    path = REPO_ROOT / "figures"
    for part in parts:
        path = path / part
    path.mkdir(parents=True, exist_ok=True)
    return path


def resolve_data_file(folder: str, filename: str) -> Path:
    """Resolve a data file under ``data/<folder>/``, with CWD fallback."""
    candidate = data_dir(folder) / filename
    if candidate.is_file():
        return candidate
    cwd_candidate = Path(filename)
    if cwd_candidate.is_file():
        return cwd_candidate
    raise FileNotFoundError(
        f"Missing data file: {filename!r} "
        f"(looked in {data_dir(folder)} and {Path('.').resolve()})"
    )


def trapezoid(y, x=None):
    """Trapezoidal integral compatible with NumPy 1.x and 2.x."""
    y = np.asarray(y, dtype=float)
    if x is not None:
        x = np.asarray(x, dtype=float)
    if hasattr(np, "trapezoid"):
        return np.trapezoid(y, x=x)
    return np.trapz(y, x=x)


def cumulative_trapezoid(y, x):
    """Cumulative trapezoidal integral (no SciPy dependency)."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    out = np.zeros_like(x, dtype=float)
    for i in range(1, len(x)):
        dx = x[i] - x[i - 1]
        out[i] = out[i - 1] + 0.5 * (y[i] + y[i - 1]) * dx
    return out


def maybe_show(fig=None) -> None:
    """Show figure interactively, or close it under Agg / BAK_NO_SHOW."""
    import matplotlib
    import matplotlib.pyplot as plt

    no_show = os.environ.get("BAK_NO_SHOW", "").lower() in ("1", "true", "yes")
    backend = matplotlib.get_backend().lower()
    if no_show or backend == "agg":
        plt.close(fig if fig is not None else "all")
    else:
        plt.show()


def um_to_mol_per_m3(concentration_uM: float) -> float:
    """Convert micromolar (µM) to mol/m³ (numerically identical to mmol/L)."""
    return float(concentration_uM) / 1000.0


# Standard membrane areas used across thesis post-processing [mm²]
AREA_MM2_BY_CONFIG = {
    "Inside-out": 31.42,
    "Outside-in": 21.36,
    "Adjusted outside-in": 198.23,
}


def area_m2(config_name: str, area_mm2_by_config: Optional[dict] = None) -> float:
    table = area_mm2_by_config or AREA_MM2_BY_CONFIG
    return table[config_name] * 1e-6


def load_flux_file_auto_time(filepath: Union[str, Path]):
    """Load a 2-column COMSOL flux table; auto-detect seconds vs minutes."""
    data = np.loadtxt(filepath, comments="%")
    time_raw = data[:, 0]
    flux_mol_s = data[:, 1]
    if time_raw[-1] > 1000:
        time_min = time_raw / 60.0
    else:
        time_min = time_raw
    return time_min, flux_mol_s


def flux_at_time(time_min, flux_mol_s, target_min: float = 240.0, tol: float = 1.0):
    """Return flux nearest to ``target_min`` (default 240), with a tolerance check."""
    time_min = np.asarray(time_min, dtype=float)
    flux_mol_s = np.asarray(flux_mol_s, dtype=float)
    idx = int(np.argmin(np.abs(time_min - target_min)))
    if abs(time_min[idx] - target_min) > tol:
        raise ValueError(
            f"No time point within {tol} min of {target_min}; "
            f"closest is t={time_min[idx]}"
        )
    return float(flux_mol_s[idx]), float(time_min[idx])

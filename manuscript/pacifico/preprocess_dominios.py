#!/usr/bin/env python3
"""
Series mensuales por dominio a partir del NetCDF diario, con EXACTAMENTE el mismo cálculo que
src/pipeline/preprocess_pft_data.py: para cada variable y mes,
    da.isel(time=días del mes).where(mask, drop=True).mean("time")  -> campo mensual por píxel
    y luego media / DE / mín / máx espaciales del campo mensual.
Agrega {VAR}_npix (píxeles con dato en el campo mensual) para documentar la cobertura.

Lee las máscaras de mascaras_pacifico_costero.py. Con --mascaras golfo pacifico_costero hace una sola
pasada por el archivo diario y escribe un NetCDF por máscara. La máscara "golfo" sirve de control:
su serie debe coincidir con data/processed/pft_monthly_statistics_poligono.nc (--control).

Uso:
    python3 manuscript/pacifico/preprocess_dominios.py --raw data/raw/pft_golfo_california_2000_2024.nc \
        --mascaras-nc manuscript/pacifico/salidas/mascaras/mascaras_dominios.nc \
        --mascaras golfo pacifico_costero --control data/processed/pft_monthly_statistics_poligono.nc
Salida: data/processed/pft_monthly_statistics_<mascara>.nc (no sobrescribe sin --sobrescribir)
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

VARIABLES = ["CHL", "DIATO", "DINO", "GREEN", "HAPTO", "MICRO", "NANO", "PICO", "PROCHLO", "PROKAR"]
TIME_RANGE = ("2000-01-01", "2024-12-31")


def monthly_stats(ds, masks, variables=VARIABLES):
    ds = ds.sel(time=slice(*TIME_RANGE))
    times = pd.DatetimeIndex(ds.time.values)
    out = {k: {} for k in masks}
    for ym in times.to_period("M").unique():
        idx = np.where((times.year == ym.year) & (times.month == ym.month))[0]
        key = np.datetime64(f"{ym.year:04d}-{ym.month:02d}-01")
        for k in masks:
            out[k][key] = {}
        for var in variables:
            if var not in ds:
                continue
            da = ds[var].isel(time=idx)
            for k, m in masks.items():
                f = da.where(m, drop=True).mean(dim="time")
                r = out[k][key]
                r[f"{var}_mean"] = float(f.mean(dim=["latitude", "longitude"]).values)
                r[f"{var}_std"] = float(f.std(dim=["latitude", "longitude"]).values)
                r[f"{var}_min"] = float(f.min(dim=["latitude", "longitude"]).values)
                r[f"{var}_max"] = float(f.max(dim=["latitude", "longitude"]).values)
                r[f"{var}_npix"] = int(np.isfinite(f.values).sum())
        if ym.month == 1:
            print(ym.year, end=" ", flush=True)
    print()
    res = {}
    for k, rows in out.items():
        df = pd.DataFrame.from_dict(rows, orient="index").sort_index()
        df.index = pd.to_datetime(df.index)
        res[k] = xr.Dataset({c: (["time"], df[c].values) for c in df.columns}, coords={"time": df.index})
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw/pft_golfo_california_2000_2024.nc")
    ap.add_argument("--mascaras-nc", default=str(Path(__file__).with_name("salidas") / "mascaras" / "mascaras_dominios.nc"))
    ap.add_argument("--mascaras", nargs="+", default=["golfo", "pacifico_costero"])
    ap.add_argument("--out-dir", default="data/processed")
    ap.add_argument("--control", default=None, help="NetCDF mensual del polígono para comparar con la máscara 'golfo'")
    ap.add_argument("--sobrescribir", action="store_true")
    a = ap.parse_args()

    ds = xr.open_dataset(a.raw)
    M = xr.open_dataset(a.mascaras_nc)
    assert np.allclose(M.latitude, ds.latitude) and np.allclose(M.longitude, ds.longitude), "malla distinta"
    masks = {k: (M[k] == 1).assign_coords(latitude=ds.latitude, longitude=ds.longitude) for k in a.mascaras}
    outs = {k: Path(a.out_dir) / f"pft_monthly_statistics_{k}.nc" for k in masks}
    for k, p in outs.items():
        if p.exists() and not a.sobrescribir:
            raise SystemExit(f"{p} ya existe; usa --sobrescribir")
    res = monthly_stats(ds, masks)
    for k, d in res.items():
        d.attrs.update({"description": f"Monthly statistics for PFT variables, dominio '{k}' (2000-2024)",
                        "mascara": k, "filter_pixels": int(masks[k].sum()),
                        "mascaras_nc": a.mascaras_nc, "mascaras_attrs": str(dict(M.attrs)),
                        "statistics": "mean/std/min/max sobre el campo mensual (media temporal por píxel) dentro de la máscara; npix = píxeles con dato",
                        "processed_date": pd.Timestamp.now().isoformat(), "original_file": a.raw})
        d.to_netcdf(outs[k]); print("escrito", outs[k])
    if a.control and "golfo" in res:
        c = xr.open_dataset(a.control); g = res["golfo"]
        rows = []
        for v in [x for x in c.data_vars if x in g]:
            x, y = c[v].values, g[v].values
            rows.append((v, float(np.nanmax(np.abs(x - y))), int(np.sum(np.isnan(x) != np.isnan(y)))))
        print("CONTROL golfo vs", a.control)
        for v, dmax, dn in rows:
            print(f"  {v:14s} max|dif|={dmax:.3g}  NaN distintos={dn}")
        bad = [r for r in rows if r[1] > 1e-6 or r[2] > 0]
        print("CONTROL:", "IDÉNTICO" if not bad else f"DIFERENCIAS en {len(bad)} variables")


if __name__ == "__main__":
    main()

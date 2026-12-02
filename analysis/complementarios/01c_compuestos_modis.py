#!/usr/bin/env python3
"""
Análisis 1, paso 5 (insumo): compuestos de 8 días de clorofila MODIS-Aqua (L3m 8D, 4 km, chlor_a, R2022.0) sobre el
polígono, sus 5 bandas y la máscara de aguas profundas, en el mismo formato que 01a_compuestos_8d.py.

MODIS L3m y GlobColour comparten la malla de 1/24°, así que se usan las mismas máscaras (mascaras.npz). Cada compuesto
de MODIS ya es un promedio de 8 días por píxel; aquí solo se promedia en el espacio (píxeles con dato) y se calcula la
cobertura. El compuesto se asigna al periodo de 8 días (convención NASA, días julianos 1, 9, ..., 361) que contiene su
fecha. Valores <= 0 se tratan como faltantes.

Uso:  python3 01c_compuestos_modis.py
Salida: <COMP>/derivados/compuestos_8d_modis.csv
"""
import argparse
import glob
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import comun as c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(c.COMP / "modis8d"))
    ap.add_argument("--mascaras", default=str(c.EXT / "derivados" / "mascaras.npz"))
    ap.add_argument("--out", default=str(c.COMP / "derivados" / "compuestos_8d_modis.csv"))
    a = ap.parse_args()
    Z = np.load(a.mascaras)
    lat, lon = Z["lat"], Z["lon"]
    D = {"Polígono": Z["m_completo"], **{r: Z[f"r_{r}"] for r in c.REGIONS}}
    deep = Z["m_d_prof_ge50m_y_dist_ge10km"]
    D.update({f"{k}|prof": v & deep for k, v in list(D.items())})
    files = sorted(glob.glob(str(Path(a.dir) / "modis8d_chlor_a_*.nc")))
    assert files, f"no hay archivos en {a.dir}"
    print((Path(a.dir) / "FUENTE.txt").read_text())
    rows = []
    for f in files:
        ds = xr.open_dataset(f).sortby("latitude")
        ch = ds.chlor_a.sel(latitude=slice(lat.min() - 1e-3, lat.max() + 1e-3), longitude=slice(lon.min() - 1e-3, lon.max() + 1e-3))
        assert np.allclose(ch.latitude.values, lat, atol=1e-4) and np.allclose(ch.longitude.values, lon, atol=1e-4), "malla distinta"
        A = ch.values.astype("float32"); A[A <= 0] = np.nan
        t = pd.DatetimeIndex(ds.time.values)
        start = pd.to_datetime(t.year.astype(str) + "-01-01") + pd.to_timedelta(((t.dayofyear - 1) // 8) * 8, unit="D")
        for k in range(len(t)):
            dias = 8 if start[k].dayofyear < 361 else (366 if start[k].is_leap_year else 365) - 360
            for name, m in D.items():
                x = A[k][m]; ok = np.isfinite(x)
                rows.append({"inicio": start[k], "dias": dias, "variable": "CHL", "dominio": name,
                             "media": float(x[ok].mean()) if ok.any() else np.nan, "pixeles_con_dato": int(ok.sum()),
                             "pixeles_dominio": int(m.sum()), "cobertura": float(ok.sum() / m.sum()), "fecha_archivo": t[k]})
        print(Path(f).name, len(t), "compuestos")
    R = pd.DataFrame(rows)
    dup = R.duplicated(["inicio", "dominio"]).sum()
    assert dup == 0, f"{dup} compuestos duplicados"
    R.to_csv(a.out, index=False)
    print("TERMINADO", a.out, R.inicio.min(), R.inicio.max(), R.inicio.nunique(), "compuestos")


if __name__ == "__main__":
    main()

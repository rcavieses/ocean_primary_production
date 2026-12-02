#!/usr/bin/env python3
"""
Extiende a 2025 las series base de la revisión mayor que usan estos análisis, sin modificar los datos ni los scripts de
la revisión (entrega_revision/scripts), que se ejecutan tal cual:

  1. Pasada mensual de GlobColour: 02_pasada_diaria.py de la revisión sobre data/raw/pft_golfo_california_2025.nc (mismo
     producto y malla que 2000-2024), concatenada con la pasada 2000-2024 de la revisión
     -> <EXT>/ext2025/derivados/pasada_mensual.csv y cobertura_mensual.csv.
  2. Covariables mensuales (TSM, días de ola de calor, surgencia, capa de mezcla, estratificación): funciones de
     04_ambientales.py de la revisión sobre una vista (<EXT>/ext2025/vista, enlaces simbólicos) con los datos de la revisión
     más 2025 (00_descargas.py anio2025). GLORYS 2002-2024 y 2025 se unen en glorys_P1M_2002_2025.nc; en la vista se
     enlaza con el nombre que espera 04_ambientales.py (glorys_P1M_2002_2024.nc).
     -> <EXT>/ext2025/tablas/T3_covariables_mensuales.csv
  3. Control: las series extendidas deben coincidir con las de la revisión en 2002-07..2024-12 (la detección de olas de
     calor puede cambiar en los últimos días de 2024 porque un evento puede continuar en 2025).
     -> <EXT>/ext2025/control_solapamiento.csv

Uso:  python3 00b_series_base_2025.py [--paso pasada|covariables|control|todo]
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import comun as c

REV_SCRIPTS = c.REV / "scripts"
E = c.EXT2025


def pasada():
    out = E / "derivados" / "pasada_2025"; out.mkdir(parents=True, exist_ok=True)
    if not (out / "pasada_mensual.csv").exists():
        subprocess.run([sys.executable, "02_pasada_diaria.py", "--raw", str(c.RAW2025),
                        "--mascaras", str(c.EXT / "derivados" / "mascaras.npz"), "--out", str(out)],
                       cwd=REV_SCRIPTS, check=True)
    for name in ["pasada_mensual.csv", "cobertura_mensual.csv"]:
        a = pd.read_csv(c.EXT / "derivados" / name, parse_dates=["mes"])
        b = pd.read_csv(out / name, parse_dates=["mes"])
        assert a.mes.max() < b.mes.min(), "solapamiento de meses"
        assert list(a.columns) == list(b.columns), (name, a.columns, b.columns)
        pd.concat([a, b], ignore_index=True).to_csv(E / "derivados" / name, index=False)
        print(name, a.mes.min().date(), "->", b.mes.max().date(), len(a), "+", len(b), "filas")


def vista():
    V = E / "vista"
    for sub, pat in [("ostia", "ostia_*.nc"), ("viento", "stress_daily_*.nc")]:
        d = V / sub; d.mkdir(parents=True, exist_ok=True)
        for f in sorted((c.EXT / sub).glob(pat)) + sorted((E / sub).glob(pat)):
            link = d / f.name
            if link.is_symlink() or link.exists():
                link.unlink()
            link.symlink_to(f)
    g = E / "glorys" / "glorys_P1M_2002_2025.nc"
    if not g.exists():
        a = xr.open_dataset(c.EXT / "glorys" / "glorys_P1M_2002_2024.nc")
        b = xr.open_dataset(E / "glorys" / "glorys_P1M_2025.nc")
        for k in ["depth", "latitude", "longitude"]:
            assert np.allclose(a[k].values, b[k].values), f"GLORYS: {k} distinto entre 2002-2024 y 2025"
        m = xr.concat([a, b], dim="time")
        assert pd.DatetimeIndex(m.time.values).is_monotonic_increasing and not pd.DatetimeIndex(m.time.values).duplicated().any()
        m.attrs["nota"] = "glorys_P1M_2002_2024.nc de la revisión + glorys_P1M_2025.nc (00_descargas.py anio2025)"
        m.to_netcdf(g)
    d = V / "glorys"; d.mkdir(parents=True, exist_ok=True)
    link = d / "glorys_P1M_2002_2024.nc"           # nombre que espera 04_ambientales.py; contiene 2002-2025
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(g)
    return V


DRIVER = r'''
import importlib, sys
from pathlib import Path
import pandas as pd
import comun as c
c.EXT = Path(sys.argv[1])
m = importlib.import_module("04_ambientales")
V, lat0, dvec, ang = m.coast_geometry()
upw, cells = m.upwelling_series(V, lat0, dvec)
sst_d, npx = m.sst_series()
sst_m = sst_d.resample("MS").mean()
mhw_m = m.mhw_days(sst_d)
mld_m, str_m, ginfo = m.glorys_series()
cov = {"TSM": sst_m, "OCM_dias": mhw_m, "surgencia": upw, "CM": mld_m, "estratificacion": str_m}
long = []
for k, df in cov.items():
    x = df.copy(); x["covariable"] = k; long.append(x.reset_index().rename(columns={"index": "mes", "time": "mes"}))
pd.concat(long).to_csv(sys.argv[2], index=False)
print("orientación costa", round(ang, 1), "celdas viento", cells.malla.value_counts().to_dict(), "glorys", ginfo)
'''


def covariables():
    V = vista()
    (E / "tablas").mkdir(parents=True, exist_ok=True)
    out = E / "tablas" / "T3_covariables_mensuales.csv"
    subprocess.run([sys.executable, "-c", DRIVER, str(V), str(out)], cwd=REV_SCRIPTS, check=True,
                   env={**os.environ, "PYTHONPATH": str(REV_SCRIPTS)})
    print("escrito", out)


def control():
    rows = []
    a = pd.read_csv(c.REV / "tablas" / "T3_covariables_mensuales.csv", parse_dates=["mes"])
    b = pd.read_csv(E / "tablas" / "T3_covariables_mensuales.csv", parse_dates=["mes"])
    regs = [r for r in a.columns if r not in ("mes", "covariable")]
    for k in a.covariable.unique():
        x = a[a.covariable == k].set_index("mes")[regs]; y = b[b.covariable == k].set_index("mes")[regs]
        com = x.index.intersection(y.index)
        com = com[(com >= "2002-07-01") & (com <= "2024-12-01")]
        d = (x.loc[com] - y.loc[com]).abs()
        rows.append({"serie": k, "meses_comunes": len(com), "dif_abs_max": float(np.nanmax(d.values)),
                     "meses_con_diferencia": int((d > 1e-9).any(axis=1).sum()),
                     "meses_distintos": "; ".join(f"{m:%Y-%m}" for m in d.index[(d > 1e-9).any(axis=1)][:12]),
                     "ultimo_mes": f"{y.dropna(how='all').index.max():%Y-%m}"})
    pa = pd.read_csv(c.EXT / "derivados" / "pasada_mensual.csv", parse_dates=["mes"])
    pb = pd.read_csv(E / "derivados" / "pasada_mensual.csv", parse_dates=["mes"])
    j = pa.merge(pb, on=["mes", "variable", "dominio"], suffixes=("_a", "_b"))
    rows.append({"serie": "pasada_mensual (estandar)", "meses_comunes": j.mes.nunique(),
                 "dif_abs_max": float((j.estandar_a - j.estandar_b).abs().max()),
                 "meses_con_diferencia": int(j.loc[(j.estandar_a - j.estandar_b).abs() > 1e-12, "mes"].nunique()),
                 "meses_distintos": "", "ultimo_mes": f"{pb.mes.max():%Y-%m}"})
    R = pd.DataFrame(rows); R.to_csv(E / "control_solapamiento.csv", index=False)
    print(R.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--paso", default="todo", choices=["pasada", "covariables", "control", "todo"])
    a = ap.parse_args()
    (E / "derivados").mkdir(parents=True, exist_ok=True)
    if a.paso in ("pasada", "todo"):
        pasada()
    if a.paso in ("covariables", "todo"):
        covariables()
    if a.paso in ("control", "todo"):
        control()

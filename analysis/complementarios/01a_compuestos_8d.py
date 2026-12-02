#!/usr/bin/env python3
"""
Análisis 1, paso 1: compuestos de 8 días de CHL y DIATO a partir del L3 diario de GlobColour
(cmems_obs-oc_glo_bgc-plankton_my_l3-multi-4km_P1D; data/raw/pft_golfo_california_2000_2024.nc y, con OPP_FIN=2025,
pft_golfo_california_2025.nc: misma malla; los compuestos nunca cruzan el cambio de año, así que se procesan por archivo).

Compuestos: periodos de 8 días que empiezan el día juliano 1, 9, 17, ..., 361 de cada año (46 por año; el último dura
5 o 6 días), la misma convención que los compuestos de 8 días de la NASA, para poder compararlos con MODIS-Aqua.
Como en la sección 3.2: media temporal de cada píxel (días con dato) y luego media espacial de los píxeles con dato.
Cobertura = fracción de los píxeles del dominio con al menos un día válido en el compuesto; los compuestos con
cobertura < 20 % se marcan como faltantes (columna "valido") en 01b_fenologia.py.

Dominios: polígono del golfo, sus 5 bandas de latitud y la máscara de aguas profundas y alejadas de la costa
(profundidad >= 50 m y >= 10 km de la costa; revisión mayor, tarea 4) aplicada al polígono y a cada banda.
Máscaras: <OPP_EXT>/derivados/mascaras.npz (01_mascaras.py de la revisión mayor).

Uso:  python3 01a_compuestos_8d.py [--raw <L3 diario> ...] [--out <csv>]
Salida: <COMP>/derivados/compuestos_8d_globcolour.csv (una fila por compuesto, variable y dominio)
"""
import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import comun as c

VARS = ["CHL", "DIATO"]


def bins_8d(times):
    """Inicio del compuesto de 8 días (convención NASA) de cada fecha."""
    t = pd.DatetimeIndex(times)
    k = (t.dayofyear - 1) // 8
    return pd.to_datetime(t.year.astype(str) + "-01-01") + pd.to_timedelta(k * 8, unit="D")


def domains(Z):
    pol = Z["m_completo"]; deep = Z["m_d_prof_ge50m_y_dist_ge10km"]
    out = {"Polígono": pol}
    for r in c.REGIONS:
        out[r] = Z[f"r_{r}"]
    out["Polígono|prof"] = deep
    for r in c.REGIONS:
        out[f"{r}|prof"] = Z[f"r_{r}"] & deep
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", default=[str(f) for f in c.RAWS])
    ap.add_argument("--mascaras", default=str(c.EXT / "derivados" / "mascaras.npz"))
    ap.add_argument("--out", default=str(c.DER / "compuestos_8d_globcolour.csv"))
    a = ap.parse_args()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Z = np.load(a.mascaras)
    assert int(Z["m_completo"].sum()) == 13928
    D = domains(Z)
    pol = Z["m_completo"]
    rr = np.where(pol.any(1))[0]; cc = np.where(pol.any(0))[0]
    r0, r1, c0, c1 = rr[0], rr[-1] + 1, cc[0], cc[-1] + 1
    Ds = {k: v[r0:r1, c0:c1] for k, v in D.items()}
    for k, v in Ds.items():
        print(f"{k}: {int(v.sum())} píxeles", flush=True)

    rows = []; t0 = time.time()
    for raw in a.raw:
        ds = xr.open_dataset(raw)
        assert np.allclose(ds.latitude.values, Z["lat"]) and np.allclose(ds.longitude.values, Z["lon"]), "malla distinta"
        times = pd.DatetimeIndex(ds.time.values)
        b = bins_8d(times)
        print(raw, times[0].date(), times[-1].date(), flush=True)
        for k, b0 in enumerate(pd.unique(b)):
            idx = np.where(b == b0)[0]
            for v in VARS:
                X = ds[v].isel(time=idx, latitude=slice(r0, r1), longitude=slice(c0, c1)).values.astype("float32")
                valid = np.isfinite(X); cnt = valid.sum(0)
                with np.errstate(invalid="ignore", divide="ignore"):
                    mpx = np.where(cnt > 0, np.nansum(X, 0) / np.maximum(cnt, 1), np.nan)
                for name, m in Ds.items():
                    sel = m & (cnt > 0)
                    rows.append({"inicio": pd.Timestamp(b0), "dias": len(idx), "variable": v, "dominio": name,
                                 "media": float(mpx[sel].mean()) if sel.any() else np.nan,
                                 "pixeles_con_dato": int(sel.sum()), "pixeles_dominio": int(m.sum()),
                                 "cobertura": float(sel.sum() / m.sum())})
            if k % 46 == 0:
                print(pd.Timestamp(b0).date(), f"{time.time() - t0:.0f} s", flush=True)
    R = pd.DataFrame(rows)
    assert not R.duplicated(["inicio", "variable", "dominio"]).any(), "compuestos duplicados entre archivos"
    R.to_csv(a.out, index=False)
    print("TERMINADO", a.out, f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()

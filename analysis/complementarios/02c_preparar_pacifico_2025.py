#!/usr/bin/env python3
"""
Prepara los insumos 2000-2025 para el análisis de nutrientes PISCES y PFTs del
Pacífico costero (franja <=100 km al oeste de Baja California, 23.0-30.0° N):

  1. Extiende la serie mensual PFT del Pacífico costero a 2025 (2000-01..2025-12)
     usando exactamente la misma máscara (6,100 píxeles) y el mismo cálculo que
     manuscript/pacifico/preprocess_dominios.py, guardando:
       data/processed/pft_monthly_statistics_pacifico_costero_2000_2025.nc
  2. Descarga desde Copernicus Marine (mismos productos y versiones que el Golfo):
     - PISCES (cmems_mod_glo_bgc_my_0.25deg_P1M-m + static, 0-200 m, 2000-2025)
       en el recuadro [-117.5, -109.5] x [22.5, 30.5] para cubrir el 100 % de la franja.
     - GLORYS12 mensual (cmems_mod_glo_phy_my_0.083deg_P1M-m, mlotst, 2000-2025)
       en el mismo recuadro.
  3. Calcula las series mensuales del Pacífico costero (2000-2025) de:
     - Nutrientes PISCES (NO3 0-50/50-150, Si 0-50/50-150, Si:N 50-150, PO4 50-150,
       nitraclina, chl_sup, phyc 0-50, nppv 0-100) ponderadas por e3t.
     - Física: TSM (desde data/processed/sst_monthly_pft_grid_2000_2025.nc, OSTIA L4)
       y capa de mezcla CM (mlotst de GLORYS12).
     Guardadas en <COMP>/derivados_fin2025/A2c_series_pacifico_2000_2025.csv.

Uso:
    venv/bin/python analysis/complementarios/02c_preparar_pacifico_2025.py
"""
import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import comun as c

BOX_PAC = dict(
    minimum_longitude=-117.5,
    maximum_longitude=-109.5,
    minimum_latitude=22.5,
    maximum_latitude=30.5,
)
PISCES_VARS = ["chl", "no3", "si", "po4", "phyc", "nppv", "fe", "o2"]
PFT_VARS = ["CHL", "DIATO", "DINO", "GREEN", "HAPTO", "MICRO", "NANO", "PICO", "PROCHLO", "PROKAR"]
LAYERS = {"0_50": (0.0, 50.0), "50_150": (50.0, 150.0), "0_100": (0.0, 100.0)}


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), *a, flush=True)


def find_mask_nc():
    candidates = [
        c.REPO / "manuscript/pacifico/salidas/mascaras/mascaras_dominios.nc",
        Path("/home/atlantis/atlantis_primary_producton/opp_pacifico/manuscript/pacifico/salidas/mascaras/mascaras_dominios.nc"),
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError("No se encontró mascaras_dominios.nc; ejecuta mascara_pacifico_costero.py primero.")


def extend_pft_2025(mask_nc):
    p24 = c.DATA / "processed/pft_monthly_statistics_pacifico_costero.nc"
    p25_raw = c.RAW2025
    out_nc = c.DATA / "processed/pft_monthly_statistics_pacifico_costero_2000_2025.nc"

    if out_nc.exists():
        ds = xr.open_dataset(out_nc)
        if len(ds.time) == 312:
            log("PFT Pacífico 2000-2025 ya existe:", out_nc)
            ds.close()
            return out_nc
        ds.close()

    log("Calculando meses de 2025 para pacifico_costero desde", p25_raw)
    ds24 = xr.open_dataset(p24)
    ds25 = xr.open_dataset(p25_raw)
    M = xr.open_dataset(mask_nc)
    assert np.allclose(M.latitude, ds25.latitude) and np.allclose(M.longitude, ds25.longitude), "malla 2025 distinta"
    mask = (M["pacifico_costero"] == 1).assign_coords(latitude=ds25.latitude, longitude=ds25.longitude)

    times = pd.DatetimeIndex(ds25.time.values)
    rows = {}
    for ym in times.to_period("M").unique():
        idx = np.where((times.year == ym.year) & (times.month == ym.month))[0]
        key = np.datetime64(f"{ym.year:04d}-{ym.month:02d}-01")
        r = {}
        for var in PFT_VARS:
            if var not in ds25:
                continue
            f = ds25[var].isel(time=idx).where(mask, drop=True).mean(dim="time")
            r[f"{var}_mean"] = float(f.mean(dim=["latitude", "longitude"]).values)
            r[f"{var}_std"] = float(f.std(dim=["latitude", "longitude"]).values)
            r[f"{var}_min"] = float(f.min(dim=["latitude", "longitude"]).values)
            r[f"{var}_max"] = float(f.max(dim=["latitude", "longitude"]).values)
            r[f"{var}_npix"] = int(np.isfinite(f.values).sum())
        rows[key] = r
        log(f"  PFT 2025-{ym.month:02d} CHL={r['CHL_mean']:.3f} DIATO={r['DIATO_mean']:.3f} npix={r['CHL_npix']}")

    df25 = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    df25.index = pd.to_datetime(df25.index)
    d25 = xr.Dataset({col: (["time"], df25[col].values) for col in df25.columns}, coords={"time": df25.index})

    comb = xr.concat([ds24, d25], dim="time")
    assert not pd.DatetimeIndex(comb.time.values).duplicated().any()
    assert len(comb.time) == 312, f"esperado 312 meses, obtenido {len(comb.time)}"
    comb.attrs = dict(ds24.attrs)
    comb.attrs["description"] = "Monthly statistics for PFT variables, dominio 'pacifico_costero' (2000-2025)"
    comb.attrs["extended_2025_from"] = str(p25_raw)
    comb.attrs["extended_date"] = pd.Timestamp.now().isoformat()
    comb.to_netcdf(out_nc)
    log("Escrito:", out_nc, f"({len(comb.time)} meses)")
    ds24.close(); ds25.close(); M.close()
    return out_nc


def _cmems_download_nc(out_path, **kwargs):
    """Abre el subset remoto y guarda con netcdf4 (en este venv h5netcdf falla sin h5py)."""
    import copernicusmarine as cm
    ds = cm.open_dataset(**kwargs)
    ds.load()
    ds.to_netcdf(out_path, engine="netcdf4")
    ds.close()


def download_pacifico_cmems():
    d_pac = c.COMP / "pacifico"
    d_pac.mkdir(parents=True, exist_ok=True)

    f_pis = d_pac / "pisces_pacifico_P1M_2000_2025.nc"
    if not f_pis.exists():
        log("Descargando PISCES Pacífico 2000-2025...")
        _cmems_download_nc(
            f_pis,
            dataset_id="cmems_mod_glo_bgc_my_0.25deg_P1M-m",
            variables=PISCES_VARS,
            start_datetime="2000-01-01T00:00:00",
            end_datetime="2025-12-31T23:59:59",
            minimum_depth=0,
            maximum_depth=200,
            **BOX_PAC,
        )
        log("Descargado:", f_pis, f_pis.stat().st_size)

    f_st = d_pac / "pisces_pacifico_static.nc"
    if not f_st.exists():
        log("Descargando PISCES Pacífico static...")
        _cmems_download_nc(
            f_st,
            dataset_id="cmems_mod_glo_bgc_my_0.25deg_static",
            minimum_depth=0,
            maximum_depth=200,
            **BOX_PAC,
        )
        log("Descargado:", f_st, f_st.stat().st_size)

    f_glo = d_pac / "glorys_pacifico_mlotst_2000_2025.nc"
    if not f_glo.exists():
        log("Descargando GLORYS12 mlotst Pacífico 2000-2025...")
        _cmems_download_nc(
            f_glo,
            dataset_id="cmems_mod_glo_phy_my_0.083deg_P1M-m",
            variables=["mlotst"],
            start_datetime="2000-01-01T00:00:00",
            end_datetime="2025-12-31T23:59:59",
            **BOX_PAC,
        )
        log("Descargado:", f_glo, f_glo.stat().st_size)

    return f_pis, f_st, f_glo


def map_4km_mask_to_grid(mask_nc, target_lat, target_lon, var_name="pacifico_costero", min_frac=0.5):
    """Mapea la máscara de 4 km a una rejilla más gruesa (PISCES 1/4° o GLORYS 1/12°):
    selecciona celdas donde >= min_frac de los píxeles de 4 km dentro de la celda pertenecen al dominio."""
    M = xr.open_dataset(mask_nc)
    la4 = M.latitude.values.astype(float)
    lo4 = M.longitude.values.astype(float)
    m4 = (M[var_name].values == 1)
    M.close()

    dlat = float(np.median(np.diff(target_lat)))
    dlon = float(np.median(np.diff(target_lon)))
    LA4, LO4 = np.meshgrid(la4, lo4, indexing="ij")
    i = np.round((LA4 - target_lat[0]) / dlat).astype(int)
    j = np.round((LO4 - target_lon[0]) / dlon).astype(int)
    ok = (i >= 0) & (i < len(target_lat)) & (j >= 0) & (j < len(target_lon))

    n_tot = np.zeros((len(target_lat), len(target_lon)), dtype=float)
    n_in = np.zeros((len(target_lat), len(target_lon)), dtype=float)
    np.add.at(n_tot, (i[ok], j[ok]), 1.0)
    np.add.at(n_in, (i[ok], j[ok]), m4[ok].astype(float))
    with np.errstate(invalid="ignore", divide="ignore"):
        frac = np.where(n_tot > 0, n_in / n_tot, 0.0)
    return frac >= min_frac, frac


def layer_weights(depth, e3t, z0, z1):
    bot = np.cumsum(e3t)
    top = bot - e3t
    return np.clip(np.minimum(bot, z1) - np.maximum(top, z0), 0, None)


def build_pacifico_series(mask_nc, f_pis, f_st, f_glo):
    # 1. PISCES en el Pacífico costero (misma lógica exacta que 02_nutrientes_pisces.py)
    ds = xr.open_dataset(f_pis)
    st = xr.open_dataset(f_st)
    lat_p = ds.latitude.values.astype(float)
    lon_p = ds.longitude.values.astype(float)
    mask_p, _ = map_4km_mask_to_grid(mask_nc, lat_p, lon_p, "pacifico_costero", min_frac=0.5)
    sea_p = np.isfinite(ds.no3.isel(time=0, depth=0).values)
    mask_p = mask_p & sea_p

    dep = ds.depth.values
    e3 = st.e3t.values
    k147 = int(np.argmin(np.abs(dep - 147.4)))
    deep150 = np.isfinite(ds.no3.isel(time=0, depth=k147).values)
    n_cells = int(mask_p.sum())
    n_deep = int((mask_p & deep150).sum())
    log(f"PISCES Pacífico costero: {n_cells} celdas 1/4° ({n_deep} con dato a {dep[k147]:.1f} m)")

    t_pis = c.monthly_index(ds.time.values)
    F = {}
    for name, var in [("NO3", "no3"), ("SI", "si"), ("PO4", "po4"), ("phyc", "phyc")]:
        X = ds[var].values
        for lay, (z0, z1) in LAYERS.items():
            if (name, lay) not in {
                ("NO3", "0_50"), ("NO3", "50_150"),
                ("SI", "0_50"), ("SI", "50_150"),
                ("PO4", "50_150"), ("phyc", "0_50"),
            }:
                continue
            w = layer_weights(dep, e3, z0, z1)[None, :, None, None]
            valid = np.isfinite(X)
            num = np.nansum(np.where(valid, X * w, 0), 1)
            den = np.sum(np.where(valid, w, 0), 1)
            with np.errstate(invalid="ignore", divide="ignore"):
                f = num / den
            if lay == "50_150":
                f = np.where(np.isfinite(X[:, k147]), f, np.nan)
            F[f"{name}_{lay}"] = f

    w100 = layer_weights(dep, e3, 0, 100)[None, :, None, None]
    P = ds["nppv"].values
    F["nppv_0_100"] = np.where(np.isfinite(P[:, 0]), np.nansum(np.where(np.isfinite(P), P * w100, 0), 1), np.nan)
    F["chl_sup"] = ds["chl"].isel(depth=0).values

    # Nitraclina (NO3 >= 1 µmol L-1)
    N = ds["no3"].values
    T, Zn, Y, Xn = N.shape
    ncl = np.full((T, Y, Xn), np.nan)
    ge = N >= 1.0
    first = np.where(ge.any(1), ge.argmax(1), -1)
    for k in range(Zn):
        sel = first == k
        if not sel.any():
            continue
        if k == 0:
            ncl[sel] = dep[0]
        else:
            n0 = N[:, k - 1][sel]
            n1 = N[:, k][sel]
            ncl[sel] = dep[k - 1] + (1.0 - n0) * (dep[k] - dep[k - 1]) / (n1 - n0)
    F["nitraclina"] = ncl
    sin_ncl = np.isfinite(N[:, 0]) & (first < 0)

    r = {}
    for k, f in F.items():
        r[k] = np.nanmean(np.where(mask_p[None], f, np.nan), axis=(1, 2))
    r["SiN_50_150"] = r["SI_50_150"] / r["NO3_50_150"]
    r["frac_sin_nitraclina"] = (sin_ncl & mask_p[None]).sum((1, 2)) / max(
        1, (np.isfinite(F["chl_sup"]) & mask_p[None]).sum((1, 2)).max()
    )
    df = pd.DataFrame(r, index=t_pis)
    ds.close(); st.close()

    # 2. TSM (OSTIA mensual en malla PFT 4 km, data/processed/sst_monthly_pft_grid_2000_2025.nc)
    ds_sst = xr.open_dataset(c.DATA / "processed/sst_monthly_pft_grid_2000_2025.nc")
    M = xr.open_dataset(mask_nc)
    m_pac4 = (M["pacifico_costero"].values == 1)
    M.close()
    assert ds_sst["SST"].shape[1:] == m_pac4.shape, "malla SST distinta"
    sst_vals = ds_sst["SST"].values
    t_sst = c.monthly_index(ds_sst.time.values)
    s_tsm = pd.Series(np.nanmean(np.where(m_pac4[None], sst_vals, np.nan), axis=(1, 2)), index=t_sst, name="TSM")
    ds_sst.close()

    # 3. Capa de mezcla (GLORYS12 mlotst)
    ds_glo = xr.open_dataset(f_glo)
    lat_g = ds_glo.latitude.values.astype(float)
    lon_g = ds_glo.longitude.values.astype(float)
    mask_g, _ = map_4km_mask_to_grid(mask_nc, lat_g, lon_g, "pacifico_costero", min_frac=0.5)
    sea_g = np.isfinite(ds_glo["mlotst"].isel(time=0).values)
    mask_g = mask_g & sea_g
    log(f"GLORYS Pacífico costero: {int(mask_g.sum())} celdas 1/12°")
    t_glo = c.monthly_index(ds_glo.time.values)
    cm_vals = ds_glo["mlotst"].values
    s_cm = pd.Series(np.nanmean(np.where(mask_g[None], cm_vals, np.nan), axis=(1, 2)), index=t_glo, name="CM")
    ds_glo.close()

    df = df.join(s_tsm, how="left").join(s_cm, how="left")
    df.index.name = "mes"
    out_csv = c.DER / "A2c_series_pacifico_2000_2025.csv"
    df.to_csv(out_csv)
    log("Escrito:", out_csv, f"({len(df)} meses, cols={list(df.columns)})")

    meta = {
        "dominio": "Pacífico costero (<=100 km, 23.0-30.0° N)",
        "pisces_celdas_1_4": n_cells,
        "pisces_celdas_con_dato_147m": n_deep,
        "glorys_celdas_1_12": int(mask_g.sum()),
        "pft_pixeles_4km": int(m_pac4.sum()),
        "rango": [str(df.index.min().date()), str(df.index.max().date())],
    }
    import json
    (c.DER / "A2c_metadatos_pacifico.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    return out_csv, meta


def main():
    ap = argparse.ArgumentParser()
    ap.parse_args()
    mask_nc = find_mask_nc()
    extend_pft_2025(mask_nc)
    f_pis, f_st, f_glo = download_pacifico_cmems()
    build_pacifico_series(mask_nc, f_pis, f_st, f_glo)
    log("Preparación Pacífico 2000-2025 COMPLETADA.")


if __name__ == "__main__":
    main()

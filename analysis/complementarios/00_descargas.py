#!/usr/bin/env python3
"""
Descargas de los análisis complementarios (subconjunto espacial del Golfo de California).

  pisces   CMEMS GLOBAL_MULTIYEAR_BGC_001_029, cmems_mod_glo_bgc_my_0.25deg_P1M-m (PISCES, mensual, 1/4°, sin
           asimilación de datos biogeoquímicos): chl, no3, si, po4, phyc, nppv, fe, o2; 0-200 m; 2000-2024 y 2025.
           También el campo estático (máscara, profundidad del fondo, grosor de las capas).
  modis8d  Clorofila MODIS-Aqua L3m de 8 días, 4 km (chlor_a), R2022.0 (DOI 10.5067/AQUA/MODIS/L3M/CHL/2022), del ERDDAP
           de NOAA CoastWatch (erdMH1chla8day_R2022SQ, mismo origen que la serie mensual de la revisión) o de su espejo.
  indices  NPGO (Di Lorenzo et al., 2008; o3d.org) y Modo Meridional del Pacífico (índice de TSM de Chiang y Vimont, 2004).
  catalogo Ficha y variables de GLOBAL_MULTIYEAR_BGC_001_029 (copernicusmarine describe), para documentarlas.
  anio2025 Insumos de 2025 de las series base de la revisión mayor, con los mismos productos que su 00_descargas.py:
           OSTIA reprocesado (TSM diaria), esfuerzo del viento WIND_GLO_PHY_L4_MY_012_006 (0.125°, media diaria) y GLORYS12
           mensual (mlotst, thetao, so); más Niño 3.4 y PDO actualizados (NOAA PSL). Se guardan en <EXT>/ext2025, sin tocar
           los datos de la revisión. El L3 diario de GlobColour de 2025 ya está en data/raw/pft_golfo_california_2025.nc.

Uso:  python3 00_descargas.py <fuente> [--out <dir>]
"""
import argparse
import json
import subprocess
import time
import urllib.request
from pathlib import Path

import comun as c

BOX = dict(minimum_longitude=-115.6, maximum_longitude=-104.4, minimum_latitude=19.4, maximum_latitude=32.6)
PISCES_VARS = ["chl", "no3", "si", "po4", "phyc", "nppv", "fe", "o2"]
MODIS_8D = [("https://coastwatch.pfeg.noaa.gov/erddap/griddap/erdMH1chla8day_R2022SQ", "chlor_a", "R2022.0 (NOAA CoastWatch WCN)"),
            ("https://upwell.pfeg.noaa.gov/erddap/griddap/erdMH1chla8day_R2022SQ", "chlor_a", "R2022.0 (NOAA upwell, espejo)")]


def log(*a):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), *a, flush=True)


def catalogo(out):
    d = out / "pisces"; d.mkdir(parents=True, exist_ok=True)
    f = d / "GLOBAL_MULTIYEAR_BGC_001_029_describe.json"
    r = subprocess.run(["copernicusmarine", "describe", "-p", "GLOBAL_MULTIYEAR_BGC_001_029", "--disable-progress-bar"],
                       capture_output=True, text=True, check=True)
    f.write_text(r.stdout)
    D = json.loads(r.stdout)
    lines = []
    for p in D["products"]:
        lines += [f"# {p['product_id']}: {p['title']}", "", p.get("description", "").strip(), ""]
        for ds in p["datasets"]:
            v = ds["versions"][0]; part = v["parts"][0]
            srv = [s for s in part["services"] if "arco" in s["service_name"]][:1] or part["services"][:1]
            lines.append(f"## {ds['dataset_id']} (versión {v['label']})")
            for var in srv[0]["variables"]:
                lines.append(f"- `{var['short_name']}`: {var.get('standard_name')} ({var.get('units')})")
            lines.append("")
    (d / "variables_PISCES.md").write_text("\n".join(lines))
    log("catalogo", f)


def pisces(out):
    import copernicusmarine as cm
    d = out / "pisces"; d.mkdir(parents=True, exist_ok=True)
    for f, t0, t1 in [(d / "pisces_P1M_2000_2024.nc", "2000-01-01", "2024-12-31"),
                      (d / "pisces_P1M_2025.nc", "2025-01-01", "2025-12-31")]:
        if f.exists():
            continue
        cm.subset(dataset_id="cmems_mod_glo_bgc_my_0.25deg_P1M-m", variables=PISCES_VARS,
                  start_datetime=f"{t0}T00:00:00", end_datetime=f"{t1}T23:59:59",
                  minimum_depth=0, maximum_depth=200, output_directory=str(d), output_filename=f.name,
                  disable_progress_bar=True, **BOX)
        log("pisces", f.name, f.stat().st_size)
    fs = d / "pisces_static.nc"
    if not fs.exists():
        cm.subset(dataset_id="cmems_mod_glo_bgc_my_0.25deg_static", output_directory=str(d), output_filename=fs.name,
                  minimum_depth=0, maximum_depth=200, disable_progress_bar=True, **BOX)
        log("pisces static", fs.stat().st_size)


def modis8d(out):
    d = out / "modis8d"; d.mkdir(parents=True, exist_ok=True)
    for base, var, label in MODIS_8D:
        try:
            urllib.request.urlopen(base + ".das", timeout=60).read(100)
        except Exception as e:
            log("modis8d no disponible:", base, e); continue
        for y in range(2002, c.FIN + 1):
            f = d / f"modis8d_chlor_a_{y}.nc"
            if f.exists() and f.stat().st_size > 0:
                continue
            t0 = f"{y}-07-01" if y == 2002 else f"{y}-01-01"
            q = (f".nc?{var}[({t0}T00:00:00Z):1:({y}-12-31T23:59:59Z)]"
                 f"[({BOX['maximum_latitude']}):1:({BOX['minimum_latitude']})]"
                 f"[({BOX['minimum_longitude']}):1:({BOX['maximum_longitude']})]")
            for k in range(5):
                try:
                    urllib.request.urlretrieve(base + q, f); log("modis8d", y, f.stat().st_size); break
                except Exception as e:
                    log("modis8d", y, "reintento", k, e); time.sleep(30)
        (d / "FUENTE.txt").write_text(f"{base}\nvariable {var}\nversión {label}\n")
        log("modis8d fuente", label)
        return
    raise SystemExit("ningún servidor de MODIS 8 días respondió")


def indices(out):
    d = out / "indices"; d.mkdir(parents=True, exist_ok=True)
    for name, url in [("NPGO.txt", "https://www.o3d.org/npgo/data/NPGO.txt"),
                      ("PMM.txt", "https://www.aos.wisc.edu/dvimont/MModes/RealTime/PMM.txt")]:
        urllib.request.urlretrieve(url, d / name)
        log("indice", name, (d / name).stat().st_size, url)


BOX_E = dict(minimum_longitude=-113.5, maximum_longitude=-104.9, minimum_latitude=21.5, maximum_latitude=31.6)  # margen oriental


def anio2025(out):
    """Insumos de 2025 para extender las series base de la revisión (TSM, olas de calor, surgencia, capa de mezcla,
    estratificación) con los mismos productos y recortes que la revisión mayor."""
    import copernicusmarine as cm
    import xarray as xr
    E = c.EXT2025
    y = 2025
    d = E / "ostia"; d.mkdir(parents=True, exist_ok=True)
    f = d / f"ostia_{y}.nc"
    if not f.exists():
        cm.subset(dataset_id="METOFFICE-GLO-SST-L4-REP-OBS-SST", variables=["analysed_sst"],
                  start_datetime=f"{y}-01-01T00:00:00", end_datetime=f"{y}-12-31T23:59:59",
                  output_directory=str(d), output_filename=f.name, disable_progress_bar=True, **BOX)
        log("ostia", y, f.stat().st_size)
    d = E / "viento"; d.mkdir(parents=True, exist_ok=True)
    f = d / f"stress_daily_{y}.nc"
    if not f.exists():
        ds_id = "cmems_obs-wind_glo_phy_my_l4_0.125deg_PT1H"
        ds = cm.open_dataset(dataset_id=ds_id, variables=["eastward_stress", "northward_stress"],
                             start_datetime=f"{y}-01-01T00:00:00", end_datetime=f"{y}-12-31T23:59:59", **BOX_E)
        daily = ds.resample(time="1D").mean().load()
        daily.attrs.update(ds.attrs); daily.attrs["source_dataset_id"] = ds_id
        daily.attrs["procesado"] = "media diaria de los valores horarios"
        daily.to_netcdf(f)
        log("viento", y, dict(daily.sizes))
    d = E / "glorys"; d.mkdir(parents=True, exist_ok=True)
    f = d / f"glorys_P1M_{y}.nc"
    if not f.exists():
        cm.subset(dataset_id="cmems_mod_glo_phy_my_0.083deg_P1M-m", variables=["mlotst", "thetao", "so"],
                  start_datetime=f"{y}-01-01T00:00:00", end_datetime=f"{y}-12-31T23:59:59",
                  minimum_depth=0, maximum_depth=115, output_directory=str(d), output_filename=f.name,
                  disable_progress_bar=True, **BOX)
        log("glorys", y, f.stat().st_size)
    d = out / "indices"; d.mkdir(parents=True, exist_ok=True)
    for name in ["nino34.long.anom.csv", "pdo.timeseries.sstens.csv"]:
        url = "https://psl.noaa.gov/data/timeseries/month/data/" + name
        urllib.request.urlretrieve(url, d / name)
        log("indice", name, (d / name).stat().st_size, url)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fuente", choices=["pisces", "modis8d", "indices", "catalogo", "anio2025"])
    ap.add_argument("--out", default=str(c.COMP))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    globals()[a.fuente](out)
    log(a.fuente, "TERMINADO")

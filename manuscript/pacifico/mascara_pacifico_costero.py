#!/usr/bin/env python3
"""
Máscaras de dominio sobre la malla del NetCDF diario de PFT (comparación Golfo vs. Pacífico).

Construye, en la malla exacta de data/raw/pft_golfo_california_2000_2024.nc:
  - golfo:              polígono del Golfo de California (misma función que
                        src/pipeline/preprocess_pft_data.py; 13,928 píxeles esperados)
  - pacifico_costero:   franja del Pacífico frente a Baja California, a <= DIST km de la costa
                        continental, entre LAT_MIN y LAT_MAX.

Definición de la franja del Pacífico (todo se deriva de los propios datos, sin capas externas):
  1. Tierra = píxeles sin ningún dato válido de CHL durante el año de muestra (--anio-muestra).
  2. Tierra continental = componente conexa de tierra más grande (8-conectividad); las islas
     (p. ej., Cedros) no cuentan como costa, pero tampoco se incluyen como océano.
  3. Distancia de cada píxel oceánico al píxel de costa continental más cercano, por gran
     círculo (árbol k-d sobre coordenadas cartesianas en la esfera; radio 6371 km).
  4. Lado Pacífico = en cada fila de latitud, píxeles oceánicos al oeste del píxel de tierra
     continental más occidental de esa fila (la costa pacífica de la península).
  5. Se excluyen los píxeles del polígono del golfo y las filas fuera de [LAT_MIN, LAT_MAX].
El script informa las filas en las que la franja toca el borde oeste del recuadro (franja
truncada): con el recuadro de descarga (117° O), la franja de 100 km queda completa hasta ~30° N.

Uso (desde la raíz del repositorio):
    python3 manuscript/pacifico/mascara_pacifico_costero.py \
        --raw data/raw/pft_golfo_california_2000_2024.nc --dist-km 100 --lat-min 23.0 --lat-max 30.0
Salida: manuscript/pacifico/salidas/mascaras/mascaras_dominios.nc, mascaras_dominios.png, mascaras_resumen.md
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "pipeline"))
R_EARTH = 6371.0


def xyz(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


def land_from_data(ds, var, year):
    """True donde no hay ningún dato válido de `var` en todo el año de muestra."""
    sub = ds[var].sel(time=slice(f"{year}-01-01", f"{year}-12-31"))
    valid_any = np.zeros((ds.sizes["latitude"], ds.sizes["longitude"]), bool)
    for i in range(0, sub.sizes["time"], 31):  # por bloques para no cargar el año completo
        valid_any |= np.isfinite(sub.isel(time=slice(i, i + 31)).values).any(axis=0)
    return ~valid_any


def build(ds, gulf_mask, dist_km, lat_min, lat_max, year, var="CHL"):
    lat = ds.latitude.values; lon = ds.longitude.values
    LON, LAT = np.meshgrid(lon, lat)
    land = land_from_data(ds, var, year)
    lab, n = ndimage.label(land, structure=np.ones((3, 3)))
    sizes = ndimage.sum(land, lab, index=np.arange(1, n + 1))
    mainland = lab == (1 + int(np.argmax(sizes)))
    # costa continental: tierra continental con al menos un vecino que no es tierra continental
    coast = mainland & ndimage.binary_dilation(~mainland, structure=np.ones((3, 3)))
    tree = cKDTree(xyz(LAT[coast], LON[coast]))
    ocean = ~land
    d_chord, _ = tree.query(xyz(LAT[ocean], LON[ocean]))
    dist = np.full(LAT.shape, np.nan)
    dist[ocean] = 2 * R_EARTH * np.arcsin(np.clip(d_chord / 2, 0, 1))
    # lado Pacífico: al oeste del primer píxel de tierra continental de cada fila
    west_side = np.zeros(LAT.shape, bool)
    for i in range(LAT.shape[0]):
        cols = np.where(mainland[i])[0]
        if len(cols):
            west_side[i, :cols.min()] = True
    lat_ok = (LAT >= lat_min) & (LAT <= lat_max)
    pac = ocean & west_side & lat_ok & (dist <= dist_km) & ~gulf_mask
    # filas con franja truncada por el borde oeste del recuadro
    trunc = [float(lat[i]) for i in range(LAT.shape[0]) if pac[i, 0]]
    return pac, dist, land, mainland, trunc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw/pft_golfo_california_2000_2024.nc")
    ap.add_argument("--dist-km", type=float, default=100.0)
    ap.add_argument("--lat-min", type=float, default=23.0)
    ap.add_argument("--lat-max", type=float, default=30.0)
    ap.add_argument("--anio-muestra", type=int, default=2010)
    ap.add_argument("--out", default=str(Path(__file__).with_name("salidas") / "mascaras"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    ds = xr.open_dataset(a.raw)
    import config_gulf_california as cgc
    if not Path(cgc.SHAPEFILE_PATH).exists():
        raise RuntimeError(f"No existe el shapefile del golfo: {cgc.SHAPEFILE_PATH}")
    gulf = cgc.get_gulf_of_california_filter(ds, use_shapefile=True).values.astype(bool)
    pac, dist, land, mainland, trunc = build(ds, gulf, a.dist_km, a.lat_min, a.lat_max, a.anio_muestra)

    m = xr.Dataset({"golfo": (("latitude", "longitude"), gulf.astype("i1")),
                    "pacifico_costero": (("latitude", "longitude"), pac.astype("i1")),
                    "distancia_costa_km": (("latitude", "longitude"), dist.astype("f4")),
                    "tierra": (("latitude", "longitude"), land.astype("i1"))},
                   coords={"latitude": ds.latitude, "longitude": ds.longitude})
    m.attrs.update({"dist_km": a.dist_km, "lat_min": a.lat_min, "lat_max": a.lat_max,
                    "anio_muestra_tierra": a.anio_muestra, "fuente": a.raw,
                    "shapefile_golfo": str(cgc.SHAPEFILE_PATH),
                    "filas_truncadas_borde_oeste": str(trunc)})
    m.to_netcdf(out / "mascaras_dominios.nc")

    LON, LAT = np.meshgrid(ds.longitude.values, ds.latitude.values)
    def info(k):
        mm = m[k].values.astype(bool)
        return (f"| {k} | {int(mm.sum()):,} | {LAT[mm].min():.2f}–{LAT[mm].max():.2f} | "
                f"{LON[mm].min():.2f}–{LON[mm].max():.2f} |")
    lines = ["# Máscaras de dominio", "",
             f"Malla: {ds.sizes['latitude']} × {ds.sizes['longitude']} píxeles; tierra derivada del año {a.anio_muestra} "
             f"({int(land.sum()):,} píxeles; continental {int(mainland.sum()):,}).", "",
             "| Máscara | Píxeles | Latitud | Longitud |", "|---|---:|---|---|", info("golfo"), info("pacifico_costero"), "",
             f"Franja: ≤ {a.dist_km:g} km de la costa continental, {a.lat_min}–{a.lat_max}° N, lado oeste de la península.",
             f"Distancia media a la costa en la franja: {np.nanmean(dist[pac]):.1f} km.",
             f"Filas con la franja truncada por el borde oeste (117° O): {len(trunc)}"
             + (f" (latitudes {min(trunc):.2f}–{max(trunc):.2f})." if trunc else "."),
             f"Píxeles del golfo esperados: 13,928 (obtenidos: {int(gulf.sum()):,})."]
    (out / "mascaras_resumen.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pcolormesh(ds.longitude, ds.latitude, np.where(land, 1, np.nan), cmap="Greys", vmin=0, vmax=2, shading="auto")
    ax.pcolormesh(ds.longitude, ds.latitude, np.where(gulf, 1, np.nan), cmap="Blues", vmin=0, vmax=1.6, shading="auto")
    ax.pcolormesh(ds.longitude, ds.latitude, np.where(pac, 1, np.nan), cmap="Oranges", vmin=0, vmax=1.6, shading="auto")
    ax.set_title("Dominios: golfo (azul) y franja costera del Pacífico (naranja)", fontsize=9)
    ax.set_aspect(1 / np.cos(np.radians(26)))
    fig.savefig(out / "mascaras_dominios.png", dpi=150, bbox_inches="tight")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Funciones comunes de los análisis complementarios (copiadas de la revisión mayor, entrega_revision/scripts/comun.py,
con las mismas convenciones): polígono del golfo (13,928 píxeles de 4 km en la malla GlobColour), bandas de latitud,
anomalías log10 desestacionalizadas, Pettitt, escalón forzado con efectos de mes, errores de Newey-West (12 rezagos),
grados de libertad efectivos (Pyper y Peterman, 1998), Benjamini-Hochberg y permutaciones de años completos.
Añade: Mann-Kendall modificado (Hamed y Rao, 1998) con pendiente de Sen e IC, permutación y bootstrap de años
para series anuales, STARS (Rodionov, 2004, 2006) con peso de Huber y preblanqueo IP4, y vara quebrada.

Rutas: se pueden cambiar con variables de entorno OPP_DATA (carpeta data/ del repositorio con el L3 diario),
OPP_EXT (datos externos de la revisión) y OPP_REV (entrega de la revisión mayor con sus tablas).
Año final: OPP_FIN = 2025 (por defecto; series base extendidas en <OPP_EXT>/ext2025 por 00b_series_base_2025.py,
salidas en salidas/) o 2024 (entrega anterior, salidas en salidas_fin2024/).
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests

# ------------------------------------------------------------------ rutas por defecto
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DATA = Path(os.environ.get("OPP_DATA", "/home/atlantis/atlantis_primary_producton/ocean_primary_production/data"))
RAW = DATA / "raw/pft_golfo_california_2000_2024.nc"
NC_POL = DATA / "processed/pft_monthly_statistics_poligono.nc"
SHP = REPO / "results/satellite/figures/shapefiles/regionmarinamx.shp"
INDICES = DATA / "raw"
EXT = Path(os.environ.get("OPP_EXT", "/home/atlantis/datos_revision"))
COMP = EXT / "complementarios"                       # descargas y series intermedias de estos análisis (fuera de git)
REV = Path(os.environ.get("OPP_REV", "/home/atlantis/entrega_reanalisis_wt/entrega_revision"))
SEED = 20261202
EXCL = ("2016-06-01", "2018-05-31")                  # ventana de discontinuidades instrumentales (OLCI-A y 2018)
# Año final de las series (OPP_FIN): 2025 por defecto; OPP_FIN=2024 reproduce la entrega anterior (commit 15203fd).
FIN = int(os.environ.get("OPP_FIN", "2025"))
assert FIN in (2024, 2025), "OPP_FIN debe ser 2024 o 2025"
EXT2025 = EXT / "ext2025"                             # series base de la revisión extendidas a 2025 (fuera de git)
RAW2025 = DATA / "raw/pft_golfo_california_2025.nc"  # L3 diario de GlobColour de 2025 (misma malla y producto)
RAWS = [RAW] + ([RAW2025] if FIN >= 2025 else [])
BASE = EXT2025 if FIN >= 2025 else EXT                # pasada mensual de la revisión (derivados/pasada_mensual.csv)
TAB_BASE = EXT2025 / "tablas" if FIN >= 2025 else REV / "tablas"   # T3_covariables_mensuales.csv
T1 = REV / "tablas" / "T1_series_mensuales.csv"       # CHL MODIS-Aqua mensual R2022.0 (revisión; hasta octubre de 2024)
OUT = HERE / "salidas" if FIN == 2025 else HERE / f"salidas_fin{FIN}"
DER = COMP / "derivados" if FIN == 2024 else COMP / f"derivados_fin{FIN}"   # series intermedias (fuera de git)
DER.mkdir(parents=True, exist_ok=True)
PERIOD_A, PERIOD_B = (2003, 2011), (2013, FIN)
BREAK = "2012-11-01"

G5 = ["DIATO", "DINO", "GREEN", "HAPTO", "PROKAR"]
PFT9 = ["DIATO", "DINO", "GREEN", "HAPTO", "PROKAR", "PROCHLO", "MICRO", "NANO", "PICO"]
REGIONS = {"Alto Golfo": (30.0, 32.5), "Grandes Islas": (28.0, 30.0), "Golfo central": (25.5, 28.0),
           "Golfo sur": (23.0, 25.5), "Entrada": (19.0, 23.0)}
REG_EN = {"Polígono": "Whole Gulf", "Alto Golfo": "Upper Gulf", "Grandes Islas": "Midriff Islands",
          "Golfo central": "Central Gulf", "Golfo sur": "Southern Gulf", "Entrada": "Entrance"}
NW_LAGS = 12


# ------------------------------------------------------------------ polígono y regiones
def gulf_polygon():
    import shapefile
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    sf = shapefile.Reader(str(SHP))
    geoms = []
    for s in sf.shapes():
        parts = list(s.parts) + [len(s.points)]
        rings = [s.points[parts[i]:parts[i + 1]] for i in range(len(parts) - 1)]
        geoms.append(Polygon(rings[0], rings[1:]))
    return unary_union(geoms)


def polygon_mask(lat, lon):
    """Máscara booleana (lat, lon) de centros de píxel dentro del polígono (igual que config_gulf_california)."""
    import shapely
    poly = gulf_polygon()
    LON, LAT = np.meshgrid(lon, lat)
    return shapely.contains_xy(poly, LON, LAT)


def region_masks(lat, lon, poly_mask):
    LAT = np.broadcast_to(np.asarray(lat)[:, None], poly_mask.shape)
    out = {"Polígono": poly_mask}
    for r, (lo, hi) in REGIONS.items():
        out[r] = poly_mask & (LAT >= lo) & (LAT < hi)
    return out


# ------------------------------------------------------------------ series
def monthly_index(t):
    return pd.DatetimeIndex(t).to_period("M").to_timestamp()


def deseason(s):
    return s - s.groupby(s.index.month).transform("mean")


def log_anom(s):
    s = s[s > 0]
    return deseason(np.log10(s))


def pct_change(s, a=("2005", "2009"), b=("2015", "2019"), balanced=False):
    def m(x):
        x = x.dropna()
        return x.groupby(x.index.month).mean().mean() if balanced else x.mean()
    ma, mb = m(s[a[0]:a[1]]), m(s[b[0]:b[1]])
    return 100 * (mb / ma - 1), ma, mb


# ------------------------------------------------------------------ puntos de cambio
def pettitt(x):
    x = np.asarray(x, float); n = len(x)
    U = np.array([np.sign(x[:t, None] - x[None, t:]).sum() for t in range(1, n)])
    k = int(np.argmax(np.abs(U))); K = abs(U[k])
    p = 2 * np.exp(-6 * K ** 2 / (n ** 3 + n ** 2))
    return k + 1, int(K), float(min(p, 1.0))


def _ssr(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    r = y - X @ b
    return float(r @ r), b


def step_search(y, n_perm=500, seed=0):
    """y ~ efectos de mes + escalón(t >= tau), tau en 20-80 % del registro; p por permutación de bloques de 12 meses."""
    y = y.dropna(); n = len(y); v = y.values
    M = pd.get_dummies(y.index.month).values.astype(float)
    ssr0, _ = _ssr(M, v)
    best = None
    for tau in range(int(.2 * n), int(.8 * n)):
        s, b = _ssr(np.hstack([M, (np.arange(n) >= tau).astype(float)[:, None]]), v)
        if best is None or s < best[0]:
            best = (s, tau, b[-1])
    s1, tau, delta = best
    F = (ssr0 - s1) / (s1 / (n - 13))
    rng = np.random.default_rng(seed)
    blocks = [v[i:i + 12] for i in range(0, n, 12)]
    Fs = []
    for _ in range(n_perm):
        vp = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])[:n]
        s0p, _ = _ssr(M, vp)
        sb = min(_ssr(np.hstack([M, (np.arange(n) >= t).astype(float)[:, None]]), vp)[0]
                 for t in range(int(.2 * n), int(.8 * n), 3))
        Fs.append((s0p - sb) / (sb / (n - 13)))
    p = (np.sum(np.array(Fs) >= F) + 1) / (len(Fs) + 1)
    return y.index[tau], float(delta), float(F), float(p)


def change_points(s_log, n_perm=500):
    """s_log: serie en log10 (sin desestacionalizar). Pettitt sobre la desestacionalizada + modelo de escalón."""
    s_log = s_log.dropna()
    k, K, p = pettitt(deseason(s_log).values)
    tau, delta, F, pp = step_search(s_log, n_perm=n_perm)
    return {"pettitt_fecha": f"{s_log.index[k]:%Y-%m}", "pettitt_K": K, "pettitt_p": p,
            "escalon_fecha": f"{tau:%Y-%m}", "escalon_delta_log10": delta, "escalon_factor": 10 ** delta,
            "escalon_F": F, "escalon_p_perm": pp}


def forced_step(y, date, n_perm=500, seed=0):
    """y ~ efectos de mes + escalón(t >= date). Delta con IC y p de Newey-West y p por permutación de bloques."""
    y = y.dropna(); n = len(y)
    M = pd.get_dummies(y.index.month).astype(float).values
    D = (y.index >= pd.Timestamp(date)).astype(float)[:, None]
    X = np.hstack([M, D])
    fit = sm.OLS(y.values, X).fit(cov_type="HAC", cov_kwds={"maxlags": NW_LAGS})
    d, se = fit.params[-1], fit.bse[-1]
    s0, _ = _ssr(M, y.values); s1, _ = _ssr(X, y.values)
    F = (s0 - s1) / (s1 / (n - 13))
    rng = np.random.default_rng(seed); v = y.values
    blocks = [v[i:i + 12] for i in range(0, n, 12)]
    Fs = []
    for _ in range(n_perm):
        vp = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])[:n]
        a, _ = _ssr(M, vp); b, _ = _ssr(X, vp)
        Fs.append((a - b) / (b / (n - 13)))
    pp = (np.sum(np.array(Fs) >= F) + 1) / (len(Fs) + 1)
    return {"fecha_forzada": str(date), "delta": float(d), "IC95_inf": float(d - 1.96 * se), "IC95_sup": float(d + 1.96 * se),
            "p_NW": float(fit.pvalues[-1]), "p_perm": float(pp), "n": n}


def nw_trend(y, per_year=True):
    """Pendiente MCO contra el tiempo (meses) con errores HAC de Newey-West (12 rezagos)."""
    y = y.dropna()
    t = (y.index.year - y.index.year[0]) * 12 + (y.index.month - y.index.month[0])
    X = sm.add_constant(np.asarray(t, float))
    f = sm.OLS(y.values, X).fit(cov_type="HAC", cov_kwds={"maxlags": NW_LAGS})
    k = 12 if per_year else 1
    b, se = f.params[1] * k, f.bse[1] * k
    return {"pendiente": float(b), "IC95_inf": float(b - 1.96 * se), "IC95_sup": float(b + 1.96 * se),
            "p_NW": float(f.pvalues[1]), "n": len(y), "media": float(y.mean())}


def ols_nw(y, X):
    X = sm.add_constant(X)
    return sm.OLS(y, X, missing="drop").fit(cov_type="HAC", cov_kwds={"maxlags": NW_LAGS})


# ------------------------------------------------------------------ correlación con grados de libertad efectivos
def acf(x, nlags):
    x = np.asarray(x, float); x = x - x.mean(); n = len(x); c0 = x @ x / n
    return np.array([1.0] + [(x[:-k] @ x[k:]) / n / c0 for k in range(1, nlags + 1)])


def neff_pyper_peterman(x, y):
    """Pyper y Peterman (1998): 1/N* = 1/N + (2/N) sum_{j=1}^{N/5} ((N-j)/N) rho_xx(j) rho_yy(j)."""
    n = len(x); J = max(1, n // 5)
    rx, ry = acf(x, J), acf(y, J)
    s = sum((n - j) / n * rx[j] * ry[j] for j in range(1, J + 1))
    inv = 1 / n + 2 / n * s
    return float(min(n, max(3.0, 1 / inv)))


def corr_neff(x, y):
    d = pd.concat([x, y], axis=1, join="inner").dropna()
    if len(d) < 5 or d.iloc[:, 0].std() == 0 or d.iloc[:, 1].std() == 0:
        return dict(n=len(d), r=np.nan, n_eff=np.nan, p=np.nan)
    r = float(np.corrcoef(d.iloc[:, 0], d.iloc[:, 1])[0, 1])
    ne = neff_pyper_peterman(d.iloc[:, 0].values, d.iloc[:, 1].values)
    t = r * np.sqrt((ne - 2) / max(1e-12, 1 - r ** 2))
    p = float(2 * stats.t.sf(abs(t), max(1.0, ne - 2)))
    return dict(n=len(d), r=r, n_eff=ne, p=p)


def bh(p):
    p = np.asarray(p, float); q = np.full_like(p, np.nan); m = np.isfinite(p)
    if m.any():
        q[m] = multipletests(p[m], method="fdr_bh")[1]
    return q


def block_perm_mean_diff(s, a, b, n_perm=10000, seed=0):
    """Diferencia de medias entre dos periodos (años completos), permutando años completos (bloques de 12 meses)."""
    s = s.dropna()
    ya = list(range(int(a[0]), int(a[1]) + 1)); yb = list(range(int(b[0]), int(b[1]) + 1))
    by = {y: s[s.index.year == y].values for y in ya + yb if (s.index.year == y).any()}
    ya = [y for y in ya if y in by]; yb = [y for y in yb if y in by]
    obs = np.concatenate([by[y] for y in yb]).mean() - np.concatenate([by[y] for y in ya]).mean()
    allY = ya + yb; rng = np.random.default_rng(seed); cnt = 0
    for _ in range(n_perm):
        p = rng.permutation(allY)
        A, B = p[:len(ya)], p[len(ya):]
        d = np.concatenate([by[y] for y in B]).mean() - np.concatenate([by[y] for y in A]).mean()
        cnt += abs(d) >= abs(obs)
    return float(obs), float((cnt + 1) / (n_perm + 1))


# ------------------------------------------------------------------ índices climáticos (mismo formato que granger_robusto.py)
INDEX_FILES = {"NINO34": "nino34.long.anom.csv", "PDO": "pdo.timeseries.sstens.csv", "MEI": "mei.exttimeseries.csv"}


def load_index(name, path=None):
    if path is None and FIN >= 2025 and (COMP / "indices" / INDEX_FILES[name]).exists():
        path = COMP / "indices"                         # Niño 3.4 y PDO actualizados (00_descargas.py anio2025)
    path = Path(path or INDICES) / INDEX_FILES[name]
    if name == "MEI":
        rows = []
        for line in open(path):
            p = line.strip().split()
            if not p or not p[0].isdigit() or len(p) < 13:
                continue
            for m, v in enumerate(p[1:13]):
                try:
                    v = float(v)
                except ValueError:
                    continue
                if v > -90:
                    rows.append((pd.Timestamp(int(p[0]), m + 1, 1), v))
        return pd.Series(dict(rows), name=name).sort_index()
    df = pd.read_csv(path, skiprows=1, header=None, names=["Date", name])
    df["Date"] = pd.to_datetime(df["Date"].astype(str).str.strip())
    df[name] = pd.to_numeric(df[name], errors="coerce")
    df = df[df[name] > -90].dropna()
    s = df.set_index("Date")[name]
    s.index = s.index.to_period("M").to_timestamp()
    return s


def load_pol(nc=None):
    import xarray as xr
    ds = xr.open_dataset(nc or NC_POL)
    t = monthly_index(ds.time.values)
    return pd.DataFrame({v[:-5]: ds[v].values for v in ds.data_vars if v.endswith("_mean")}, index=t)


# ------------------------------------------------------------------ figuras
MM = 1 / 25.4
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d9d8d4"
COL = {"DIATO": "#2a78d6", "DINO": "#eb6834", "GREEN": "#1baf7a", "HAPTO": "#eda100", "PROKAR": "#008300"}


def style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "Nimbus Sans", "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5,
        "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7, "axes.linewidth": 0.6,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
        "axes.spines.top": False, "axes.spines.right": False, "mathtext.default": "regular",
        "mathtext.fontset": "custom", "mathtext.rm": "Nimbus Sans", "mathtext.it": "Nimbus Sans:italic",
        "mathtext.bf": "Nimbus Sans:bold", "mathtext.sf": "Nimbus Sans",
        "pdf.fonttype": 42, "ps.fonttype": 42, "lines.linewidth": 1.0, "axes.titlelocation": "left"})
    return plt


def save(fig, out, name):
    """PNG y TIFF (LZW) RGB a 300 ppp."""
    import matplotlib.pyplot as plt
    from PIL import Image
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)
    im = Image.open(out / f"{name}.png").convert("RGB")
    im.save(out / f"{name}.png", dpi=(300, 300))
    im.save(out / f"{name}.tif", compression="tiff_lzw", dpi=(300, 300))
    return im.size


def letter(ax, s, x=-0.09, y=1.0):
    ax.text(x, y, f"({s})", transform=ax.transAxes, fontsize=9, fontweight="bold", va="bottom", ha="right", color=INK)


# ------------------------------------------------------------------ añadidos de los análisis complementarios
def exclude_window(s, window=EXCL):
    """Copia de la serie con NaN entre junio de 2016 y mayo de 2018 (sensibilidad a las discontinuidades instrumentales)."""
    s = s.copy()
    s[(s.index >= pd.Timestamp(window[0])) & (s.index <= pd.Timestamp(window[1]))] = np.nan
    return s


def pasada_series(variable, dominio):
    """Serie mensual estándar (media temporal por píxel y luego espacial) de la pasada diaria de la revisión mayor.
    dominio: 'Polígono', una región de REGIONS o 'mascara:d' (profundidad >= 50 m y >= 10 km de la costa)."""
    P = pd.read_csv(BASE / "derivados" / "pasada_mensual.csv", parse_dates=["mes"])
    key = "mascara:d_prof_ge50m_y_dist_ge10km" if dominio == "mascara:d" else f"region:{dominio}"
    s = P[(P.variable == variable) & (P.dominio == key)].set_index("mes")["estandar"].sort_index()
    s.index.name = None
    return s


def covariables():
    """Covariables mensuales de la revisión mayor (T3_covariables_mensuales.csv): {nombre: DataFrame mes x región}."""
    C = pd.read_csv(TAB_BASE / "T3_covariables_mensuales.csv", parse_dates=["mes"])
    return {k: g.drop(columns="covariable").set_index("mes").sort_index() for k, g in C.groupby("covariable")}


def load_npgo(path=None):
    path = Path(path or COMP / "indices" / "NPGO.txt")
    rows = []
    for line in open(path):
        p = line.split()
        if len(p) >= 3 and not line.lstrip().startswith("#"):
            try:                                   # el archivo usa notación científica (2.0260000e+03)
                rows.append((pd.Timestamp(int(float(p[0])), int(float(p[1])), 1), float(p[2])))
            except ValueError:
                continue
    return pd.Series(dict(rows), name="NPGO").sort_index()


def load_pmm(path=None):
    """Modo Meridional del Pacífico, índice de TSM (columna SST de Vimont / Chiang y Vimont, 2004)."""
    path = Path(path or COMP / "indices" / "PMM.txt")
    rows = []
    for line in open(path):
        p = line.split()
        if len(p) >= 3 and p[0].isdigit():
            rows.append((pd.Timestamp(int(p[0]), int(p[1]), 1), float(p[2])))
    return pd.Series(dict(rows), name="PMM").sort_index()


def sen_slope_ci(t, x, var_s, alpha=0.05):
    """Pendiente de Sen con IC (Gilbert, 1987) a partir de la varianza de S (aquí la de Hamed y Rao)."""
    t = np.asarray(t, float); x = np.asarray(x, float)
    ok = np.isfinite(x); t, x = t[ok], x[ok]
    i, j = np.triu_indices(len(x), 1)
    sl = np.sort((x[j] - x[i]) / (t[j] - t[i]))
    N = len(sl); z = stats.norm.ppf(1 - alpha / 2); C = z * np.sqrt(var_s)
    lo = int(np.floor((N - C) / 2)) - 1; hi = int(np.ceil((N + C) / 2))
    return float(np.median(sl)), float(sl[max(lo, 0)]), float(sl[min(hi, N - 1)])


def mk_hamed_rao(years, x):
    """Mann-Kendall modificado de Hamed y Rao (1998) (pymannkendall) y pendiente de Sen por año con IC95 %."""
    import pymannkendall as mk
    x = pd.Series(np.asarray(x, float), index=np.asarray(years))
    x = x.dropna()
    if len(x) < 8 or x.std() == 0:
        return dict(n=len(x), sen=np.nan, sen_IC95_inf=np.nan, sen_IC95_sup=np.nan, tau=np.nan, p_MK_HR=np.nan)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        r = mk.hamed_rao_modification_test(x.values)
    var_s, p, metodo = r.var_s, r.p, "Hamed-Rao"
    if not np.isfinite(var_s) or var_s <= 0 or not np.isfinite(p):   # corrección no definida: MK original (con empates)
        o = mk.original_test(x.values); var_s, p, metodo = o.var_s, o.p, "MK original (corrección HR no definida)"
    sen, lo, hi = sen_slope_ci(x.index.values, x.values, var_s)
    return dict(n=len(x), sen=sen, sen_IC95_inf=lo, sen_IC95_sup=hi, tau=float(r.Tau), p_MK_HR=float(p), metodo_MK=metodo)


def perm_years(x, a=PERIOD_A, b=PERIOD_B, n_perm=10000, n_boot=5000, seed=SEED):
    """Serie anual (índice = año). Diferencia de medias (b - a), p por permutación de años completos y
    IC95 % por bootstrap de años dentro de cada periodo."""
    x = pd.Series(x).dropna()
    A = x[(x.index >= a[0]) & (x.index <= a[1])].values; B = x[(x.index >= b[0]) & (x.index <= b[1])].values
    if len(A) < 3 or len(B) < 3:
        return dict(n_a=len(A), n_b=len(B), media_a=np.nan, media_b=np.nan, dif=np.nan, IC95_inf=np.nan, IC95_sup=np.nan, p_perm=np.nan)
    obs = B.mean() - A.mean(); allv = np.r_[A, B]; rng = np.random.default_rng(seed)
    cnt = sum(abs(p[len(A):].mean() - p[:len(A)].mean()) >= abs(obs) - 1e-12 for p in (rng.permutation(allv) for _ in range(n_perm)))
    bs = [rng.choice(B, len(B)).mean() - rng.choice(A, len(A)).mean() for _ in range(n_boot)]
    return dict(n_a=len(A), n_b=len(B), media_a=float(A.mean()), media_b=float(B.mean()), dif=float(obs),
                IC95_inf=float(np.percentile(bs, 2.5)), IC95_sup=float(np.percentile(bs, 97.5)), p_perm=float((cnt + 1) / (n_perm + 1)))


def pettitt_years(x):
    """Pettitt sobre una serie anual: primer año del nuevo régimen, K, p aproximada y medias antes/después."""
    x = pd.Series(x).dropna()
    if len(x) < 8:
        return dict(pettitt_anio=np.nan, pettitt_K=np.nan, pettitt_p=np.nan, media_antes=np.nan, media_despues=np.nan)
    k, K, p = pettitt(x.values)
    return dict(pettitt_anio=int(x.index[k]), pettitt_K=K, pettitt_p=p,
                media_antes=float(x.iloc[:k].mean()), media_despues=float(x.iloc[k:].mean()))


def boot_years_ci(stat, groups, n_boot=5000, seed=SEED):
    """IC95 % por bootstrap de años completos. groups: dict año -> datos; stat: función de una lista de años."""
    rng = np.random.default_rng(seed); ys = list(groups)
    v = [stat([ys[i] for i in rng.integers(0, len(ys), len(ys))]) for _ in range(n_boot)]
    return float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))


# ------------------------------------------------------------------ STARS (Rodionov 2004, 2006)
def ip4_rho(x, m):
    """AR(1) por el método IP4 de Rodionov (2006): mediana de las estimaciones MCO de rezago 1 en submuestras de
    longitud m y cuatro correcciones de proporcionalidad inversa (a1 = a + 1/m; a_k+1 = a_k + |a_k|/m)."""
    x = np.asarray(x, float); est = []
    for i in range(0, len(x) - m + 1):
        s = x[i:i + m] - x[i:i + m].mean()
        d = s[:-1] @ s[:-1]
        if d > 0:
            est.append((s[:-1] @ s[1:]) / d)
    if not est:
        return 0.0
    a = float(np.median(est)) + 1.0 / m
    for _ in range(3):
        a = a + abs(a) / m
    return float(min(max(a, 0.0), 0.99))


def _huber_mean(v, sigma, H):
    v = np.asarray(v, float); mu = v.mean()
    if sigma <= 0:
        return mu
    dev = np.abs(v - mu) / sigma
    w = np.where(dev > H, H / np.maximum(dev, 1e-12), 1.0)
    return float((w * v).sum() / w.sum())


def stars(x, L=5, p=0.10, H=1.0, prewhiten=True, m=None):
    """Prueba secuencial de cambio de régimen (STARS; Rodionov 2004) con peso de Huber y preblanqueo IP4 (Rodionov 2006).
    x: pd.Series anual (sin NaN). Devuelve (lista de cambios, rho, serie de medias de régimen en unidades originales).
    Cada cambio: año (primer año del régimen nuevo), RSI y diferencia de medias entre regímenes (unidades de x)."""
    x = pd.Series(x).dropna().astype(float)
    m = m or L
    rho = ip4_rho(x.values, m) if prewhiten else 0.0
    if rho > 0:
        y = pd.Series(x.values[1:] - rho * x.values[:-1], index=x.index[1:])
    else:
        y = x.copy()
    v = y.values; n = len(v)
    if n < 2 * L:
        return [], rho, pd.Series(np.nan, index=x.index)
    sig2 = np.mean([np.var(v[i:i + L], ddof=1) for i in range(n - L + 1)])
    sig = np.sqrt(sig2)
    diff = stats.t.ppf(1 - p / 2, 2 * L - 2) * np.sqrt(2 * sig2 / L)
    start = 0; mean = _huber_mean(v[:L], sig, H); shifts = []
    i = L
    while i < n:
        if abs(v[i] - mean) > diff:
            up = v[i] > mean
            level = mean + diff if up else mean - diff
            rsi = 0.0; ok = True
            for j in range(i, min(i + L, n)):
                rsi += ((v[j] - level) if up else (level - v[j])) / (L * sig)
                if rsi < 0:
                    ok = False; break
            if ok:
                shifts.append({"indice": i, "anio": int(y.index[i]), "RSI": float(rsi)})
                start = i; mean = _huber_mean(v[i:min(i + L, n)], sig, H)
                i += 1; continue
        seg = v[start:max(start + L, i + 1)]
        mean = _huber_mean(seg, sig, H)
        i += 1
    # medias de régimen y magnitudes en unidades originales
    bounds = [x.index[0]] + [s["anio"] for s in shifts] + [x.index[-1] + 1]
    reg = pd.Series(np.nan, index=x.index)
    for a, b in zip(bounds[:-1], bounds[1:]):
        sel = (x.index >= a) & (x.index < b)
        reg[sel] = x[sel].mean()
    for s in shifts:
        a = x[x.index < s["anio"]]; b = x[x.index >= s["anio"]]
        prev = [t for t in bounds if t < s["anio"]][-1]; nxt = [t for t in bounds if t > s["anio"]][0]
        before = x[(x.index >= prev) & (x.index < s["anio"])]; after = x[(x.index >= s["anio"]) & (x.index < nxt)]
        s["media_antes"] = float(before.mean()); s["media_despues"] = float(after.mean())
        s["cambio"] = s["media_despues"] - s["media_antes"]
        s["p_t_Welch"] = float(stats.ttest_ind(before, after, equal_var=False).pvalue) if len(before) > 1 and len(after) > 1 else np.nan
    return shifts, rho, reg


def broken_stick(k):
    """Valores esperados (proporciones) del modelo de vara quebrada para k componentes."""
    return np.array([sum(1.0 / j for j in range(i, k + 1)) / k for i in range(1, k + 1)])


def versions_txt(extra=()):
    import importlib, platform, subprocess
    mods = ["numpy", "pandas", "scipy", "xarray", "statsmodels", "pymannkendall", "matplotlib", "shapely", "copernicusmarine",
            "netCDF4", "sklearn", *extra]
    out = [f"python {platform.python_version()}"]
    for mname in mods:
        try:
            out.append(f"{mname} {importlib.import_module(mname).__version__}")
        except Exception:
            pass
    try:
        r = subprocess.run(["Rscript", "-e", "cat(R.version.string, '\\n'); for (p in c('mgcv','rioja','nlme')) "
                            "if (requireNamespace(p, quietly=TRUE)) cat(p, as.character(packageVersion(p)), '\\n')"],
                           capture_output=True, text=True, timeout=60)
        out += [l.strip() for l in r.stdout.splitlines() if l.strip()]
    except Exception:
        pass
    return "\n".join(out) + "\n"

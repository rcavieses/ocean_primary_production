#!/usr/bin/env python3
"""
Comparación Golfo de California (polígono) vs. franja costera del Pacífico (Baja California).

Usa las MISMAS funciones que la serie de cuenca del manuscrito (manuscript/reanalysis/serie_cuenca.py:
composición de 5 grupos, escalones con escalon.py y medias quinquenales) y agrega:
  - STL (periodo 12, robusto) en jul-2002..dic-2024: tendencia inicial (media de 2002), mínima (fecha) y
    final (media de 2024); amplitud estacional antes de 2012 y desde 2012; mes del máximo estacional.
  - Tendencia lineal del log10 desestacionalizado con errores HAC (Newey-West, 12 desfases), en % por año,
    para jul-2002..dic-2024 y para jul-2002..mar-2016 (antes de la discontinuidad de OLCI).
  - Coherencia entre dominios: correlación de Pearson y Spearman entre las anomalías (log10, sin ciclo
    estacional) de ambos dominios, en niveles y en primeras diferencias.
  - Climatología mensual y cobertura (fracción de píxeles con dato, si el NetCDF trae {VAR}_npix).
Figuras (español): mapa de dominios, series suavizadas, composición por periodo y climatología.

Uso:
    python3 manuscript/pacifico/comparar_golfo_pacifico.py \
        --golfo data/processed/pft_monthly_statistics_poligono.nc \
        --pacifico data/processed/pft_monthly_statistics_pacifico_costero.nc \
        --mascaras-nc manuscript/pacifico/salidas/mascaras/mascaras_dominios.nc
Salida: manuscript/pacifico/salidas/comparacion/
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "manuscript" / "reanalysis"))
sys.path.insert(0, str(ROOT / "manuscript" / "figures"))
import serie_cuenca as sc  # noqa: E402

G5 = sc.G5
VARS = ["CHL", "DIATO", "DINO", "GREEN", "HAPTO", "PROKAR", "PROCHLO", "MICRO", "PICO"]
NAMES = {"CHL": "Clorofila-a total", "DIATO": "Diatomeas", "DINO": "Dinoflagelados", "GREEN": "Clorofitas",
         "HAPTO": "Haptofitas", "PROKAR": "Procariotas", "PROCHLO": "Prochlorococcus", "MICRO": "Microfitoplancton",
         "PICO": "Picofitoplancton"}
DOM = {"golfo": "Golfo de California", "pacifico": "Pacífico costero"}
COL = {"golfo": "#2a78d6", "pacifico": "#eb6834"}
P0, P1 = "2002-07", "2024-12"
BRK = "2016-03"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#d9d8d4"


def load(nc):
    ds = xr.open_dataset(nc)
    t = pd.DatetimeIndex(ds.time.values).to_period("M").to_timestamp()
    D = pd.DataFrame({v[:-5]: ds[v].values for v in ds.data_vars if v.endswith("_mean")}, index=t)
    N = pd.DataFrame({v[:-5]: ds[v].values for v in ds.data_vars if v.endswith("_npix")}, index=t)
    return D, N, ds.attrs


def deseason(s):
    return s - s.groupby(s.index.month).transform("mean")


def stl_summary(s):
    from statsmodels.tsa.seasonal import STL
    s = s[P0:P1].asfreq("MS")
    n_int = int(s.isna().sum())
    r = STL(s.interpolate(method="time"), period=12, robust=True).fit()
    tr, se = r.trend, r.seasonal
    clim_pre = se[:"2011"].groupby(se[:"2011"].index.month).mean()
    clim_pos = se["2012":].groupby(se["2012":].index.month).mean()
    return {"huecos_interpolados": n_int, "tendencia_2002": float(tr["2002"].mean()),
            "tendencia_min": float(tr.min()), "fecha_min": str(tr.idxmin().date()),
            "tendencia_2024": float(tr["2024"].mean()),
            "amplitud_estacional_antes_2012": float(np.ptp(clim_pre)), "amplitud_estacional_desde_2012": float(np.ptp(clim_pos)),
            "mes_max_estacional_antes_2012": int(clim_pre.idxmax()), "mes_max_estacional_desde_2012": int(clim_pos.idxmax())}


def hac_trend(s, a=P0, b=P1):
    import statsmodels.api as sm
    y = deseason(np.log10(s[a:b].dropna()))
    t = (np.arange(len(y)) / 12.0)
    X = sm.add_constant(t)
    f = sm.OLS(y.values, X).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    b1, se = f.params[1], f.bse[1]
    pct = lambda v: (10 ** v - 1) * 100
    return {"pct_anual": float(pct(b1)), "ic95_inf": float(pct(b1 - 1.96 * se)), "ic95_sup": float(pct(b1 + 1.96 * se)),
            "p": float(f.pvalues[1]), "n": int(len(y))}


def coherence(g, p):
    from scipy.stats import pearsonr, spearmanr
    a = deseason(np.log10(g[P0:P1])); b = deseason(np.log10(p[P0:P1]))
    d = pd.concat([a, b], axis=1).dropna(); dd = d.diff().dropna()
    r, pr = pearsonr(d.iloc[:, 0], d.iloc[:, 1]); rho, ps = spearmanr(d.iloc[:, 0], d.iloc[:, 1])
    r2, pr2 = pearsonr(dd.iloc[:, 0], dd.iloc[:, 1]); rho2, ps2 = spearmanr(dd.iloc[:, 0], dd.iloc[:, 1])
    return {"n": len(d), "pearson_r": r, "pearson_p": pr, "spearman_rho": rho, "spearman_p": ps,
            "pearson_r_dif": r2, "pearson_p_dif": pr2, "spearman_rho_dif": rho2, "spearman_p_dif": ps2}


# ------------------------------------------------------------------ figuras
def _style():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "savefig.dpi": 200,
                         "savefig.bbox": "tight", "savefig.facecolor": "white"})
    return plt


def fig_mapa(mnc, out):
    plt = _style()
    M = xr.open_dataset(mnc)
    try:
        import cartopy.crs as ccrs, cartopy.feature as cf
        fig = plt.figure(figsize=(6.0, 5.6)); ax = plt.axes(projection=ccrs.PlateCarree())
        ax.set_extent([-117.5, -104, 20, 32.5], crs=ccrs.PlateCarree())
        ax.add_feature(cf.LAND.with_scale("10m"), facecolor="#e9e8e4", edgecolor="none")
        ax.add_feature(cf.COASTLINE.with_scale("10m"), linewidth=0.5, edgecolor=INK2)
        kw = {"transform": ccrs.PlateCarree()}
        gl = ax.gridlines(draw_labels=True, linewidth=0.4, color=GRID); gl.top_labels = gl.right_labels = False
    except Exception:
        fig, ax = plt.subplots(figsize=(6.0, 5.6)); kw = {}
    for k, c, lab in [("golfo", COL["golfo"], "Golfo de California (polígono)"),
                      ("pacifico_costero", COL["pacifico"], f"Pacífico costero (≤{M.attrs.get('dist_km', 100):g} km)")]:
        ax.pcolormesh(M.longitude, M.latitude, np.where(M[k] == 1, 1.0, np.nan), cmap=matplotlib_cmap(c),
                      vmin=0, vmax=1, shading="auto", **kw)
        ax.plot([], [], "s", color=c, label=lab, ms=8)
    ax.legend(loc="upper right", fontsize=7.5, framealpha=0.9)
    fig.savefig(out / "FigP1_dominios.png"); plt.close(fig)


def matplotlib_cmap(color):
    from matplotlib.colors import ListedColormap
    return ListedColormap([color])


def fig_series(G, P, out):
    plt = _style()
    vs = ["CHL", "DIATO", "DINO", "GREEN", "HAPTO", "PROKAR"]
    fig, axes = plt.subplots(3, 2, figsize=(6.7, 6.6), sharex=True)
    for ax, v, tag in zip(axes.flat, vs, "abcdef"):
        for k, D in [("golfo", G), ("pacifico", P)]:
            s = D[v][P0:P1]
            ax.plot(s.index, s.values, color=COL[k], lw=0.5, alpha=0.35)
            ax.plot(s.index, s.rolling(12, center=True, min_periods=6).mean(), color=COL[k], lw=1.8, label=DOM[k])
        ax.set_yscale("log"); ax.axvline(pd.Timestamp("2016-04-01"), color=INK2, lw=0.8, ls=":")
        from matplotlib.ticker import LogLocator, FuncFormatter, NullFormatter
        ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_title(f"({tag}) {NAMES[v]}", fontsize=8.5, loc="left", color=INK); ax.grid(axis="x", visible=False)
        ax.tick_params(labelsize=7)
    for ax in axes[:, 0]:
        ax.set_ylabel("mg m⁻³ (escala log)", fontsize=8)
    axes[0, 0].legend(fontsize=7, frameon=False, loc="lower left")
    fig.tight_layout(); fig.savefig(out / "FigP2_series_golfo_pacifico.png"); plt.close(fig)


def fig_composicion(G, P, out):
    plt = _style()
    per = {"jul 2002–2011": ("2002-07", "2011-12"), "2012–2016": ("2012", "2016"), "2017–2024": ("2017", "2024")}
    cols = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#008300"]
    lab = {"DIATO": "Diatomeas", "DINO": "Dinoflagelados", "GREEN": "Clorofitas", "HAPTO": "Haptofitas", "PROKAR": "Procariotas"}
    rows, xt = [], []
    for k, D in [("golfo", G), ("pacifico", P)]:
        for pn, (a, b) in per.items():
            m = D.loc[a:b, G5].mean(); rows.append(100 * m / m.sum()); xt.append(f"{pn}")
    R = pd.DataFrame(rows)
    x = np.array([0, 1, 2, 3.6, 4.6, 5.6])
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    bottom = np.zeros(len(R))
    for g, c in zip(G5, cols):
        ax.bar(x, R[g].values, bottom=bottom, color=c, width=0.8, edgecolor="white", linewidth=0.8, label=lab[g])
        for xi, b0, h in zip(x, bottom, R[g].values):
            if h >= 6:
                ax.text(xi, b0 + h / 2, f"{h:.0f}", ha="center", va="center", fontsize=6.5, color="white")
        bottom += R[g].values
    ax.set_xticks(x, xt, fontsize=7.5); ax.set_ylim(0, 100); ax.set_ylabel("Contribución a la biomasa (%)")
    for xc, k in [(1, "golfo"), (4.6, "pacifico")]:
        ax.text(xc, 104, DOM[k], ha="center", fontsize=8.5, color=INK)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=7.5, frameon=False, reverse=True)
    fig.savefig(out / "FigP3_composicion_golfo_pacifico.png"); plt.close(fig)
    R.index = [f"{DOM[k]} {p}" for k in ["golfo", "pacifico"] for p in per]
    return R.round(1)


def fig_clim(G, P, out):
    plt = _style()
    vs = ["CHL", "DIATO", "GREEN"]
    fig, axes = plt.subplots(1, 3, figsize=(6.8, 2.6))
    mes = np.arange(1, 13)
    for ax, v, tag in zip(axes, vs, "abc"):
        for k, D in [("golfo", G), ("pacifico", P)]:
            for (a, b), ls, pl in [((P0, "2011-12"), "-", "2002–2011"), (("2012-01", P1), "--", "2012–2024")]:
                s = D[v][a:b]; c = s.groupby(s.index.month).mean().reindex(mes)
                ax.plot(mes, c.values, color=COL[k], ls=ls, lw=1.6, label=f"{DOM[k]}, {pl}")
        ax.set_title(f"({tag}) {NAMES[v]}", fontsize=8.5, loc="left"); ax.set_xticks([1, 4, 7, 10], ["E", "A", "J", "O"])
        ax.tick_params(labelsize=7); ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("mg m⁻³", fontsize=8)
    h, l = axes[0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    fig.legend(h, l, loc="lower center", ncol=2, fontsize=7, frameon=False)
    fig.savefig(out / "FigP4_climatologia_golfo_pacifico.png"); plt.close(fig)


def md(df):
    try:
        return df.to_markdown()
    except ImportError:
        return "```\n" + df.to_string() + "\n```"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--golfo", default="data/processed/pft_monthly_statistics_poligono.nc")
    ap.add_argument("--pacifico", default="data/processed/pft_monthly_statistics_pacifico_costero.nc")
    ap.add_argument("--mascaras-nc", default=str(HERE / "salidas" / "mascaras" / "mascaras_dominios.nc"))
    ap.add_argument("--n-perm", type=int, default=500)
    ap.add_argument("--out", default=str(HERE / "salidas" / "comparacion"))
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    G, NG, ag = load(a.golfo); P, NP, apc = load(a.pacifico)

    res = {"archivos": {"golfo": a.golfo, "pacifico": a.pacifico},
           "pixeles": {"golfo": ag.get("filter_pixels"), "pacifico": apc.get("filter_pixels")}}
    # (1) quinquenios
    Q = pd.concat([sc.quinq(G).assign(dominio="golfo"), sc.quinq(P).assign(dominio="pacifico")])
    Qw = Q.pivot_table(index=["variable", "quinquenio"], columns="dominio", values="media")
    Qw["pacifico/golfo"] = Qw["pacifico"] / Qw["golfo"]
    Q.to_csv(out / "quinquenios.csv", index=False); Qw.to_csv(out / "quinquenios_ancho.csv")
    # (2) composición
    cg, _, _ = sc.composition(G); cp, _, _ = sc.composition(P)
    res["composicion"] = {"golfo": cg, "pacifico": cp}
    # (3) escalones
    S = pd.concat([sc.steps(G, a.n_perm).assign(dominio="golfo"), sc.steps(P, a.n_perm).assign(dominio="pacifico")])
    S.to_csv(out / "escalones.csv", index=False)
    # (4) STL, tendencias, coherencia
    stl, tre, coh = [], [], []
    for v in VARS:
        for k, D in [("golfo", G), ("pacifico", P)]:
            stl.append({"variable": v, "dominio": k, **stl_summary(D[v])})
            tre.append({"variable": v, "dominio": k, "periodo": f"{P0}..{P1}", **hac_trend(D[v])})
            tre.append({"variable": v, "dominio": k, "periodo": f"{P0}..{BRK}", **hac_trend(D[v], P0, BRK)})
        coh.append({"variable": v, **coherence(G[v], P[v])})
    STL_, TR, CO = pd.DataFrame(stl), pd.DataFrame(tre), pd.DataFrame(coh)
    STL_.to_csv(out / "stl_resumen.csv", index=False); TR.to_csv(out / "tendencias_hac.csv", index=False)
    CO.to_csv(out / "coherencia_golfo_pacifico.csv", index=False)
    # (5) medias globales, climatología y cobertura
    MG = pd.DataFrame({"golfo": G[P0:P1].mean(), "pacifico": P[P0:P1].mean()}); MG["pacifico/golfo"] = MG.pacifico / MG.golfo
    MG.to_csv(out / "medias_2002_2024.csv")
    clim = pd.concat({k: D[P0:P1].groupby(D[P0:P1].index.month).mean() for k, D in [("golfo", G), ("pacifico", P)]}, axis=1)
    clim.to_csv(out / "climatologia_mensual.csv")
    cov = {}
    for k, N, at in [("golfo", NG, ag), ("pacifico", NP, apc)]:
        if "CHL" in N and at.get("filter_pixels"):
            f = N["CHL"] / float(at["filter_pixels"])
            cov[k] = {"media": float(f.mean()), **{f"mes_{m}": float(v) for m, v in f.groupby(f.index.month).mean().items()}}
    res["cobertura_CHL"] = cov
    json.dump(res, open(out / "comparacion.json", "w"), indent=1, ensure_ascii=False, default=float)

    # figuras
    if Path(a.mascaras_nc).exists():
        fig_mapa(a.mascaras_nc, out)
    fig_series(G, P, out); R = fig_composicion(G, P, out); fig_clim(G, P, out)
    R.to_csv(out / "composicion_periodos.csv")

    with open(out / "resumen.md", "w") as f:
        f.write("# Golfo de California vs. Pacífico costero\n\n")
        f.write(f"Golfo: `{a.golfo}` ({ag.get('filter_pixels')} píxeles). Pacífico: `{a.pacifico}` ({apc.get('filter_pixels')} píxeles).\n\n")
        f.write("## Medias jul-2002..dic-2024 (mg m⁻³)\n\n" + md(MG.round(4)) + "\n\n")
        f.write("## Composición ponderada por biomasa (%)\n\n" + md(R) + "\n\n")
        f.write("## Quinquenios\n\n" + md(Qw.round(4)) + "\n\n")
        f.write("## STL\n\n" + md(STL_.set_index(["variable", "dominio"]).round(4)) + "\n\n")
        f.write("## Tendencias (log10 desestacionalizado, HAC 12)\n\n" + md(TR.set_index(["variable", "dominio", "periodo"]).round(4)) + "\n\n")
        f.write("## Escalones\n\n" + md(S.set_index(["serie", "dominio"]).round(4)) + "\n\n")
        f.write("## Coherencia entre dominios (anomalías log10)\n\n" + md(CO.set_index("variable").round(4)) + "\n\n")
        f.write("## Cobertura de CHL (fracción de píxeles con dato)\n\n```\n" + json.dumps(cov, indent=1) + "\n```\n")
    print((out / "resumen.md").read_text()[:4000])


if __name__ == "__main__":
    main()

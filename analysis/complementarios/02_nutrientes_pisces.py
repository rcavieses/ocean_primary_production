#!/usr/bin/env python3
"""
Análisis 2: nutrientes del agua que aflora en el reanálisis biogeoquímico PISCES
(CMEMS GLOBAL_MULTIYEAR_BGC_001_029, cmems_mod_glo_bgc_my_0.25deg_P1M-m; mensual, 1/4°, 2000 al año final FIN de comun.py).
PISCES no asimila datos biogeoquímicos (ficha del producto: "No data assimilation in this product"); está forzado por la
física FREEGLORYS2V4 y la atmósfera ERA-Interim. Es, por tanto, una fuente independiente del satélite.

Dominios en la malla de 1/4°: celdas cuyo centro está dentro del polígono del golfo (regionmarinamx.shp), sus 5 bandas
de latitud y, para la sensibilidad, las celdas del polígono en las que >= 50 % de los píxeles de 4 km del polígono
pertenecen a la máscara de aguas profundas y alejadas de la costa (profundidad >= 50 m y >= 10 km).
Variables por celda y mes (medias verticales ponderadas por el grosor de capa, e3t, recortado a la capa):
  NO3 y Si en 0-50 m y en 50-150 m (50-150 m solo en celdas con dato a 147 m), PO4 50-150 m;
  Si:N 50-150 m = Si(50-150) / NO3(50-150) con las medias espaciales del dominio;
  nitraclina = primera profundidad con NO3 >= 1 µmol L-1 (interpolación lineal entre niveles; 0.5 m si la superficie ya
  la supera; sin valor si la columna no la alcanza; se reporta la fracción de celdas sin valor);
  chl en superficie (0.5 m), phyc 0-50 m y nppv integrada 0-100 m.
Pruebas por variable (pasos 3-5 del encargo):
  Pettitt (serie desestacionalizada), escalón forzado en noviembre de 2012 con efectos de mes (IC y p de Newey-West con
  12 rezagos y p por permutación de bloques de 12 meses), diferencia 2013-FIN menos 2003-2011 con p por permutación
  de años completos e IC95 % por bootstrap de años; BH por prueba sobre variables x dominios.
  Anomalías desestacionalizadas sin diferenciar: correlación con desfase 0-6 meses (nutriente adelanta a diatomeas, log10)
  con grados de libertad efectivos de Pyper y Peterman (1998), BH por dominio; regresión múltiple
  DIATO ~ NO3(50-150) + Si:N + TSM + capa de mezcla (estandarizadas) con errores de Newey-West (12 rezagos) y R² frente al
  modelo solo con TSM en la misma muestra; GAM (mgcv, k = 4, REML) con los mismos predictores (02_gam.R).
  Sensibilidades de todo lo que usa diatomeas: sin junio de 2016 a mayo de 2018 y máscara de aguas profundas.
  Validación: clorofila superficial de PISCES frente a GlobColour y MODIS-Aqua (mensual, R2022.0).

Uso:  python3 02_nutrientes_pisces.py
Salidas: salidas/tablas/A2_*.csv, salidas/figuras/A2_*.png; series mensuales en <COMP>/derivados/A2_series_pisces.csv
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

import comun as c

PIS = c.COMP / "pisces"
LAYERS = {"0_50": (0.0, 50.0), "50_150": (50.0, 150.0), "0_100": (0.0, 100.0)}
TEST_VARS = ["NO3_0_50", "NO3_50_150", "SI_0_50", "SI_50_150", "SiN_50_150", "PO4_50_150", "nitraclina", "chl_sup",
             "phyc_0_50", "nppv_0_100"]
PRED = ["NO3_50_150", "SI_50_150", "SiN_50_150", "NO3_0_50", "nitraclina"]
LABEL = {"NO3_0_50": "NO$_3$ 0-50 m (µmol L$^{-1}$)", "NO3_50_150": "NO$_3$ 50-150 m (µmol L$^{-1}$)",
         "SI_0_50": "Si 0-50 m (µmol L$^{-1}$)", "SI_50_150": "Si 50-150 m (µmol L$^{-1}$)", "SiN_50_150": "Si:N 50-150 m",
         "nitraclina": "Nitraclina (m)", "chl_sup": "Chl superficial PISCES (mg m$^{-3}$)", "PO4_50_150": "PO$_4$ 50-150 m",
         "phyc_0_50": "Fitoplancton C 0-50 m", "nppv_0_100": "PPN 0-100 m"}


# ------------------------------------------------------------------ dominios en la malla de 1/4°
def domains_quarter(lat, lon):
    pol = c.polygon_mask(lat, lon)
    D = c.region_masks(lat, lon, pol)
    Z = np.load(c.EXT / "derivados" / "mascaras.npz")
    la4, lo4 = Z["lat"], Z["lon"]; p4 = Z["m_completo"]; d4 = Z["m_d_prof_ge50m_y_dist_ge10km"]
    LA4, LO4 = np.meshgrid(la4, lo4, indexing="ij")
    i = np.round((LA4 - lat[0]) / 0.25).astype(int); j = np.round((LO4 - lon[0]) / 0.25).astype(int)
    ok = p4 & (i >= 0) & (i < len(lat)) & (j >= 0) & (j < len(lon))
    n_pol = np.zeros(pol.shape); n_deep = np.zeros(pol.shape)
    np.add.at(n_pol, (i[ok], j[ok]), 1); np.add.at(n_deep, (i[ok], j[ok]), d4[ok])
    with np.errstate(invalid="ignore", divide="ignore"):
        frac = n_deep / n_pol
    D["Polígono|prof"] = pol & (frac >= 0.5)
    return D, frac


def layer_weights(depth, e3t, z0, z1):
    bot = np.cumsum(e3t); top = bot - e3t
    return np.clip(np.minimum(bot, z1) - np.maximum(top, z0), 0, None)


def column_fields(ds, st):
    dep = ds.depth.values; e3 = st.e3t.values
    F = {}
    for name, var in [("NO3", "no3"), ("SI", "si"), ("PO4", "po4"), ("phyc", "phyc")]:
        X = ds[var].values                                          # (t, z, y, x)
        for lay, (z0, z1) in LAYERS.items():
            if (name, lay) not in {("NO3", "0_50"), ("NO3", "50_150"), ("SI", "0_50"), ("SI", "50_150"), ("PO4", "50_150"), ("phyc", "0_50")}:
                continue
            w = layer_weights(dep, e3, z0, z1)[None, :, None, None]
            valid = np.isfinite(X)
            num = np.nansum(np.where(valid, X * w, 0), 1); den = np.sum(np.where(valid, w, 0), 1)
            with np.errstate(invalid="ignore", divide="ignore"):
                f = num / den
            if lay == "50_150":                                     # columna completa hasta 147 m
                k147 = int(np.argmin(np.abs(dep - 147.4)))
                f = np.where(np.isfinite(X[:, k147]), f, np.nan)
            F[f"{name}_{lay}"] = f
    w = layer_weights(dep, e3, 0, 100)[None, :, None, None]
    P = ds["nppv"].values
    F["nppv_0_100"] = np.where(np.isfinite(P[:, 0]), np.nansum(np.where(np.isfinite(P), P * w, 0), 1), np.nan)   # mg C m-2 d-1
    F["chl_sup"] = ds["chl"].isel(depth=0).values
    # nitraclina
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
            n0 = N[:, k - 1][sel]; n1 = N[:, k][sel]
            ncl[sel] = dep[k - 1] + (1.0 - n0) * (dep[k] - dep[k - 1]) / (n1 - n0)
    F["nitraclina"] = ncl
    F["_sin_nitraclina"] = np.isfinite(N[:, 0]) & (first < 0)
    return F


def domain_series(F, D, t):
    rows = {}
    for dom, m in D.items():
        r = {}
        for k, f in F.items():
            if k.startswith("_"):
                continue
            r[k] = np.nanmean(np.where(m[None], f, np.nan), axis=(1, 2))
        r["SiN_50_150"] = r["SI_50_150"] / r["NO3_50_150"]
        r["frac_sin_nitraclina"] = (F["_sin_nitraclina"] & m[None]).sum((1, 2)) / max(1, (np.isfinite(F["chl_sup"]) & m[None]).sum((1, 2)).max())
        rows[dom] = pd.DataFrame(r, index=t)
    return rows


# ------------------------------------------------------------------ pruebas
def tests_variable(s, log=False):
    s = s["2002-07":f"{c.FIN}-12"].dropna()
    y = np.log10(s) if log else s
    k, K, p = c.pettitt(c.deseason(y).values)
    fs = c.forced_step(y, c.BREAK, n_perm=1000, seed=c.SEED)
    diff, pp = c.block_perm_mean_diff(y, ("2003", "2011"), ("2013", str(c.FIN)), n_perm=10000, seed=c.SEED)
    by = {yr: y[y.index.year == yr].values for yr in range(2003, c.FIN + 1) if yr != 2012}
    A = [yr for yr in by if yr <= 2011]; B = [yr for yr in by if yr >= 2013]
    rng = np.random.default_rng(c.SEED)
    bs = [np.concatenate([by[v] for v in rng.choice(B, len(B))]).mean() - np.concatenate([by[v] for v in rng.choice(A, len(A))]).mean()
          for _ in range(5000)]
    return {"escala": "log10" if log else "lineal", "pettitt_fecha": f"{y.index[k]:%Y-%m}", "pettitt_K": K, "pettitt_p": p,
            "escalon_nov2012_delta": fs["delta"], "escalon_IC95_inf": fs["IC95_inf"], "escalon_IC95_sup": fs["IC95_sup"],
            "escalon_p_NW": fs["p_NW"], "escalon_p_perm": fs["p_perm"],
            "media_2003_2011": float(y["2003":"2011"].mean()), f"media_2013_{c.FIN}": float(y["2013":str(c.FIN)].mean()),
            "dif_periodos": diff, "dif_IC95_inf": float(np.percentile(bs, 2.5)), "dif_IC95_sup": float(np.percentile(bs, 97.5)),
            "dif_p_perm_anios": pp, "n_meses": len(y)}


def diato(dom):
    if dom == "Polígono|prof":
        return c.pasada_series("DIATO", "mascara:d")
    return c.pasada_series("DIATO", dom)


def anomalies(s):
    return c.deseason(s["2002-07":f"{c.FIN}-12"])


def correlations(PS, cov, version, doms, excl=False):
    rows = []
    for dom in doms:
        y = c.log_anom(diato(dom)["2002-07":f"{c.FIN}-12"])
        if excl:
            y = c.exclude_window(y)
        sub = []
        for k in PRED:
            x = anomalies(PS[dom][k])
            for L in range(7):
                sub.append({"version": version, "dominio": dom, "predictor": k, "desfase_meses": L, **c.corr_neff(x.shift(L), y)})
        S = pd.DataFrame(sub); S["q_BH_dominio"] = c.bh(S.p.values); rows.append(S)
    return pd.concat(rows, ignore_index=True)


def design(PS, cov, dom, excl=False):
    covdom = "Polígono" if dom == "Polígono|prof" else dom
    y = c.log_anom(diato(dom)["2002-07":f"{c.FIN}-12"]).rename("DIATO")
    if excl:
        y = c.exclude_window(y)
    X = pd.DataFrame({"NO3_50_150": anomalies(PS[dom]["NO3_50_150"]), "SiN_50_150": anomalies(PS[dom]["SiN_50_150"]),
                      "TSM": anomalies(cov["TSM"][covdom]), "CM": anomalies(cov["CM"][covdom])})
    d = pd.concat([y, X], axis=1, join="inner").dropna()
    Z = (d[X.columns] - d[X.columns].mean()) / d[X.columns].std()
    return d, Z


def regressions(PS, cov, version, doms, excl=False):
    rows = []
    for dom in doms:
        d, Z = design(PS, cov, dom, excl)
        if len(d) < 60:
            continue
        f = c.ols_nw(d["DIATO"].values, Z.values)
        f0 = c.ols_nw(d["DIATO"].values, Z[["TSM"]].values)
        ci = f.conf_int()
        for i, k in enumerate(Z.columns):
            rows.append({"version": version, "dominio": dom, "predictor": k, "coef_por_DE": f.params[i + 1],
                         "IC95_inf": ci[i + 1][0], "IC95_sup": ci[i + 1][1], "p_NW": f.pvalues[i + 1], "R2": f.rsquared,
                         "R2_ajustado": f.rsquared_adj, "R2_solo_TSM_misma_muestra": f0.rsquared, "n": int(f.nobs)})
    T = pd.DataFrame(rows)
    T["q_BH"] = c.bh(T.p_NW.values)
    return T


def run_gam(PS, cov, versions, tab):
    """Escribe los datos de cada versión y llama a 02_gam.R (mgcv)."""
    frames = []
    for version, dom, excl in versions:
        d, Z = design(PS, cov, dom, excl)
        Z = Z.copy(); Z["DIATO"] = d["DIATO"]; Z["version"] = version; Z["dominio"] = dom; Z["mes"] = d.index
        frames.append(Z)
    data = pd.concat(frames, ignore_index=True)
    f = c.DER / "A2_datos_gam.csv"; data.to_csv(f, index=False)
    r = subprocess.run(["Rscript", str(c.HERE / "02_gam.R"), str(f), str(tab)], capture_output=True, text=True)
    print(r.stdout[-3000:]); print(r.stderr[-2000:])
    if r.returncode != 0:
        raise SystemExit("02_gam.R falló")


def validation(PS):
    gc = {d: c.pasada_series("CHL", d) for d in ["Polígono"] + list(c.REGIONS)}
    T1 = pd.read_csv(c.T1, index_col=0, parse_dates=True)
    mo = T1["CHL_MODIS"]
    rows, steps = [], []
    for dom in ["Polígono"] + list(c.REGIONS):
        pis = PS[dom]["chl_sup"]["2002-07":f"{c.FIN}-12"]
        obs = {"GlobColour": gc[dom]["2002-07":f"{c.FIN}-12"]}
        if dom == "Polígono":
            obs["MODIS"] = mo["2002-07":f"{c.FIN}-12"]
        for name, o in obs.items():
            j = pd.concat([np.log10(pis).rename("p"), np.log10(o).rename("o")], axis=1).dropna()
            r_raw = c.corr_neff(j.p, j.o)
            r_an = c.corr_neff(c.deseason(j.p), c.deseason(j.o))
            cp = j.groupby(j.index.month).mean()
            rows.append({"dominio": dom, "observacion": name, "n_meses": len(j),
                         "r_log10_mensual": r_raw["r"], "p_log10_mensual": r_raw["p"], "n_eff_mensual": r_raw["n_eff"],
                         "r_anomalias": r_an["r"], "p_anomalias": r_an["p"], "n_eff_anomalias": r_an["n_eff"],
                         "r_ciclo_estacional": float(np.corrcoef(cp.p, cp.o)[0, 1]),
                         "sesgo_log10": float((j.p - j.o).mean()), "razon_media_PISCES_obs": float(10 ** (j.p - j.o).mean()),
                         "media_PISCES_mg_m3": float(pis.mean()), "media_obs_mg_m3": float(o.mean()),
                         "mes_max_PISCES": int(cp.p.idxmax()), "mes_max_obs": int(cp.o.idxmax())})
        for name, s in [("PISCES", pis), *obs.items()]:
            t = tests_variable(s, log=True)
            steps.append({"dominio": dom, "serie": name, **t})
    V = pd.DataFrame(rows); V["q_anomalias"] = c.bh(V.p_anomalias.values)
    S = pd.DataFrame(steps)
    return V, S


# ------------------------------------------------------------------ figuras
def fig_series(PS, T, out):
    plt = c.style()
    keys = ["NO3_0_50", "NO3_50_150", "SI_50_150", "SiN_50_150", "nitraclina", "chl_sup"]
    fig, axes = plt.subplots(len(keys), 1, figsize=(174 * c.MM, 205 * c.MM), sharex=True)
    for ax, k, tg in zip(axes, keys, "abcdef"):
        s = PS["Polígono"][k]["2002-07":f"{c.FIN}-12"]
        ax.plot(s.index, s, color=c.GRID, lw=0.6)
        ax.plot(s.index, s.rolling(12, center=True, min_periods=6).mean(), color=c.INK, lw=1.1)
        t = T[(T.dominio == "Polígono") & (T.variable == k)].iloc[0]
        lin = t.escala == "lineal"
        a = 10 ** t.media_2003_2011 if not lin else t.media_2003_2011
        b = t[f"media_2013_{c.FIN}"]; b = 10 ** b if not lin else b
        ax.hlines(a, pd.Timestamp("2003-01-01"), pd.Timestamp("2011-12-31"), color="#2a78d6", lw=1.6)
        ax.hlines(b, pd.Timestamp("2013-01-01"), pd.Timestamp(f"{c.FIN}-12-31"), color="#eb6834", lw=1.6)
        ax.axvline(pd.Timestamp(c.BREAK), color="#a3341b", lw=0.7, ls="--")
        ax.axvline(pd.Timestamp(t.pettitt_fecha + "-01"), color=c.INK2, lw=0.7, ls=":")
        ax.text(0.995, 0.96, f"escalón nov-2012 {t.escalon_nov2012_delta:+.3g} (q={t.q_escalon_perm:.2f}); "
                f"Δ periodos {t.dif_periodos:+.3g} (q={t.q_dif:.2f}); Pettitt {t.pettitt_fecha}",
                transform=ax.transAxes, ha="right", va="top", fontsize=5.8, color=c.INK2)
        if k == "chl_sup":
            ax.set_yscale("log")
        ax.set_ylabel(LABEL[k], fontsize=6.5); ax.grid(axis="y", color=c.GRID, lw=0.4); c.letter(ax, tg, x=-0.09)
    axes[-1].set_xlabel("Año")
    axes[0].set_title(f"PISCES, golfo completo: mensual (gris), media móvil de 12 meses (negro), medias 2003-2011 y 2013-{c.FIN}",
                      fontsize=6.8, color=c.INK2, loc="left")
    fig.tight_layout(h_pad=0.3)
    save_png(fig, out, "A2_nutrientes_series_escalones")


def fig_gam(tab, out):
    P = pd.read_csv(tab / "A2_gam_efectos_parciales.csv")
    P = P[(P.version == "principal") & (P.dominio == "Polígono")]
    S = pd.read_csv(tab / "A2_gam_suavizadores.csv")
    S = S[(S.version == "principal") & (S.dominio == "Polígono")]
    plt = c.style()
    preds = ["NO3_50_150", "SiN_50_150", "TSM", "CM"]
    lab = {"NO3_50_150": "NO$_3$ 50-150 m", "SiN_50_150": "Si:N 50-150 m", "TSM": "TSM", "CM": "Capa de mezcla"}
    fig, axes = plt.subplots(1, 4, figsize=(174 * c.MM, 48 * c.MM), sharey=True)
    for ax, k, tg in zip(axes, preds, "abcd"):
        g = P[P.predictor == k]
        ax.fill_between(g.x, g.fit - 1.96 * g.se, g.fit + 1.96 * g.se, color="#2a78d6", alpha=0.2, lw=0)
        ax.plot(g.x, g.fit, color="#2a78d6", lw=1.2)
        s = S[S.termino == f"s({k})"]
        if len(s):
            s = s.iloc[0]
            ptxt = "p < 0.001" if s.p < 0.001 else f"p = {s.p:.3f}"
            ax.set_title(f"{lab[k]}\nedf {s.edf:.2f}, {ptxt}", fontsize=6.5)
        ax.axhline(0, color=c.INK2, lw=0.4); ax.set_xlabel(f"anomalía (DE)", fontsize=6.5); ax.grid(axis="y", color=c.GRID, lw=0.4)
        c.letter(ax, tg, x=-0.06)
    axes[0].set_ylabel("efecto parcial sobre\nanomalía log$_{10}$ DIATO")
    fig.tight_layout()
    save_png(fig, out, "A2_gam_efectos_parciales")


def save_png(fig, out, name):
    import matplotlib.pyplot as plt
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig); print("figura", out / f"{name}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pisces", nargs="+", default=[str(PIS / "pisces_P1M_2000_2024.nc")] + ([str(PIS / "pisces_P1M_2025.nc")] if c.FIN >= 2025 else []))
    ap.add_argument("--static", default=str(PIS / "pisces_static.nc"))
    ap.add_argument("--out", default=str(c.OUT))
    a = ap.parse_args()
    tab = Path(a.out) / "tablas"; figd = Path(a.out) / "figuras"; tab.mkdir(parents=True, exist_ok=True)
    ds = xr.concat([xr.open_dataset(f) for f in a.pisces], dim="time") if len(a.pisces) > 1 else xr.open_dataset(a.pisces[0])
    assert not pd.DatetimeIndex(ds.time.values).duplicated().any()
    st = xr.open_dataset(a.static)
    lat, lon = ds.latitude.values.astype(float), ds.longitude.values.astype(float)
    D, frac = domains_quarter(lat, lon)
    sea = np.isfinite(ds.no3.isel(time=0, depth=0).values)
    D = {k: v & sea for k, v in D.items()}
    k147 = int(np.argmin(np.abs(ds.depth.values - 147.4)))
    deep150 = np.isfinite(ds.no3.isel(time=0, depth=k147).values)
    cells = pd.DataFrame([{"dominio": k, "celdas_1_4": int(v.sum()), "celdas_con_dato_a_147m": int((v & deep150).sum())} for k, v in D.items()])
    cells.to_csv(tab / "A2_celdas_por_dominio.csv", index=False); print(cells.to_string(index=False))
    t = c.monthly_index(ds.time.values)
    F = column_fields(ds, st)
    PS = domain_series(F, D, t)
    long = pd.concat({k: v for k, v in PS.items()}, names=["dominio", "mes"]).reset_index()
    long.to_csv(c.DER / "A2_series_pisces.csv", index=False)
    # paso 3: pruebas de cada variable
    rows = []
    for dom in ["Polígono"] + list(c.REGIONS) + ["Polígono|prof"]:
        for k in TEST_VARS:
            s = PS[dom][k]
            if s["2003":str(c.FIN)].notna().sum() < 120:
                continue
            rows.append({"dominio": dom, "variable": k, **tests_variable(s, log=(k in ("chl_sup", "phyc_0_50", "nppv_0_100")))})
    T = pd.DataFrame(rows)
    main_ = T.dominio != "Polígono|prof"
    for p, q in [("pettitt_p", "q_pettitt"), ("escalon_p_perm", "q_escalon_perm"), ("escalon_p_NW", "q_escalon_NW"), ("dif_p_perm_anios", "q_dif")]:
        T[q] = np.nan
        T.loc[main_, q] = c.bh(T.loc[main_, p].values); T.loc[~main_, q] = c.bh(T.loc[~main_, p].values)
    T.to_csv(tab / "A2_pruebas_nutrientes.csv", index=False)
    print(T[T.dominio == "Polígono"].round(4).to_string(index=False))
    # paso 4
    cov = c.covariables()
    doms = ["Polígono"] + list(c.REGIONS)
    C = pd.concat([correlations(PS, cov, "principal", doms),
                   correlations(PS, cov, "sens_excl_2016_2018", doms, excl=True),
                   correlations(PS, cov, "sens_mascara_prof", ["Polígono|prof"])], ignore_index=True)
    C.to_csv(tab / "A2_correlaciones_desfase.csv", index=False)
    best = C.loc[C.groupby(["version", "dominio", "predictor"]).r.apply(lambda s: s.abs().idxmax()).values]
    best.to_csv(tab / "A2_correlacion_maxima_por_predictor.csv", index=False)
    print(best[best.dominio == "Polígono"].round(3).to_string(index=False))
    R = pd.concat([regressions(PS, cov, "principal", doms), regressions(PS, cov, "sens_excl_2016_2018", doms, excl=True),
                   regressions(PS, cov, "sens_mascara_prof", ["Polígono|prof"])], ignore_index=True)
    R.to_csv(tab / "A2_regresion_multiple.csv", index=False)
    print(R[R.dominio.str.startswith("Polígono")].round(4).to_string(index=False))
    run_gam(PS, cov, [("principal", d, False) for d in doms] + [("sens_excl_2016_2018", "Polígono", True),
                                                                ("sens_mascara_prof", "Polígono|prof", False)], tab)
    # paso 5
    V, S = validation(PS)
    V.to_csv(tab / "A2_validacion_clorofila.csv", index=False); S.to_csv(tab / "A2_validacion_escalones_clorofila.csv", index=False)
    print(V.round(3).to_string(index=False)); print(S[S.dominio == "Polígono"].round(4).to_string(index=False))
    fig_series(PS, T, figd); fig_gam(tab, figd)
    (tab / "A2_metadatos.json").write_text(json.dumps({
        "producto": "GLOBAL_MULTIYEAR_BGC_001_029", "dataset": "cmems_mod_glo_bgc_my_0.25deg_P1M-m", "version": "202406",
        "fuente_archivo": ds.attrs.get("source"), "variables_descargadas": list(ds.data_vars),
        "niveles_m": [round(float(z), 2) for z in ds.depth.values], "e3t_m": [round(float(z), 2) for z in st.e3t.values],
        "nivel_147m": float(ds.depth.values[k147]), "sin_asimilacion_biogeoquimica": True}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

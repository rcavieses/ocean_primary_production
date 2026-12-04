#!/usr/bin/env python3
"""
Análisis 2c: Nutrientes PISCES (2000-2025) y su efecto sobre todos los grupos de
fitoplancton y composición relativa en el Pacífico costero (<=100 km frente a Baja
California, 23.0-30.0° N), extendido hasta diciembre de 2025 y comparado cara a cara
con el Golfo de California (Polígono).

Usa exactamente las mismas convenciones estadísticas que A2 y A2b:
  - Ventana principal: 2002-07 a 2025-12 (n = 282 meses).
  - Pruebas de nutrientes PISCES: Pettitt, escalón forzado nov-2012 (Newey-West +
    permutación de bloques), diferencia 2013-2025 vs 2003-2011 (permutación de años +
    bootstrap IC95 %) y BH.
  - Validación de chl_sup de PISCES contra GlobColour en el Pacífico costero.
  - Actualización 2002-2025 de tendencias HAC, escalones y coherencia PFT Pacífico vs Golfo.
  - Efecto de nutrientes (NO3 0-50/50-150, Si 50-150, Si:N 50-150, nitraclina) sobre
    las 12 respuestas (6 biomasas + 6 composición relativa):
      * Correlaciones con desfase 0-6 meses (Pyper & Peterman n_eff, BH)
      * Regresión múltiple estandarizada Newey-West (12 rezagos):
        y ~ NO3_50_150 + SiN_50_150 + TSM + CM (con R2_solo_TSM, R2_TSM_CM, ΔR2_nutrientes)
      * GAM (mgcv, k=4, REML) y GAMM con residuos AR(1) (nlme::corAR1) vía 02b_gam_grupos_pft.R
  - Sensibilidad: excluyendo junio 2016 – mayo 2018 (discontinuidades OLCI/2018).

Uso:
    venv/bin/python analysis/complementarios/02c_nutrientes_pacifico_2025.py
    OPP_EXT=/tmp venv/bin/python analysis/complementarios/02c_nutrientes_pacifico_2025.py --only-figs
"""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from scipy.stats import pearsonr, spearmanr

import comun as c

TEST_VARS = [
    "NO3_0_50", "NO3_50_150", "SI_0_50", "SI_50_150", "SiN_50_150",
    "PO4_50_150", "nitraclina", "chl_sup", "phyc_0_50", "nppv_0_100",
]
PRED_CORR = ["NO3_50_150", "SI_50_150", "SiN_50_150", "NO3_0_50", "nitraclina"]
PRED_MOD = ["NO3_50_150", "SiN_50_150", "TSM", "CM"]

BIOMASS_VARS = ["CHL", "DIATO", "DINO", "HAPTO", "PROKAR", "GREEN"]
COMP_VARS = ["pct_DIATO", "pct_DINO", "pct_HAPTO", "pct_PROKAR", "log_DIATO_DINO", "log_DIATO_PROKAR"]
ALL_RESPONSES = [(v, "biomasa") for v in BIOMASS_VARS] + [(v, "composicion") for v in COMP_VARS]

RESP_LABEL = {
    "CHL": "CHL total",
    "DIATO": "Diatomeas",
    "DINO": "Dinoflagelados",
    "HAPTO": "Haptófitas",
    "PROKAR": "Procariotas",
    "GREEN": "Clorofitas*",
    "pct_DIATO": "% Diatomeas (4g)",
    "pct_DINO": "% Dinoflagelados (4g)",
    "pct_HAPTO": "% Haptófitas (4g)",
    "pct_PROKAR": "% Procariotas (4g)",
    "log_DIATO_DINO": "log10(DIATO/DINO)",
    "log_DIATO_PROKAR": "log10(DIATO/PROKAR)",
}

PRED_LABEL = {
    "NO3_50_150": "NO$_3$\n50–150 m",
    "SI_50_150": "Si\n50–150 m",
    "SiN_50_150": "Si:N\n50–150 m",
    "NO3_0_50": "NO$_3$\n0–50 m",
    "nitraclina": "Nitraclina",
    "TSM": "TSM",
    "CM": "Capa de\nmezcla",
}

VAR_LABEL = {
    "NO3_0_50": "NO$_3$ 0–50 m (µmol L$^{-1}$)",
    "NO3_50_150": "NO$_3$ 50–150 m (µmol L$^{-1}$)",
    "SI_50_150": "Si 50–150 m (µmol L$^{-1}$)",
    "SiN_50_150": "Si:N 50–150 m",
    "nitraclina": "Nitraclina (m)",
    "chl_sup": "Chl sup. PISCES (mg m$^{-3}$)",
}


def load_pacifico_pft():
    p = c.DATA / "processed/pft_monthly_statistics_pacifico_costero_2000_2025.nc"
    ds = xr.open_dataset(p)
    t = c.monthly_index(ds.time.values)
    df = pd.DataFrame({v[:-5]: ds[v].values for v in ds.data_vars if v.endswith("_mean")}, index=t)
    ds.close()
    df.index.name = None
    return df


def load_golfo_pft():
    P = pd.read_csv(c.BASE / "derivados" / "pasada_mensual.csv", parse_dates=["mes"])
    sub = P[P.dominio == "region:Polígono"].pivot(index="mes", columns="variable", values="estandar").sort_index()
    sub.index.name = None
    return sub


def load_pacifico_env():
    p = c.DER / "A2c_series_pacifico_2000_2025.csv"
    df = pd.read_csv(p, parse_dates=["mes"]).set_index("mes").sort_index()
    df.index.name = None
    return df


def response_anomaly(pft_df, resp):
    df = pft_df.loc["2002-07":f"{c.FIN}-12"]
    if resp in BIOMASS_VARS:
        return c.log_anom(df[resp])
    g4 = df[["DIATO", "DINO", "HAPTO", "PROKAR"]].dropna()
    tot4 = g4.sum(axis=1)
    if resp == "pct_DIATO":
        return c.deseason(100.0 * g4["DIATO"] / tot4)
    if resp == "pct_DINO":
        return c.deseason(100.0 * g4["DINO"] / tot4)
    if resp == "pct_HAPTO":
        return c.deseason(100.0 * g4["HAPTO"] / tot4)
    if resp == "pct_PROKAR":
        return c.deseason(100.0 * g4["PROKAR"] / tot4)
    if resp == "log_DIATO_DINO":
        s = (g4["DIATO"] / g4["DINO"]).replace([np.inf, -np.inf], np.nan).dropna()
        return c.deseason(np.log10(s[s > 0]))
    if resp == "log_DIATO_PROKAR":
        s = (g4["DIATO"] / g4["PROKAR"]).replace([np.inf, -np.inf], np.nan).dropna()
        return c.deseason(np.log10(s[s > 0]))
    raise ValueError(resp)


def anomalies(s):
    return c.deseason(s.loc["2002-07":f"{c.FIN}-12"])


def tests_variable(s, log=False):
    s = s.loc["2002-07":f"{c.FIN}-12"].dropna()
    y = np.log10(s[s > 0]) if log else s
    k, K, p = c.pettitt(c.deseason(y).values)
    fs = c.forced_step(y, c.BREAK, n_perm=1000, seed=c.SEED)
    diff, pp = c.block_perm_mean_diff(y, ("2003", "2011"), ("2013", str(c.FIN)), n_perm=10000, seed=c.SEED)
    by = {yr: y[y.index.year == yr].values for yr in range(2003, c.FIN + 1) if yr != 2012}
    A = [yr for yr in by if yr <= 2011]
    B = [yr for yr in by if yr >= 2013]
    rng = np.random.default_rng(c.SEED)
    bs = [
        np.concatenate([by[v] for v in rng.choice(B, len(B))]).mean()
        - np.concatenate([by[v] for v in rng.choice(A, len(A))]).mean()
        for _ in range(5000)
    ]
    return {
        "escala": "log10" if log else "lineal",
        "pettitt_fecha": f"{y.index[k]:%Y-%m}",
        "pettitt_K": K,
        "pettitt_p": p,
        "escalon_nov2012_delta": fs["delta"],
        "escalon_IC95_inf": fs["IC95_inf"],
        "escalon_IC95_sup": fs["IC95_sup"],
        "escalon_p_NW": fs["p_NW"],
        "escalon_p_perm": fs["p_perm"],
        "media_2003_2011": float(y["2003":"2011"].mean()),
        f"media_2013_{c.FIN}": float(y["2013":str(c.FIN)].mean()),
        "dif_periodos": diff,
        "dif_IC95_inf": float(np.percentile(bs, 2.5)),
        "dif_IC95_sup": float(np.percentile(bs, 97.5)),
        "dif_p_perm_anios": pp,
        "n_meses": len(y),
    }


def run_nutrient_tests(env):
    rows = []
    for k in TEST_VARS:
        s = env[k]
        rows.append({
            "dominio": "Pacífico costero",
            "variable": k,
            **tests_variable(s, log=(k in ("chl_sup", "phyc_0_50", "nppv_0_100"))),
        })
    T = pd.DataFrame(rows)
    for p, q in [
        ("pettitt_p", "q_pettitt"),
        ("escalon_p_perm", "q_escalon_perm"),
        ("escalon_p_NW", "q_escalon_NW"),
        ("dif_p_perm_anios", "q_dif"),
    ]:
        T[q] = c.bh(T[p].values)
    return T


def run_chl_validation(env, pft_pac):
    pis = env["chl_sup"].loc["2002-07":f"{c.FIN}-12"]
    obs = pft_pac["CHL"].loc["2002-07":f"{c.FIN}-12"]
    j = pd.concat([np.log10(pis).rename("p"), np.log10(obs).rename("o")], axis=1).dropna()
    r_raw = c.corr_neff(j.p, j.o)
    r_an = c.corr_neff(c.deseason(j.p), c.deseason(j.o))
    cp = j.groupby(j.index.month).mean()
    val = pd.DataFrame([{
        "dominio": "Pacífico costero",
        "observacion": "GlobColour",
        "n_meses": len(j),
        "r_log10_mensual": r_raw["r"],
        "p_log10_mensual": r_raw["p"],
        "n_eff_mensual": r_raw["n_eff"],
        "r_anomalias": r_an["r"],
        "p_anomalias": r_an["p"],
        "n_eff_anomalias": r_an["n_eff"],
        "r_ciclo_estacional": float(np.corrcoef(cp.p, cp.o)[0, 1]),
        "sesgo_log10": float((j.p - j.o).mean()),
        "razon_media_PISCES_obs": float(10 ** (j.p - j.o).mean()),
        "media_PISCES_mg_m3": float(pis.mean()),
        "media_obs_mg_m3": float(obs.mean()),
        "mes_max_PISCES": int(cp.p.idxmax()),
        "mes_max_obs": int(cp.o.idxmax()),
    }])
    steps = pd.DataFrame([
        {"dominio": "Pacífico costero", "serie": "PISCES", **tests_variable(pis, log=True)},
        {"dominio": "Pacífico costero", "serie": "GlobColour", **tests_variable(obs, log=True)},
    ])
    return val, steps


def run_pft_comparison_2025(pft_pac, pft_gol):
    """Estadísticas PFT Pacífico vs Golfo actualizadas a 2002-07..2025-12."""
    rows = []
    for v in BIOMASS_VARS:
        sp = pft_pac[v].loc["2002-07":f"{c.FIN}-12"].dropna()
        sg = pft_gol[v].loc["2002-07":f"{c.FIN}-12"].dropna()
        # Tendencia HAC %/año
        tp = c.nw_trend(c.log_anom(sp), per_year=True)
        tg = c.nw_trend(c.log_anom(sg), per_year=True)
        tp_pre = c.nw_trend(c.log_anom(sp.loc[:"2016-03"]), per_year=True)
        tg_pre = c.nw_trend(c.log_anom(sg.loc[:"2016-03"]), per_year=True)
        # Escalones
        ep = tests_variable(sp, log=True)
        eg = tests_variable(sg, log=True)
        # Coherencia en niveles y primeras diferencias
        a = c.log_anom(sg); b = c.log_anom(sp)
        d = pd.concat([a, b], axis=1).dropna()
        dd = d.diff().dropna()
        r_lev = c.corr_neff(d.iloc[:, 0], d.iloc[:, 1])
        r_dif = pearsonr(dd.iloc[:, 0], dd.iloc[:, 1])
        rho_lev = spearmanr(d.iloc[:, 0], d.iloc[:, 1])
        pct = lambda x: (10 ** x - 1) * 100
        rows.append({
            "variable": v,
            "media_golfo_2002_2025": float(sg.mean()),
            "media_pacifico_2002_2025": float(sp.mean()),
            "razon_pac_gol": float(sp.mean() / sg.mean()),
            "tend_pct_anual_golfo": pct(tg["pendiente"]),
            "p_tend_golfo": tg["p_NW"],
            "tend_pct_anual_pacifico": pct(tp["pendiente"]),
            "p_tend_pacifico": tp["p_NW"],
            "tend_pre2016_golfo": pct(tg_pre["pendiente"]),
            "tend_pre2016_pacifico": pct(tp_pre["pendiente"]),
            "pettitt_golfo": eg["pettitt_fecha"],
            "pettitt_pacifico": ep["pettitt_fecha"],
            "factor_escalon_nov2012_golfo": 10 ** eg["escalon_nov2012_delta"],
            "p_perm_escalon_golfo": eg["escalon_p_perm"],
            "factor_escalon_nov2012_pacifico": 10 ** ep["escalon_nov2012_delta"],
            "p_perm_escalon_pacifico": ep["escalon_p_perm"],
            "dif_pct_2013_2025_vs_2003_2011_golfo": pct(eg["dif_periodos"]),
            "p_dif_golfo": eg["dif_p_perm_anios"],
            "dif_pct_2013_2025_vs_2003_2011_pacifico": pct(ep["dif_periodos"]),
            "p_dif_pacifico": ep["dif_p_perm_anios"],
            "coherencia_r": r_lev["r"],
            "coherencia_n_eff": r_lev["n_eff"],
            "coherencia_p_neff": r_lev["p"],
            "coherencia_spearman": float(rho_lev.statistic),
            "coherencia_r_dif": float(r_dif.statistic),
            "coherencia_p_dif": float(r_dif.pvalue),
        })
    return pd.DataFrame(rows)


def build_design(env, pft_pac, resp, excl=False):
    y = response_anomaly(pft_pac, resp).rename("y")
    if excl:
        y = c.exclude_window(y)
    X = pd.DataFrame({
        "NO3_50_150": anomalies(env["NO3_50_150"]),
        "SiN_50_150": anomalies(env["SiN_50_150"]),
        "TSM": anomalies(env["TSM"]),
        "CM": anomalies(env["CM"]),
    })
    d = pd.concat([y, X], axis=1, join="inner").dropna()
    Z = (d[PRED_MOD] - d[PRED_MOD].mean()) / d[PRED_MOD].std()
    return d, Z


def run_correlations(env, pft_pac, version, excl=False):
    frames = []
    for resp, fam in ALL_RESPONSES:
        y = response_anomaly(pft_pac, resp)
        if excl:
            y = c.exclude_window(y)
        sub = []
        for k in PRED_CORR:
            x = anomalies(env[k])
            for L in range(7):
                sub.append({
                    "familia": fam, "respuesta": resp, "version": version,
                    "dominio": "Pacífico costero", "predictor": k, "desfase_meses": L,
                    **c.corr_neff(x.shift(L), y),
                })
        S = pd.DataFrame(sub)
        S["q_BH_resp_dominio"] = c.bh(S["p"].values)
        frames.append(S)
    C = pd.concat(frames, ignore_index=True)
    C["q_BH_familia"] = np.nan
    for fam in C["familia"].unique():
        m = C["familia"] == fam
        C.loc[m, "q_BH_familia"] = c.bh(C.loc[m, "p"].values)
    return C


def run_regressions(env, pft_pac, version, excl=False):
    rows = []
    for resp, fam in ALL_RESPONSES:
        d, Z = build_design(env, pft_pac, resp, excl=excl)
        if len(d) < 60:
            continue
        y_val = d["y"].values
        f_full = c.ols_nw(y_val, Z[PRED_MOD].values)
        f_tsm = c.ols_nw(y_val, Z[["TSM"]].values)
        f_fis = c.ols_nw(y_val, Z[["TSM", "CM"]].values)
        ci = f_full.conf_int()
        for i, k in enumerate(PRED_MOD):
            rows.append({
                "familia": fam, "respuesta": resp, "version": version,
                "dominio": "Pacífico costero", "predictor": k,
                "coef_por_DE": float(f_full.params[i + 1]),
                "IC95_inf": float(ci[i + 1][0]),
                "IC95_sup": float(ci[i + 1][1]),
                "p_NW": float(f_full.pvalues[i + 1]),
                "R2": float(f_full.rsquared),
                "R2_ajustado": float(f_full.rsquared_adj),
                "R2_solo_TSM": float(f_tsm.rsquared),
                "R2_TSM_CM": float(f_fis.rsquared),
                "delta_R2_nutrientes": float(f_full.rsquared - f_fis.rsquared),
                "n": int(f_full.nobs),
            })
    T = pd.DataFrame(rows)
    T["q_BH_respuesta"] = np.nan
    for resp in T["respuesta"].unique():
        m = T["respuesta"] == resp
        T.loc[m, "q_BH_respuesta"] = c.bh(T.loc[m, "p_NW"].values)
    T["q_BH_familia"] = np.nan
    for fam in T["familia"].unique():
        m = T["familia"] == fam
        T.loc[m, "q_BH_familia"] = c.bh(T.loc[m, "p_NW"].values)
    return T


def run_gam_pacifico(env, pft_pac, tab):
    """Reutiliza 02b_gam_grupos_pft.R en carpeta temporal para no tocar las tablas A2b del Golfo.
    Nota: 02b_gam_grupos_pft.R guarda efectos parciales cuando dominio == 'Polígono';
    pasamos temporalmente dominio='Polígono' y luego lo renombramos a 'Pacífico costero'."""
    frames = []
    for resp, fam in ALL_RESPONSES:
        for ver, excl in [("principal", False), ("sens_excl_2016_2018", True)]:
            d, Z = build_design(env, pft_pac, resp, excl=excl)
            Z = Z.copy()
            Z["y"] = d["y"].values
            Z["familia"] = fam
            Z["respuesta"] = resp
            Z["version"] = ver
            Z["dominio"] = "Polígono"  # para que 02b_gam_grupos_pft.R exporte efectos parciales
            Z["mes"] = d.index
            frames.append(Z)
    data = pd.concat(frames, ignore_index=True)
    csv_in = c.DER / "A2c_datos_gam_pacifico.csv"
    data.to_csv(csv_in, index=False)

    with tempfile.TemporaryDirectory() as tmpd:
        r = subprocess.run(
            ["Rscript", str(c.HERE / "02b_gam_grupos_pft.R"), str(csv_in), tmpd],
            capture_output=True, text=True,
        )
        if r.stdout:
            print(r.stdout[-3000:])
        if r.stderr:
            print(r.stderr[-1500:])
        if r.returncode != 0:
            raise SystemExit("02b_gam_grupos_pft.R falló para Pacífico costero")

        mapping = {
            "A2b_gam_pft_resumen.csv": "A2c_pacifico_gam_pft_resumen.csv",
            "A2b_gam_pft_suavizadores.csv": "A2c_pacifico_gam_pft_suavizadores.csv",
            "A2b_gam_pft_efectos_parciales.csv": "A2c_pacifico_gam_pft_efectos_parciales.csv",
        }
        for src_name, dst_name in mapping.items():
            df = pd.read_csv(Path(tmpd) / src_name)
            df["dominio"] = "Pacífico costero"
            df.to_csv(tab / dst_name, index=False)


# ------------------------------------------------------------------ figuras
def save_png(fig, out, name):
    import matplotlib.pyplot as plt
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    p = out / f"{name}.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("figura", p)


def fig_pacifico_series(env, T_nut, out):
    plt = c.style()
    keys = ["NO3_0_50", "NO3_50_150", "SI_50_150", "SiN_50_150", "nitraclina", "chl_sup"]
    fig, axes = plt.subplots(len(keys), 1, figsize=(174 * c.MM, 205 * c.MM), sharex=True)
    for ax, k, tg in zip(axes, keys, "abcdef"):
        s = env[k].loc["2002-07":f"{c.FIN}-12"]
        ax.plot(s.index, s, color=c.GRID, lw=0.6)
        ax.plot(s.index, s.rolling(12, center=True, min_periods=6).mean(), color=c.INK, lw=1.1)
        t = T_nut[T_nut.variable == k].iloc[0]
        lin = t.escala == "lineal"
        a = t.media_2003_2011 if lin else 10 ** t.media_2003_2011
        b = t[f"media_2013_{c.FIN}"]
        b = b if lin else 10 ** b
        ax.hlines(a, pd.Timestamp("2003-01-01"), pd.Timestamp("2011-12-31"), color="#2a78d6", lw=1.6)
        ax.hlines(b, pd.Timestamp("2013-01-01"), pd.Timestamp(f"{c.FIN}-12-31"), color="#eb6834", lw=1.6)
        ax.axvline(pd.Timestamp(c.BREAK), color="#a3341b", lw=0.7, ls="--")
        ax.axvline(pd.Timestamp(t.pettitt_fecha + "-01"), color=c.INK2, lw=0.7, ls=":")
        ax.text(
            0.995, 0.96,
            f"escalón nov-2012 {t.escalon_nov2012_delta:+.3g} (q={t.q_escalon_perm:.2f}); "
            f"Δ periodos {t.dif_periodos:+.3g} (q={t.q_dif:.2f}); Pettitt {t.pettitt_fecha}",
            transform=ax.transAxes, ha="right", va="top", fontsize=5.8, color=c.INK2,
        )
        if k == "chl_sup":
            ax.set_yscale("log")
        ax.set_ylabel(VAR_LABEL[k], fontsize=6.5)
        ax.grid(axis="y", color=c.GRID, lw=0.4)
        c.letter(ax, tg, x=-0.09)
    axes[-1].set_xlabel("Año")
    axes[0].set_title(
        f"PISCES, Pacífico costero (≤100 km, 23–30° N): mensual (gris), media móvil 12 m (negro), medias 2003–2011 y 2013–{c.FIN}",
        fontsize=6.8, color=c.INK2, loc="left",
    )
    fig.tight_layout(h_pad=0.3)
    save_png(fig, out, "A2c_pacifico_nutrientes_series_escalones")


def fig_pacifico_vs_golfo(tab, out):
    """Comparación cara a cara Pacífico costero vs Golfo de California (2002-2025):
    (a) Correlación máx. (0-6 m) en Pacífico costero,
    (b) R² y ΔR² nutrientes (Pacífico vs Golfo),
    (c) Matriz de z Newey-West para NO3 y Si:N (Golfo vs Pacífico, *q<0.05 OLS-NW, †p<0.05 GAMM-AR1)."""
    plt = c.style()
    order = BIOMASS_VARS + COMP_VARS
    ylabels = [RESP_LABEL[v] for v in order]

    bc_pac = pd.read_csv(tab / "A2c_pacifico_correlacion_maxima_pft.csv")
    bc_pac = bc_pac[bc_pac.version == "principal"]
    r_pac = pd.read_csv(tab / "A2c_pacifico_regresion_multiple_pft.csv")
    r_pac = r_pac[r_pac.version == "principal"]
    r_gol = pd.read_csv(tab / "A2b_regresion_multiple_pft.csv")
    r_gol = r_gol[(r_gol.version == "principal") & (r_gol.dominio == "Polígono")]
    g_pac = pd.read_csv(tab / "A2c_pacifico_gam_pft_resumen.csv")
    g_pac = g_pac[g_pac.version == "principal"].set_index("respuesta")
    g_gol = pd.read_csv(tab / "A2b_gam_pft_resumen.csv")
    g_gol = g_gol[(g_gol.version == "principal") & (g_gol.dominio == "Polígono")].set_index("respuesta")
    s_pac = pd.read_csv(tab / "A2c_pacifico_gam_pft_suavizadores.csv")
    s_pac = s_pac[s_pac.version == "principal"]
    s_gol = pd.read_csv(tab / "A2b_gam_pft_suavizadores.csv")
    s_gol = s_gol[(s_gol.version == "principal") & (s_gol.dominio == "Polígono")]

    fig = plt.figure(figsize=(194 * c.MM, 152 * c.MM))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.15, 1.05, 1.0], wspace=0.20)
    ax0 = fig.add_subplot(gs[0, 0])
    ax1 = fig.add_subplot(gs[0, 1], sharey=ax0)
    ax2 = fig.add_subplot(gs[0, 2], sharey=ax0)

    # Panel (a): Heatmap r máximo en Pacífico costero
    M = np.full((len(order), len(PRED_CORR)), np.nan)
    Lmat = np.full((len(order), len(PRED_CORR)), -1, dtype=int)
    Qmat = np.full((len(order), len(PRED_CORR)), np.nan)
    for i, rv in enumerate(order):
        for j, pv in enumerate(PRED_CORR):
            row = bc_pac[(bc_pac.respuesta == rv) & (bc_pac.predictor == pv)]
            if len(row):
                M[i, j] = row.iloc[0]["r"]
                Lmat[i, j] = int(row.iloc[0]["desfase_meses"])
                Qmat[i, j] = row.iloc[0]["q_BH_resp_dominio"]
    im0 = ax0.imshow(M, cmap="RdBu_r", vmin=-0.65, vmax=0.65, aspect="auto")
    for i in range(len(order)):
        for j in range(len(PRED_CORR)):
            if np.isfinite(M[i, j]):
                sig = "*" if (np.isfinite(Qmat[i, j]) and Qmat[i, j] < 0.05) else ""
                col = "white" if abs(M[i, j]) > 0.38 else c.INK
                ax0.text(j, i, f"{M[i, j]:+.2f}{sig}\n(L{Lmat[i, j]})",
                         ha="center", va="center", fontsize=5.3, color=col)
    ax0.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
    ax0.set_xticks(range(len(PRED_CORR)))
    ax0.set_xticklabels([PRED_LABEL[p] for p in PRED_CORR], fontsize=5.9)
    ax0.set_yticks(range(len(order)))
    ax0.set_yticklabels(ylabels, fontsize=6.6)
    ax0.set_title("Pacífico: corr. máx. (0–6 m; *q<0.05)", fontsize=7.0)
    cb0 = fig.colorbar(im0, ax=ax0, fraction=0.042, pad=0.11, orientation="horizontal")
    cb0.set_label("r (anomalías mensuales)", fontsize=6.0)
    cb0.ax.tick_params(labelsize=5.8)
    c.letter(ax0, "a", x=-0.28, y=1.02)

    # Panel (b): ΔR² nutrientes y R² total (Pacífico vs Golfo)
    rp_p = r_pac[r_pac.predictor == "NO3_50_150"].set_index("respuesta")
    rp_g = r_gol[r_gol.predictor == "NO3_50_150"].set_index("respuesta")
    y_pos = np.arange(len(order))
    h = 0.34

    # Golfo (arriba, azul) y Pacífico (abajo, naranja)
    ax1.barh(y_pos - h / 2, [rp_g.loc[v, "R2_TSM_CM"] for v in order], height=h, color="#b5cde8", label="Golfo: TSM+CM")
    ax1.barh(
        y_pos - h / 2,
        [max(0.0, rp_g.loc[v, "delta_R2_nutrientes"]) for v in order],
        left=[rp_g.loc[v, "R2_TSM_CM"] for v in order],
        height=h, color="#2a78d6", label="Golfo: +NO$_3$, Si:N",
    )
    ax1.barh(y_pos + h / 2, [rp_p.loc[v, "R2_TSM_CM"] for v in order], height=h, color="#f5c2a8", label="Pacífico: TSM+CM")
    ax1.barh(
        y_pos + h / 2,
        [max(0.0, rp_p.loc[v, "delta_R2_nutrientes"]) for v in order],
        left=[rp_p.loc[v, "R2_TSM_CM"] for v in order],
        height=h, color="#eb6834", label="Pacífico: +NO$_3$, Si:N",
    )
    ax1.scatter([g_gol.loc[v, "devianza_explicada"] for v in order], y_pos - h / 2,
                color="#143d73", s=11, marker="D", zorder=5, label="GAM Golfo")
    ax1.scatter([g_pac.loc[v, "devianza_explicada"] for v in order], y_pos + h / 2,
                color="#8c2e0a", s=11, marker="o", zorder=5, label="GAM Pacífico")
    ax1.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
    ax1.set_xlim(0, 0.78)
    ax1.set_xlabel("R² lineal (barras) y devianza GAM (puntos)", fontsize=6.1)
    ax1.set_title("Varianza explicada: Golfo vs Pacífico", fontsize=7.0)
    ax1.grid(axis="x", color=c.GRID, lw=0.4)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=2,
               frameon=True, facecolor="white", framealpha=0.95, fontsize=5.3)
    plt.setp(ax1.get_yticklabels(), visible=False)
    c.letter(ax1, "b", x=-0.04, y=1.02)

    # Panel (c): Matriz z Newey-West (Golfo NO3, Pac NO3, Golfo Si:N, Pac Si:N) + marcas * y †
    cols = [
        ("Golfo\nNO$_3$", r_gol, s_gol, "NO3_50_150"),
        ("Pac.\nNO$_3$", r_pac, s_pac, "NO3_50_150"),
        ("Golfo\nSi:N", r_gol, s_gol, "SiN_50_150"),
        ("Pac.\nSi:N", r_pac, s_pac, "SiN_50_150"),
    ]
    Zmat = np.full((len(order), 4), np.nan)
    Qmat2 = np.full((len(order), 4), np.nan)
    ARmat2 = np.full((len(order), 4), np.nan)
    for j, (_, rdf, sdf, pred) in enumerate(cols):
        for i, rv in enumerate(order):
            row = rdf[(rdf.respuesta == rv) & (rdf.predictor == pred)]
            if len(row):
                r0 = row.iloc[0]
                se = (r0["IC95_sup"] - r0["IC95_inf"]) / (2 * 1.96)
                Zmat[i, j] = r0["coef_por_DE"] / se if se > 0 else np.nan
                Qmat2[i, j] = r0["q_BH_familia"]
            gr = sdf[(sdf.respuesta == rv) & (sdf.termino == f"s({pred})")]
            if len(gr):
                ARmat2[i, j] = gr.iloc[0]["p_gamm_AR1"]
    im2 = ax2.imshow(Zmat, cmap="RdBu_r", vmin=-5.0, vmax=5.0, aspect="auto")
    for i in range(len(order)):
        for j in range(4):
            if np.isfinite(Zmat[i, j]):
                mk = ("*" if (np.isfinite(Qmat2[i, j]) and Qmat2[i, j] < 0.05) else "") + (
                    "†" if (np.isfinite(ARmat2[i, j]) and ARmat2[i, j] < 0.05) else ""
                )
                col = "white" if abs(Zmat[i, j]) > 2.8 else c.INK
                ax2.text(j, i, f"{Zmat[i, j]:+.1f}{mk}", ha="center", va="center", fontsize=5.8, color=col)
    ax2.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
    ax2.axvline(1.5, color=c.INK, lw=0.8, ls="--")
    ax2.set_xticks(range(4))
    ax2.set_xticklabels([x[0] for x in cols], fontsize=6.0)
    ax2.set_title("z OLS-NW (*q<0.05; †AR1 p<0.05)", fontsize=7.0)
    cb2 = fig.colorbar(im2, ax=ax2, fraction=0.042, pad=0.11, orientation="horizontal")
    cb2.set_label("z Newey-West (coef / EE)", fontsize=6.0)
    cb2.ax.tick_params(labelsize=5.8)
    plt.setp(ax2.get_yticklabels(), visible=False)
    c.letter(ax2, "c", x=-0.04, y=1.02)

    fig.suptitle(
        "Efecto de nutrientes PISCES sobre fitoplancton: Pacífico costero vs. Golfo de California (2002–2025; *clorofitas: sensibilidad)",
        fontsize=7.5, y=0.99, color=c.INK,
    )
    save_png(fig, out, "A2c_pacifico_vs_golfo_nutrientes_pft")


def fig_pacifico_gam(tab, out):
    P = pd.read_csv(tab / "A2c_pacifico_gam_pft_efectos_parciales.csv")
    S = pd.read_csv(tab / "A2c_pacifico_gam_pft_suavizadores.csv")
    R = pd.read_csv(tab / "A2c_pacifico_gam_pft_resumen.csv")
    P = P[P.version == "principal"]
    S = S[S.version == "principal"]
    R = R[R.version == "principal"].set_index("respuesta")

    resps = ["CHL", "DIATO", "DINO", "HAPTO", "PROKAR", "log_DIATO_DINO"]
    preds = ["NO3_50_150", "SiN_50_150", "TSM", "CM"]
    col_map = {
        "CHL": "#444444", "DIATO": c.COL["DIATO"], "DINO": c.COL["DINO"],
        "HAPTO": c.COL["HAPTO"], "PROKAR": c.COL["PROKAR"], "log_DIATO_DINO": "#7b3fa0",
    }
    plt = c.style()
    fig, axes = plt.subplots(len(resps), len(preds), figsize=(178 * c.MM, 185 * c.MM), sharex="col")
    for i, rv in enumerate(resps):
        col = col_map[rv]
        for j, pv in enumerate(preds):
            ax = axes[i, j]
            g = P[(P.respuesta == rv) & (P.predictor == pv)]
            ax.fill_between(g.x, g.fit - 1.96 * g.se, g.fit + 1.96 * g.se, color=col, alpha=0.18, lw=0)
            ax.plot(g.x, g.fit, color=col, lw=1.15)
            ax.axhline(0, color=c.INK2, lw=0.4)
            s = S[(S.respuesta == rv) & (S.termino == f"s({pv})")]
            if len(s):
                s0 = s.iloc[0]
                p1 = "<0.001" if s0.p < 0.001 else f"{s0.p:.3f}"
                p2 = "NA" if not np.isfinite(s0.p_gamm_AR1) else ("<0.001" if s0.p_gamm_AR1 < 0.001 else f"{s0.p_gamm_AR1:.3f}")
                ax.text(0.03, 0.95, f"edf {s0.edf:.1f} | p={p1}\nAR1 p={p2}",
                        transform=ax.transAxes, va="top", ha="left", fontsize=5.4, color=c.INK2)
            ax.grid(axis="y", color=c.GRID, lw=0.35)
            if i == 0:
                ax.set_title(PRED_LABEL[pv].replace("\n", " "), fontsize=7.0)
            if i == len(resps) - 1:
                ax.set_xlabel("anomalía (DE)", fontsize=6.4)
            if j == 0:
                dev = 100 * R.loc[rv, "devianza_explicada"]
                dnut = 100 * R.loc[rv, "delta_dev_nutrientes"]
                ax.set_ylabel(f"{RESP_LABEL[rv]}\n(dev {dev:.0f}%, Δnut +{dnut:.0f}%)", fontsize=6.1)
    fig.suptitle(
        "Efectos parciales GAM — Pacífico costero (2002–2025; p sin AR1 y p con GAMM-AR1)",
        fontsize=7.6, y=0.995, color=c.INK,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.985], h_pad=0.35, w_pad=0.3)
    save_png(fig, out, "A2c_pacifico_gam_efectos_parciales_pft")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(c.OUT))
    ap.add_argument("--only-figs", action="store_true")
    a = ap.parse_args()

    tab = Path(a.out) / "tablas"
    figd = Path(a.out) / "figuras"
    tab.mkdir(parents=True, exist_ok=True)
    figd.mkdir(parents=True, exist_ok=True)

    if a.only_figs:
        env = load_pacifico_env()
        T_nut = pd.read_csv(tab / "A2c_pacifico_pruebas_nutrientes.csv")
        fig_pacifico_series(env, T_nut, figd)
        fig_pacifico_vs_golfo(tab, figd)
        fig_pacifico_gam(tab, figd)
        print("Figuras A2c regeneradas.")
        return

    env = load_pacifico_env()
    pft_pac = load_pacifico_pft()
    pft_gol = load_golfo_pft()

    # 1. Pruebas de nutrientes PISCES en Pacífico costero
    T_nut = run_nutrient_tests(env)
    T_nut.to_csv(tab / "A2c_pacifico_pruebas_nutrientes.csv", index=False)
    print("\n=== Pruebas de nutrientes PISCES — Pacífico costero (2002–2025) ===")
    print(T_nut[["variable", "media_2003_2011", f"media_2013_{c.FIN}", "escalon_nov2012_delta",
                 "q_escalon_perm", "dif_periodos", "q_dif", "pettitt_fecha"]].round(4).to_string(index=False))

    # 2. Validación de clorofila PISCES en Pacífico costero
    V_chl, S_chl = run_chl_validation(env, pft_pac)
    V_chl.to_csv(tab / "A2c_pacifico_validacion_clorofila.csv", index=False)
    S_chl.to_csv(tab / "A2c_pacifico_validacion_escalones_clorofila.csv", index=False)
    print("\n=== Validación chl_sup PISCES vs GlobColour — Pacífico costero ===")
    print(V_chl.round(3).to_string(index=False))

    # 3. Actualización 2002-2025 de PFTs Pacífico vs Golfo
    P_cmp = run_pft_comparison_2025(pft_pac, pft_gol)
    P_cmp.to_csv(tab / "A2c_pft_pacifico_vs_golfo_2025.csv", index=False)
    print("\n=== PFTs Pacífico vs Golfo (2002–2025) ===")
    print(P_cmp[["variable", "razon_pac_gol", "tend_pct_anual_golfo", "tend_pct_anual_pacifico",
                 "pettitt_golfo", "pettitt_pacifico", "coherencia_r", "coherencia_r_dif"]].round(3).to_string(index=False))

    # 4. Correlaciones con desfase 0-6 meses
    C = pd.concat([
        run_correlations(env, pft_pac, "principal", excl=False),
        run_correlations(env, pft_pac, "sens_excl_2016_2018", excl=True),
    ], ignore_index=True)
    C.to_csv(tab / "A2c_pacifico_correlaciones_desfase_pft.csv", index=False)
    idx_best = C.groupby(["familia", "respuesta", "version", "dominio", "predictor"])["r"].apply(
        lambda s: s.abs().idxmax()
    ).values
    best = C.loc[idx_best].sort_values(["familia", "version", "respuesta", "predictor"])
    best.to_csv(tab / "A2c_pacifico_correlacion_maxima_pft.csv", index=False)

    # 5. Regresión múltiple Newey-West
    R = pd.concat([
        run_regressions(env, pft_pac, "principal", excl=False),
        run_regressions(env, pft_pac, "sens_excl_2016_2018", excl=True),
    ], ignore_index=True)
    R.to_csv(tab / "A2c_pacifico_regresion_multiple_pft.csv", index=False)
    rp = R[R.version == "principal"]
    piv = rp.pivot(index=["familia", "respuesta"], columns="predictor", values="coef_por_DE")
    piv_q = rp.pivot(index=["familia", "respuesta"], columns="predictor", values="q_BH_familia")
    r2s = rp.drop_duplicates(["familia", "respuesta"]).set_index(["familia", "respuesta"])[
        ["R2_solo_TSM", "R2_TSM_CM", "R2", "delta_R2_nutrientes", "n"]
    ]
    print("\n=== Regresión múltiple Newey-West — Pacífico costero (principal, 2002–2025) ===")
    print(pd.concat([piv.round(4), r2s.round(3)], axis=1).to_string())
    print("\n=== q_BH (familia) — Pacífico costero (principal) ===")
    print(piv_q.round(4).to_string())

    # 6. GAM + GAMM-AR(1)
    run_gam_pacifico(env, pft_pac, tab)

    # 7. Figuras
    fig_pacifico_series(env, T_nut, figd)
    fig_pacifico_vs_golfo(tab, figd)
    fig_pacifico_gam(tab, figd)

    print("\nAnálisis 2c (Pacífico costero 2000–2025) completado exitosamente.")


if __name__ == "__main__":
    main()

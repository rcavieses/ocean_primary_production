#!/usr/bin/env python3
"""
Análisis 2b: efecto de los nutrientes de PISCES (NO3, Si, Si:N, nitraclina) sobre
TODOS los grupos funcionales de fitoplancton (biomasa y composición relativa) en el
Golfo de California (2002-07 a 2025-12).

Extiende el marco del Análisis 2 (02_nutrientes_pisces.py / 02_gam.R, que solo evaluaba
DIATO) a:
  1. Familia 'biomasa' (anomalías mensuales desestacionalizadas de log10):
       CHL, DIATO, DINO, HAPTO, PROKAR, GREEN (marcada como sensibilidad por escalón 2016-2018).
  2. Familia 'composicion' (anomalías mensuales desestacionalizadas):
       pct_DIATO, pct_DINO, pct_HAPTO, pct_PROKAR (% sobre la suma de los 4 grupos robustos
       DIATO+DINO+HAPTO+PROKAR, sin GREEN para no contaminar las fracciones con su escalón),
       log_DIATO_DINO = log10(DIATO / DINO),
       log_DIATO_PROKAR = log10(DIATO / PROKAR).

Predictores (mismo conjunto que A2):
  - Correlaciones con desfase 0-6 meses (nutriente adelanta a fitoplancton, grados de libertad
    efectivos de Pyper y Peterman 1998): NO3_50_150, SI_50_150, SiN_50_150, NO3_0_50, nitraclina.
  - Regresión múltiple estandarizada (errores HAC Newey-West con 12 rezagos):
    y ~ NO3_50_150 + SiN_50_150 + TSM + CM
    Reporta además R² solo TSM, R² físico (TSM + CM) y ΔR² incremental de nutrientes.
  - GAM (mgcv, k=4, REML) y GAMM con residuos AR(1) (nlme::corAR1) vía 02b_gam_grupos_pft.R.

Sensibilidades (idénticas a A2):
  - principal: Polígono + 5 bandas latitudinales
  - sens_excl_2016_2018: excluyendo junio 2016 – mayo 2018 (Polígono + 5 bandas)
  - sens_mascara_prof: Polígono|prof (profundidad >= 50 m y distancia a costa >= 10 km)

Nota metodológica: la clorofila de PISCES falla la validación frente a GlobColour/MODIS
(ver A2_validacion_clorofila.csv) y los nutrientes de PISCES no están validados aquí contra
datos in situ; por tanto, los resultados se interpretan como exploratorios.

Uso:
    venv/bin/python analysis/complementarios/02b_nutrientes_grupos_pft.py
"""
import argparse
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

import comun as c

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


def load_pisces_series(path=None):
    p = Path(path or (c.DER / "A2_series_pisces.csv"))
    df = pd.read_csv(p, parse_dates=["mes"])
    return {dom: g.drop(columns="dominio").set_index("mes").sort_index() for dom, g in df.groupby("dominio")}


def load_pasada_all():
    P = pd.read_csv(c.BASE / "derivados" / "pasada_mensual.csv", parse_dates=["mes"])
    out = {}
    for dom in ["Polígono"] + list(c.REGIONS) + ["Polígono|prof"]:
        key = "mascara:d_prof_ge50m_y_dist_ge10km" if dom == "Polígono|prof" else f"region:{dom}"
        sub = P[P.dominio == key].pivot(index="mes", columns="variable", values="estandar").sort_index()
        sub.index.name = None
        out[dom] = sub
    return out


def response_anomaly(pasada_dom, resp):
    """Devuelve serie mensual desestacionalizada en 2002-07..FIN-12 para la respuesta solicitada."""
    df = pasada_dom.loc["2002-07":f"{c.FIN}-12"]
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
    raise ValueError(f"Respuesta desconocida: {resp}")


def anomalies(s):
    return c.deseason(s.loc["2002-07":f"{c.FIN}-12"])


def build_design(PS, pasada, cov, resp, dom, excl=False):
    covdom = "Polígono" if dom == "Polígono|prof" else dom
    y = response_anomaly(pasada[dom], resp).rename("y")
    if excl:
        y = c.exclude_window(y)
    X = pd.DataFrame({
        "NO3_50_150": anomalies(PS[dom]["NO3_50_150"]),
        "SiN_50_150": anomalies(PS[dom]["SiN_50_150"]),
        "TSM": anomalies(cov["TSM"][covdom]),
        "CM": anomalies(cov["CM"][covdom]),
    })
    d = pd.concat([y, X], axis=1, join="inner").dropna()
    Z = (d[PRED_MOD] - d[PRED_MOD].mean()) / d[PRED_MOD].std()
    return d, Z


def run_correlations(PS, pasada, version, doms, excl=False):
    frames = []
    for resp, fam in ALL_RESPONSES:
        for dom in doms:
            y = response_anomaly(pasada[dom], resp)
            if excl:
                y = c.exclude_window(y)
            sub = []
            for k in PRED_CORR:
                x = anomalies(PS[dom][k])
                for L in range(7):
                    sub.append({
                        "familia": fam, "respuesta": resp, "version": version,
                        "dominio": dom, "predictor": k, "desfase_meses": L,
                        **c.corr_neff(x.shift(L), y),
                    })
            S = pd.DataFrame(sub)
            S["q_BH_resp_dominio"] = c.bh(S["p"].values)
            frames.append(S)
    C = pd.concat(frames, ignore_index=True)
    # Corrección BH global dentro de cada familia y versión
    C["q_BH_familia"] = np.nan
    for fam in C["familia"].unique():
        m = C["familia"] == fam
        C.loc[m, "q_BH_familia"] = c.bh(C.loc[m, "p"].values)
    return C


def run_regressions(PS, pasada, cov, version, doms, excl=False):
    rows = []
    for resp, fam in ALL_RESPONSES:
        for dom in doms:
            d, Z = build_design(PS, pasada, cov, resp, dom, excl=excl)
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
                    "dominio": dom, "predictor": k,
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
    # q_BH por respuesta (equivalente al A2 original para DIATO) y por familia
    T["q_BH_respuesta"] = np.nan
    for resp in T["respuesta"].unique():
        m = T["respuesta"] == resp
        T.loc[m, "q_BH_respuesta"] = c.bh(T.loc[m, "p_NW"].values)
    T["q_BH_familia"] = np.nan
    for fam in T["familia"].unique():
        m = T["familia"] == fam
        T.loc[m, "q_BH_familia"] = c.bh(T.loc[m, "p_NW"].values)
    return T


def run_gam_r(PS, pasada, cov, doms, tab):
    frames = []
    specs = (
        [("principal", d, False) for d in doms]
        + [("sens_excl_2016_2018", "Polígono", True)]
        + [("sens_mascara_prof", "Polígono|prof", False)]
    )
    for resp, fam in ALL_RESPONSES:
        for ver, dom, excl in specs:
            d, Z = build_design(PS, pasada, cov, resp, dom, excl=excl)
            if len(d) < 60:
                continue
            Z = Z.copy()
            Z["y"] = d["y"].values
            Z["familia"] = fam
            Z["respuesta"] = resp
            Z["version"] = ver
            Z["dominio"] = dom
            Z["mes"] = d.index
            frames.append(Z)
    data = pd.concat(frames, ignore_index=True)
    csv_in = c.DER / "A2b_datos_gam_pft.csv"
    data.to_csv(csv_in, index=False)
    r = subprocess.run(
        ["Rscript", str(c.HERE / "02b_gam_grupos_pft.R"), str(csv_in), str(tab)],
        capture_output=True, text=True,
    )
    if r.stdout:
        print(r.stdout[-3500:])
    if r.stderr:
        print(r.stderr[-1500:])
    if r.returncode != 0:
        raise SystemExit("02b_gam_grupos_pft.R falló")


def verify_diato_reproducibility(R_new, tab):
    """Comprueba que DIATO en A2b coincide exactamente con A2_regresion_multiple.csv."""
    a2_path = tab / "A2_regresion_multiple.csv"
    if not a2_path.exists():
        return
    a2 = pd.read_csv(a2_path)
    sub = R_new[R_new["respuesta"] == "DIATO"].merge(
        a2, on=["version", "dominio", "predictor"], suffixes=("_A2b", "_A2")
    )
    max_diff_coef = np.max(np.abs(sub["coef_por_DE_A2b"] - sub["coef_por_DE_A2"]))
    max_diff_r2 = np.max(np.abs(sub["R2_A2b"] - sub["R2_A2"]))
    print(f"[Control reproducibilidad DIATO vs A2] max|Δcoef|={max_diff_coef:.2e}, max|ΔR²|={max_diff_r2:.2e}")
    assert max_diff_coef < 1e-7 and max_diff_r2 < 1e-7, "Discrepancia con A2_regresion_multiple.csv"


# ------------------------------------------------------------------ figuras
def save_png(fig, out, name):
    import matplotlib.pyplot as plt
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    p = out / f"{name}.png"
    fig.savefig(p, dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("figura", p)


def fig_overview_poligono(best_corr, R, gam_res, gam_sm, out):
    """Figura 1: (a) Correlación máxima nutriente-PFT en Polígono, (b) Descomposición R² (TSM, +CM, +Nutrientes),
    (c) Coeficientes estandarizados Newey-West de NO3 y Si:N con IC95 % (principal vs sensibilidades)."""
    plt = c.style()
    order = BIOMASS_VARS + COMP_VARS
    ylabels = [RESP_LABEL[v] for v in order]

    fig = plt.figure(figsize=(192 * c.MM, 152 * c.MM))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.15, 1.0, 1.15], wspace=0.22)
    ax0 = fig.add_subplot(gs[0, 0])
    ax1 = fig.add_subplot(gs[0, 1], sharey=ax0)
    ax2 = fig.add_subplot(gs[0, 2], sharey=ax0)

    # Panel (a): Heatmap r máximo (desfase 0-6) en Polígono principal
    bc = best_corr[(best_corr.version == "principal") & (best_corr.dominio == "Polígono")]
    M = np.full((len(order), len(PRED_CORR)), np.nan)
    Lmat = np.full((len(order), len(PRED_CORR)), -1, dtype=int)
    Qmat = np.full((len(order), len(PRED_CORR)), np.nan)
    for i, rv in enumerate(order):
        for j, pv in enumerate(PRED_CORR):
            row = bc[(bc.respuesta == rv) & (bc.predictor == pv)]
            if len(row):
                M[i, j] = row.iloc[0]["r"]
                Lmat[i, j] = int(row.iloc[0]["desfase_meses"])
                Qmat[i, j] = row.iloc[0]["q_BH_resp_dominio"]
    im = ax0.imshow(M, cmap="RdBu_r", vmin=-0.65, vmax=0.65, aspect="auto")
    for i in range(len(order)):
        for j in range(len(PRED_CORR)):
            if np.isfinite(M[i, j]):
                sig = "*" if (np.isfinite(Qmat[i, j]) and Qmat[i, j] < 0.05) else ""
                txt_col = "white" if abs(M[i, j]) > 0.38 else c.INK
                ax0.text(j, i, f"{M[i, j]:+.2f}{sig}\n(L{Lmat[i, j]})",
                         ha="center", va="center", fontsize=5.3, color=txt_col)
    ax0.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
    ax0.set_xticks(range(len(PRED_CORR)))
    ax0.set_xticklabels([PRED_LABEL[p] for p in PRED_CORR], fontsize=6.0)
    ax0.set_yticks(range(len(order)))
    ax0.set_yticklabels(ylabels, fontsize=6.6)
    ax0.set_title("Correlación máx. (0–6 m; *q<0.05)", fontsize=7.2)
    cb = fig.colorbar(im, ax=ax0, fraction=0.042, pad=0.11, orientation="horizontal")
    cb.set_label("r (anomalías mensuales)", fontsize=6.0)
    cb.ax.tick_params(labelsize=5.8)
    c.letter(ax0, "a", x=-0.28, y=1.02)

    # Panel (b): Descomposición de varianza explicada (R² lineal y devianza GAM) en Polígono principal
    rp = R[(R.version == "principal") & (R.dominio == "Polígono") & (R.predictor == "NO3_50_150")].set_index("respuesta")
    gp = gam_res[(gam_res.version == "principal") & (gam_res.dominio == "Polígono")].set_index("respuesta")
    y_pos = np.arange(len(order))
    r2_tsm = [rp.loc[v, "R2_solo_TSM"] for v in order]
    r2_cm = [max(0.0, rp.loc[v, "R2_TSM_CM"] - rp.loc[v, "R2_solo_TSM"]) for v in order]
    r2_nut = [max(0.0, rp.loc[v, "delta_R2_nutrientes"]) for v in order]
    dev_gam = [gp.loc[v, "devianza_explicada"] for v in order]

    ax1.barh(y_pos, r2_tsm, height=0.62, color="#d97a4a", label="TSM")
    ax1.barh(y_pos, r2_cm, left=r2_tsm, height=0.62, color="#8fa8bf", label="+ CM")
    ax1.barh(y_pos, r2_nut, left=np.array(r2_tsm) + np.array(r2_cm), height=0.62, color="#2a78d6", label="+ NO$_3$ y Si:N")
    ax1.scatter(dev_gam, y_pos, color=c.INK, s=16, zorder=5, marker="D", label="Devianza GAM")
    for i, v in enumerate(order):
        tot = rp.loc[v, "R2"]
        dnut = rp.loc[v, "delta_R2_nutrientes"]
        ax1.text(max(tot, dev_gam[i]) + 0.015, i, f"+{100 * dnut:.0f}%", va="center", fontsize=5.6, color="#1d5aa6")
    ax1.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
    ax1.set_xlim(0, 0.78)
    ax1.set_xlabel("R² / devianza GAM (etiqueta: ΔR² nut.)", fontsize=6.2)
    ax1.set_title("Varianza explicada (Polígono)", fontsize=7.2)
    ax1.grid(axis="x", color=c.GRID, lw=0.4)
    ax1.legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=2,
        frameon=True, facecolor="white", framealpha=0.95, fontsize=5.6,
    )
    plt.setp(ax1.get_yticklabels(), visible=False)
    c.letter(ax1, "b", x=-0.04, y=1.02)

    # Panel (c): Coeficientes estandarizados Newey-West de NO3_50_150 y SiN_50_150 en Polígono
    sub_pol = R[(R.version == "principal") & (R.dominio == "Polígono")].copy()
    ax2.axvline(0, color=c.INK2, lw=0.6)
    ax2.axvspan(-1.96, 1.96, color="#f0efec", zorder=0)
    offsets = {"NO3_50_150": -0.17, "SiN_50_150": 0.17}
    colors = {"NO3_50_150": "#2a78d6", "SiN_50_150": "#1baf7a"}
    labels = {"NO3_50_150": "NO$_3$ 50–150 m", "SiN_50_150": "Si:N 50–150 m"}
    for pred in ["NO3_50_150", "SiN_50_150"]:
        s = sub_pol[sub_pol.predictor == pred].set_index("respuesta")
        zs, qs = [], []
        for v in order:
            se = (s.loc[v, "IC95_sup"] - s.loc[v, "IC95_inf"]) / (2 * 1.96)
            zs.append(s.loc[v, "coef_por_DE"] / se if se > 0 else np.nan)
            qs.append(s.loc[v, "q_BH_familia"])
        yy = y_pos + offsets[pred]
        for yi, zi, qi in zip(yy, zs, qs):
            filled = np.isfinite(qi) and qi < 0.05
            ax2.plot([0, zi], [yi, yi], color=colors[pred], lw=1.0, alpha=0.75)
            ax2.scatter(
                zi, yi, s=26, color=colors[pred] if filled else "white",
                edgecolor=colors[pred], lw=1.1, zorder=4,
            )
        ax2.scatter([], [], s=26, color=colors[pred], label=labels[pred])
    ax2.scatter([], [], s=24, color="white", edgecolor=c.INK2, lw=1.0, label="q_BH ≥ 0.05")
    ax2.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
    ax2.set_xlabel("z Newey-West (coef/EE; gris: |z|<1.96)", fontsize=6.2)
    ax2.set_title("Efecto parcial de nutrientes (OLS-NW)", fontsize=7.2)
    ax2.grid(axis="x", color=c.GRID, lw=0.4)
    ax2.legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=2,
        frameon=True, facecolor="white", framealpha=0.95, fontsize=5.6,
    )
    plt.setp(ax2.get_yticklabels(), visible=False)
    c.letter(ax2, "c", x=-0.04, y=1.02)

    fig.suptitle(
        "Efecto de nutrientes PISCES sobre grupos de fitoplancton y composición relativa (Golfo de California, 2002–2025; *clorofitas: sensibilidad)",
        fontsize=7.6, y=0.99, color=c.INK,
    )
    save_png(fig, out, "A2b_nutrientes_pft_resumen_poligono")


def fig_regional_matrix(R, gam_sm, out):
    """Figura 2: Matriz región × grupo del estadístico z Newey-West para NO3 50-150 y Si:N 50-150,
    con marcas de q_BH < 0.05 y punto adicional cuando GAMM-AR(1) también da p < 0.05."""
    plt = c.style()
    doms = ["Polígono", "Alto Golfo", "Grandes Islas", "Golfo central", "Golfo sur", "Entrada"]
    dom_short = ["Golfo\ncompleto", "Alto\nGolfo", "Grandes\nIslas", "Golfo\ncentral", "Golfo\nsur", "Entrada"]
    order = BIOMASS_VARS + COMP_VARS
    ylabels = [RESP_LABEL[v] for v in order]

    fig, axes = plt.subplots(1, 2, figsize=(178 * c.MM, 128 * c.MM), sharey=True)
    rp = R[R.version == "principal"].copy()
    gp = gam_sm[gam_sm.version == "principal"].copy()

    for ax, pred, title, tg in zip(
        axes,
        ["NO3_50_150", "SiN_50_150"],
        ["NO$_3$ 50–150 m (z Newey-West)", "Si:N 50–150 m (z Newey-West)"],
        "ab",
    ):
        Zmat = np.full((len(order), len(doms)), np.nan)
        Qmat = np.full((len(order), len(doms)), np.nan)
        ARmat = np.full((len(order), len(doms)), np.nan)
        for i, rv in enumerate(order):
            for j, dm in enumerate(doms):
                row = rp[(rp.respuesta == rv) & (rp.dominio == dm) & (rp.predictor == pred)]
                if len(row):
                    r0 = row.iloc[0]
                    se = (r0["IC95_sup"] - r0["IC95_inf"]) / (2 * 1.96)
                    Zmat[i, j] = r0["coef_por_DE"] / se if se > 0 else np.nan
                    Qmat[i, j] = r0["q_BH_familia"]
                grow = gp[(gp.respuesta == rv) & (gp.dominio == dm) & (gp.termino == f"s({pred})")]
                if len(grow):
                    ARmat[i, j] = grow.iloc[0]["p_gamm_AR1"]
        im = ax.imshow(Zmat, cmap="RdBu_r", vmin=-5.0, vmax=5.0, aspect="auto")
        for i in range(len(order)):
            for j in range(len(doms)):
                if np.isfinite(Zmat[i, j]):
                    marks = ""
                    if np.isfinite(Qmat[i, j]) and Qmat[i, j] < 0.05:
                        marks += "*"
                    if np.isfinite(ARmat[i, j]) and ARmat[i, j] < 0.05:
                        marks += "†"
                    col = "white" if abs(Zmat[i, j]) > 2.8 else c.INK
                    ax.text(j, i, f"{Zmat[i, j]:+.1f}{marks}", ha="center", va="center", fontsize=6.0, color=col)
        ax.axhline(len(BIOMASS_VARS) - 0.5, color=c.INK, lw=1.0)
        ax.axvline(0.5, color=c.INK, lw=0.8, ls="--")
        ax.set_xticks(range(len(doms)))
        ax.set_xticklabels(dom_short, fontsize=6.4)
        ax.set_yticks(range(len(order)))
        ax.set_yticklabels(ylabels, fontsize=6.6)
        ax.set_title(title, fontsize=7.4)
        c.letter(ax, tg, x=-0.06 if tg == "b" else -0.26, y=1.02)

    cb = fig.colorbar(im, ax=axes.ravel().tolist(), fraction=0.024, pad=0.02)
    cb.set_label("z Newey-West (coef / EE)", fontsize=6.5)
    cb.ax.tick_params(labelsize=6.2)
    fig.suptitle(
        "Respuesta regional a nutrientes PISCES (2002–2025): * q_BH < 0.05 (OLS-NW); † p < 0.05 en GAMM-AR(1)",
        fontsize=7.5, y=0.98, color=c.INK,
    )
    save_png(fig, out, "A2b_nutrientes_pft_matriz_regional")


def fig_gam_panels(tab, out):
    """Figura 3: Efectos parciales GAM para los 5 grupos clave + log10(DIATO/DINO) en el Polígono."""
    P = pd.read_csv(tab / "A2b_gam_pft_efectos_parciales.csv")
    S = pd.read_csv(tab / "A2b_gam_pft_suavizadores.csv")
    R = pd.read_csv(tab / "A2b_gam_pft_resumen.csv")
    P = P[(P.version == "principal") & (P.dominio == "Polígono")]
    S = S[(S.version == "principal") & (S.dominio == "Polígono")]
    R = R[(R.version == "principal") & (R.dominio == "Polígono")].set_index("respuesta")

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
        "Efectos parciales GAM (Polígono, 2002–2025; p sin AR1 y p con GAMM-AR1)",
        fontsize=7.6, y=0.995, color=c.INK,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.985], h_pad=0.35, w_pad=0.3)
    save_png(fig, out, "A2b_gam_efectos_parciales_pft")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pisces-csv", default=str(c.DER / "A2_series_pisces.csv"))
    ap.add_argument("--out", default=str(c.OUT))
    ap.add_argument("--only-figs", action="store_true", help="Solo regenera figuras desde tablas existentes")
    a = ap.parse_args()

    tab = Path(a.out) / "tablas"
    figd = Path(a.out) / "figuras"
    tab.mkdir(parents=True, exist_ok=True)
    figd.mkdir(parents=True, exist_ok=True)

    if a.only_figs:
        best = pd.read_csv(tab / "A2b_correlacion_maxima_pft.csv")
        R = pd.read_csv(tab / "A2b_regresion_multiple_pft.csv")
        gam_res = pd.read_csv(tab / "A2b_gam_pft_resumen.csv")
        gam_sm = pd.read_csv(tab / "A2b_gam_pft_suavizadores.csv")
        fig_overview_poligono(best, R, gam_res, gam_sm, figd)
        fig_regional_matrix(R, gam_sm, figd)
        fig_gam_panels(tab, figd)
        print("Figuras regeneradas.")
        return

    PS = load_pisces_series(a.pisces_csv)
    pasada = load_pasada_all()
    cov = c.covariables()
    doms = ["Polígono"] + list(c.REGIONS)

    # 1. Correlaciones con desfase 0-6 meses
    C = pd.concat([
        run_correlations(PS, pasada, "principal", doms, excl=False),
        run_correlations(PS, pasada, "sens_excl_2016_2018", doms, excl=True),
        run_correlations(PS, pasada, "sens_mascara_prof", ["Polígono|prof"], excl=False),
    ], ignore_index=True)
    C.to_csv(tab / "A2b_correlaciones_desfase_pft.csv", index=False)

    idx_best = C.groupby(["familia", "respuesta", "version", "dominio", "predictor"])["r"].apply(
        lambda s: s.abs().idxmax()
    ).values
    best = C.loc[idx_best].sort_values(["familia", "version", "dominio", "respuesta", "predictor"])
    best.to_csv(tab / "A2b_correlacion_maxima_pft.csv", index=False)
    print(f"Correlaciones guardadas: {len(C)} filas ({len(best)} máximos).")

    # 2. Regresión múltiple Newey-West
    R = pd.concat([
        run_regressions(PS, pasada, cov, "principal", doms, excl=False),
        run_regressions(PS, pasada, cov, "sens_excl_2016_2018", doms, excl=True),
        run_regressions(PS, pasada, cov, "sens_mascara_prof", ["Polígono|prof"], excl=False),
    ], ignore_index=True)
    R.to_csv(tab / "A2b_regresion_multiple_pft.csv", index=False)
    verify_diato_reproducibility(R, tab)

    # Imprimir resumen compacto para Polígono (principal)
    rp = R[(R.version == "principal") & (R.dominio == "Polígono")]
    piv = rp.pivot(index=["familia", "respuesta"], columns="predictor", values="coef_por_DE")
    piv_q = rp.pivot(index=["familia", "respuesta"], columns="predictor", values="q_BH_familia")
    r2s = rp.drop_duplicates(["familia", "respuesta"]).set_index(["familia", "respuesta"])[
        ["R2_solo_TSM", "R2_TSM_CM", "R2", "delta_R2_nutrientes", "n"]
    ]
    print("\n=== Regresión múltiple Newey-West (Polígono, principal) ===")
    print(pd.concat([piv.round(4), r2s.round(3)], axis=1).to_string())
    print("\n=== q_BH (familia) en Polígono (principal) ===")
    print(piv_q.round(4).to_string())

    # 3. GAM + GAMM-AR(1) en R
    run_gam_r(PS, pasada, cov, doms, tab)

    # 4. Figuras
    gam_res = pd.read_csv(tab / "A2b_gam_pft_resumen.csv")
    gam_sm = pd.read_csv(tab / "A2b_gam_pft_suavizadores.csv")
    fig_overview_poligono(best, R, gam_res, gam_sm, figd)
    fig_regional_matrix(R, gam_sm, figd)
    fig_gam_panels(tab, figd)

    print("\nAnálisis 2b completado exitosamente.")


if __name__ == "__main__":
    main()

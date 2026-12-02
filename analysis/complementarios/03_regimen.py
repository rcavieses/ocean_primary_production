#!/usr/bin/env python3
"""
Análisis 3: cambio de régimen multivariado (2003 al año final FIN de comun.py).

Matriz de medias anuales, por año fenológico (agosto a julio, etiqueta = año del florecimiento) y por año calendario:
  CHL de GlobColour y de MODIS-Aqua (R2022.0, mensual), diatomeas, haptofitas y dinoflagelados (media anual del log10
  mensual); métricas fenológicas del Análisis 1 (inicio, día del pico, duración y t50 de CHL y de DIATO); TSM, días de
  ola de calor (suma anual), transporte de Ekman, capa de mezcla y estratificación (revisión mayor, tarea 3); NO3, Si y
  Si:N en 50-150 m (PISCES, Análisis 2); Niño 3.4, PDO, NPGO y PMM. Cada variable se estandariza (media 0, DE 1).
  Media anual = media de las anomalías mensuales del año + media climatológica (igual a la media simple con 12 meses;
  evita el sesgo estacional si faltan meses); un año con menos de 9 meses queda sin valor y las variables con algún año
  faltante se excluyen de esa versión (se listan). MODIS mensual termina en octubre de 2024 (con FIN = 2025 queda fuera hasta extenderlo).
Versiones: principal (sin clorofitas); con_GREEN (agrega clorofitas); sin_PFT (solo CHL y su fenología, física,
  nutrientes e índices); excl_2016_2018 (sin los años 2016-2018, que contienen junio de 2016 a mayo de 2018);
  mascara_prof (CHL, PFT y fenología de GlobColour con la máscara de aguas profundas y alejadas de la costa).
Métodos:
  ACP de la matriz estandarizada (varianza explicada, cargas = correlación variable-componente; vara quebrada para los
  componentes); CONISS (rioja::chclust, distancia euclidiana) con número de grupos por vara quebrada (03_coniss.R);
  STARS (Rodionov, 2004) con longitud de corte L = 5 años, p = 0.10, peso de Huber H = 1 y preblanqueo IP4 (Rodionov, 2006,
  submuestras de 5 años) sobre PC1, PC2 y cada variable. Para cada cambio se reporta el RSI, la diferencia de medias entre
  regímenes, p de Welch entre regímenes y q (BH por versión y tipo de año). Los cambios en los últimos L - 1 años
  (FIN-3 a FIN) se marcan como provisionales (STARS los evalúa con menos de L años) y no entran en los conteos.
Uso:  python3 03_regimen.py
Salidas: salidas/tablas/A3_*.csv, salidas/figuras/A3_*.png
"""
import argparse
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

import comun as c

Y0, Y1 = 2003, c.FIN
PROV0 = Y1 - 3                      # primer año de cambios provisionales (últimos L - 1 = 4 años)
PHEN = ["inicio", "pico_dia", "duracion", "t50"]
PFT_VARS = ["DIATO", "HAPTO", "DINO"]
GROUPS = {"CHL_GC": "biota", "CHL_MODIS": "biota", "DIATO": "PFT", "HAPTO": "PFT", "DINO": "PFT", "GREEN": "PFT",
          "TSM": "física", "OCM_dias": "física", "surgencia": "física", "CM": "física", "estratificacion": "física",
          "NO3_50_150": "nutrientes", "SI_50_150": "nutrientes", "SiN_50_150": "nutrientes",
          "NINO34": "índices", "PDO": "índices", "NPGO": "índices", "PMM": "índices"}
for v in ("CHL", "DIATO"):
    for m in PHEN:
        GROUPS[f"fen_{v}_{m}"] = "fenología PFT" if v == "DIATO" else "fenología CHL"


def annual(s, kind, how="mean", min_months=9):
    """Media (o suma) anual = media de las anomalías mensuales del año + media climatológica; con los 12 meses es igual a
    la media simple, y con 1-3 meses faltantes evita el sesgo estacional. Años con < min_months meses: sin valor."""
    s = s.dropna(); s.index = pd.DatetimeIndex(pd.to_datetime(s.index))
    s = s[(s.index >= "2002-08-01") & (s.index <= f"{Y1}-12-31")]
    clim = s.groupby(s.index.month).transform("mean"); an = s - clim
    lab = np.where(s.index.month >= 8, s.index.year + 1, s.index.year) if kind == "fenologico" else s.index.year
    g = an.groupby(lab)
    out = g.mean() + s.groupby(s.index.month).mean().mean()
    if how == "sum":
        out = out * 12
    out[g.size() < min_months] = np.nan
    return out.reindex(range(Y0, Y1 + 1))


def monthly_inputs(domain_pft):
    """Series mensuales: {nombre: (serie, cómo agregar, escala log)}."""
    pdom = "mascara:d" if domain_pft == "prof" else "Polígono"
    S = {}
    for v, name in [("CHL", "CHL_GC"), ("DIATO", "DIATO"), ("HAPTO", "HAPTO"), ("DINO", "DINO"), ("GREEN", "GREEN")]:
        S[name] = (np.log10(c.pasada_series(v, pdom)), "mean")
    T1 = pd.read_csv(c.T1, index_col=0, parse_dates=True)
    S["CHL_MODIS"] = (np.log10(T1["CHL_MODIS"]), "mean")
    cov = c.covariables()
    for k in ["TSM", "OCM_dias", "surgencia", "CM", "estratificacion"]:
        S[k] = (cov[k]["Polígono"], "sum" if k == "OCM_dias" else "mean")
    P = pd.read_csv(c.DER / "A2_series_pisces.csv", parse_dates=["mes"])
    P = P[P.dominio == "Polígono"].set_index("mes")
    for k in ["NO3_50_150", "SI_50_150", "SiN_50_150"]:
        S[k] = (P[k], "mean")
    for k in ["NINO34", "PDO"]:
        S[k] = (c.load_index(k), "mean")
    S["NPGO"] = (c.load_npgo(), "mean"); S["PMM"] = (c.load_pmm(), "mean")
    return S


def build_matrix(version, kind):
    dom = "prof" if version == "mascara_prof" else "pol"
    S = monthly_inputs(dom)
    cols = {k: annual(s, kind, how) for k, (s, how) in S.items()}
    M = pd.read_csv(c.OUT / "tablas" / "A1_metricas_anuales.csv")
    fdom = "Polígono|prof" if dom == "prof" else "Polígono"
    for v in ("CHL", "DIATO"):
        g = M[(M.fuente == "GlobColour") & (M.variable == v) & (M.dominio == fdom)].set_index("anio_fen")
        for m in PHEN:
            cols[f"fen_{v}_{m}"] = g[m].reindex(range(Y0, Y1 + 1))
    X = pd.DataFrame(cols)
    keep = [k for k in X.columns if k != "GREEN"]
    if version == "con_GREEN":
        keep = list(X.columns)
    if version == "sin_PFT":
        keep = [k for k in keep if GROUPS[k] not in ("PFT", "fenología PFT")]
    X = X[keep]
    if version == "excl_2016_2018":
        X = X.drop(index=[2016, 2017, 2018])
    dropped = [k for k in X.columns if X[k].isna().any()]
    X = X.drop(columns=dropped)
    return X, dropped


def pca(Z):
    U, s, Vt = np.linalg.svd(Z.values, full_matrices=False)
    ev = s ** 2 / (len(Z) - 1)
    var = ev / ev.sum()
    scores = U * s
    load = Vt.T * np.sqrt(ev)                      # correlación variable-componente (Z estandarizada)
    # signo: PC1 positivo con la CHL de GlobColour (o con la primera variable si no está)
    ref = list(Z.columns).index("CHL_GC") if "CHL_GC" in Z.columns else 0
    for k in range(load.shape[1]):
        r = ref if k == 0 else int(np.argmax(np.abs(load[:, k])))
        if load[r, k] < 0:
            load[:, k] *= -1; scores[:, k] *= -1
    return var, pd.DataFrame(scores[:, :4], index=Z.index, columns=["PC1", "PC2", "PC3", "PC4"]), \
        pd.DataFrame(load[:, :4], index=Z.columns, columns=["PC1", "PC2", "PC3", "PC4"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(c.OUT))
    ap.add_argument("--L", type=int, default=5)
    ap.add_argument("--p", type=float, default=0.10)
    a = ap.parse_args()
    tab = Path(a.out) / "tablas"; figd = Path(a.out) / "figuras"
    versions = ["principal", "con_GREEN", "sin_PFT", "excl_2016_2018", "mascara_prof"]
    mats, var_rows, load_rows, score_rows, stars_rows, info = [], [], [], [], [], []
    regimes = {}
    for version in versions:
        for kind in ["fenologico", "calendario"]:
            X, dropped = build_matrix(version, kind)
            X.to_csv(tab / f"A3_matriz_anual_{version}_{kind}.csv", index_label="anio")
            Z = (X - X.mean()) / X.std()
            info.append({"version": version, "tipo_anio": kind, "anios": len(Z), "variables": Z.shape[1],
                         "variables_excluidas_por_faltantes": ";".join(dropped), "lista": ";".join(Z.columns)})
            m = Z.copy(); m.insert(0, "anio", Z.index); m.insert(0, "tipo_anio", kind); m.insert(0, "version", version)
            mats.append(m)
            var, sc, ld = pca(Z)
            bstick = c.broken_stick(len(var))
            for k in range(min(6, len(var))):
                var_rows.append({"version": version, "tipo_anio": kind, "componente": f"PC{k + 1}", "varianza_explicada": var[k],
                                 "acumulada": var[:k + 1].sum(), "vara_quebrada": bstick[k], "supera": var[k] > bstick[k]})
            for v in ld.index:
                load_rows.append({"version": version, "tipo_anio": kind, "variable": v, "grupo": GROUPS.get(v, ""),
                                  "carga_PC1": ld.loc[v, "PC1"], "carga_PC2": ld.loc[v, "PC2"]})
            for y in sc.index:
                score_rows.append({"version": version, "tipo_anio": kind, "anio": y, **sc.loc[y].to_dict()})
            series = {"PC1": sc["PC1"], "PC2": sc["PC2"], **{k: Z[k] for k in Z.columns}}
            for name, s in series.items():
                sh, rho, reg = c.stars(s, L=a.L, p=a.p, H=1.0, prewhiten=True, m=a.L)
                if version == "principal":
                    regimes[(kind, name)] = (s, reg, sh)
                if not sh:
                    stars_rows.append({"version": version, "tipo_anio": kind, "serie": name, "grupo": GROUPS.get(name, "componente"),
                                       "rho_IP4": rho, "anio_cambio": np.nan})
                for d in sh:
                    stars_rows.append({"version": version, "tipo_anio": kind, "serie": name, "grupo": GROUPS.get(name, "componente"),
                                       "rho_IP4": rho, "anio_cambio": d["anio"], "RSI": d["RSI"], "media_antes_DE": d["media_antes"],
                                       "media_despues_DE": d["media_despues"], "cambio_DE": d["cambio"], "p_Welch": d["p_t_Welch"]})
    pd.DataFrame(info).to_csv(tab / "A3_versiones.csv", index=False)
    Mall = pd.concat(mats, ignore_index=True); f = c.DER / "A3_matrices_estandarizadas.csv"; Mall.to_csv(f, index=False)
    r = subprocess.run(["Rscript", str(c.HERE / "03_coniss.R"), str(f), str(tab)], capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-1500:])
    if r.returncode != 0:
        raise SystemExit("03_coniss.R falló")
    V = pd.DataFrame(var_rows); V.to_csv(tab / "A3_pca_varianza.csv", index=False)
    Ld = pd.DataFrame(load_rows); Ld.to_csv(tab / "A3_pca_cargas.csv", index=False)
    Sc = pd.DataFrame(score_rows); Sc.to_csv(tab / "A3_pca_puntajes.csv", index=False)
    St = pd.DataFrame(stars_rows)
    St["provisional"] = St.anio_cambio > Y1 - (a.L - 1)
    St["q_BH"] = np.nan
    for (v, k), g in St.groupby(["version", "tipo_anio"]):
        ok = g.p_Welch.notna()
        St.loc[g.index[ok], "q_BH"] = c.bh(g.p_Welch[ok].values)
    St.to_csv(tab / "A3_stars.csv", index=False)
    # resumen de cambios por versión
    G = pd.read_csv(tab / "A3_coniss_grupos.csv")
    rows = []
    for (v, k), g in St.groupby(["version", "tipo_anio"]):
        vars_ = g[~g.serie.isin(["PC1", "PC2"])]
        nvar = vars_.serie.nunique()
        sh = vars_.dropna(subset=["anio_cambio"]); prov = sh[sh.provisional]; sh = sh[~sh.provisional]
        win = sh[sh.anio_cambio.between(2011, 2013)]
        gg = G[(G.version == v) & (G.tipo_anio == k)].sort_values("anio")
        starts = gg.anio[gg.grupo.diff().fillna(0) != 0].tolist()
        pcs = g[g.serie.isin(["PC1", "PC2"])].dropna(subset=["anio_cambio"]); pcs = pcs[~pcs.provisional]
        rows.append({"version": v, "tipo_anio": k, "n_variables": nvar,
                     "variables_con_cambio_2011_2013": win.serie.nunique(),
                     "lista_2011_2013": "; ".join(f"{s} ({int(y)}, {d:+.2f} DE)" for s, y, d in zip(win.serie, win.anio_cambio, win.cambio_DE)),
                     "variables_con_cambio_2016": "; ".join(sh[sh.anio_cambio == 2016].serie),
                     "variables_con_cambio_2018": "; ".join(sh[sh.anio_cambio == 2018].serie),
                     "cambios_PC1": "; ".join(str(int(y)) for y in pcs[pcs.serie == "PC1"].anio_cambio),
                     "cambios_PC2": "; ".join(str(int(y)) for y in pcs[pcs.serie == "PC2"].anio_cambio),
                     "CONISS_n_grupos": int(gg.n_grupos.iloc[0]) if len(gg) else np.nan,
                     "CONISS_inicio_de_grupos": "; ".join(str(int(y)) for y in starts),
                     "CONISS_k2_corte": "; ".join(str(int(y)) for y in gg.anio[gg.grupo_k2.diff().fillna(0) != 0]),
                     "CONISS_k3_cortes": "; ".join(str(int(y)) for y in gg.anio[gg.grupo_k3.diff().fillna(0) != 0]),
                     f"provisionales_{PROV0}_{Y1}": "; ".join(f"{s} ({int(y)})" for s, y in zip(prov.serie, prov.anio_cambio)),
                     "cambios_por_anio": "; ".join(f"{int(y)}:{n}" for y, n in sh.groupby("anio_cambio").serie.nunique().items())})
    R = pd.DataFrame(rows); R.to_csv(tab / "A3_resumen_cambios.csv", index=False)
    print(R.to_string(index=False))
    print(V[V.componente.isin(["PC1", "PC2"])].round(3).to_string(index=False))
    fig_biplot(Sc, Ld, V, figd)
    fig_stars(St, regimes, figd)


# ------------------------------------------------------------------ figuras
def fig_biplot(Sc, Ld, V, out):
    plt = c.style()
    gcol = {"biota": c.INK, "PFT": "#1baf7a", "fenología PFT": "#7fcfb0", "fenología CHL": "#9c9a94", "física": "#eb6834",
            "nutrientes": "#2a78d6", "índices": "#a3341b"}
    fig, axes = plt.subplots(1, 2, figsize=(174 * c.MM, 100 * c.MM))
    for ax, kind, tg in zip(axes, ["fenologico", "calendario"], "ab"):
        s = Sc[(Sc.version == "principal") & (Sc.tipo_anio == kind)]
        ld = Ld[(Ld.version == "principal") & (Ld.tipo_anio == kind)]
        v = V[(V.version == "principal") & (V.tipo_anio == kind)].set_index("componente").varianza_explicada
        # escala de las flechas: la carga máxima por eje ocupa el 90 % del rango de los puntajes en ese eje
        kx = 0.9 * np.abs(s.PC1).max() / np.abs(ld.carga_PC1).max(); ky = 0.9 * np.abs(s.PC2).max() / np.abs(ld.carga_PC2).max()
        k = min(kx, ky)
        xs, ys = [], []
        for _, r in ld.iterrows():
            col = gcol.get(r.grupo, c.INK2); x, y = r.carga_PC1 * k, r.carga_PC2 * k
            ax.annotate("", xy=(x, y), xytext=(0, 0), arrowprops=dict(arrowstyle="-|>", color=col, lw=0.6, alpha=0.85, mutation_scale=5))
            ax.text(x * 1.08, y * 1.08, r.variable.replace("fen_", ""), fontsize=4.6, color=col, ha="center", va="center")
            xs.append(x * 1.2); ys.append(y * 1.2)
        for _, r in s.iterrows():
            col = "#2a78d6" if r.anio <= 2011 else ("#eb6834" if r.anio >= 2013 else c.INK2)
            ax.scatter(r.PC1, r.PC2, s=10, color=col, zorder=3, edgecolor="white", lw=0.3)
            ax.text(r.PC1, r.PC2 + 0.22, str(int(r.anio))[2:], fontsize=5, color=col, ha="center", zorder=4)
        xs += list(s.PC1); ys += list(s.PC2)
        ax.set_xlim(min(xs) - 0.6, max(xs) + 0.6); ax.set_ylim(min(ys) - 0.6, max(ys) + 0.6)
        ax.axhline(0, color=c.GRID, lw=0.5); ax.axvline(0, color=c.GRID, lw=0.5)
        ax.set_xlabel(f"PC1 ({100 * v['PC1']:.0f} %)"); ax.set_ylabel(f"PC2 ({100 * v['PC2']:.0f} %)")
        ax.set_title("Año fenológico (ago-jul)" if kind == "fenologico" else "Año calendario", fontsize=7.5)
        c.letter(ax, tg, x=-0.1)
    hs = [plt.Line2D([], [], color=col, lw=1.2, label=g) for g, col in gcol.items()]
    hs += [plt.Line2D([], [], color="#2a78d6", marker="o", lw=0, ms=3, label="2003-2011"),
           plt.Line2D([], [], color="#eb6834", marker="o", lw=0, ms=3, label=f"2013-{Y1}")]
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.2)
    fig.legend(handles=hs, loc="lower center", ncol=5, frameon=False, fontsize=6, bbox_to_anchor=(0.5, 0.0))
    fig.text(0.5, -0.02, "Flechas: cargas (correlación variable-componente), reescaladas; puntos: años (2012 en gris).",
             ha="center", fontsize=6, color=c.INK2)
    save_png(fig, out, "A3_pca_biplot")


def fig_stars(St, regimes, out):
    plt = c.style()
    kind = "fenologico"
    S = St[(St.version == "principal") & (St.tipo_anio == kind)]
    names = [n for n in S.serie.unique() if n not in ("PC1", "PC2")]
    order = sorted(names, key=lambda n: (list(dict.fromkeys(c_ for c_ in ["biota", "PFT", "fenología CHL", "fenología PFT", "física",
                                                                                  "nutrientes", "índices"])).index(GROUPS.get(n, "biota")), n))
    fig = plt.figure(figsize=(174 * c.MM, 200 * c.MM))
    gs = fig.add_gridspec(3, 1, height_ratios=[1, 1, 3.4], hspace=0.35)
    for i, pc in enumerate(["PC1", "PC2"]):
        ax = fig.add_subplot(gs[i])
        s, reg, sh = regimes[(kind, pc)]
        ax.plot(s.index, s.values, color=c.INK2, marker="o", ms=2.5, lw=0.8)
        ax.step(reg.index, reg.values, where="mid", color="#a3341b", lw=1.4)
        for d in sh:
            prov = d["anio"] > Y1 - 4                 # últimos L - 1 años: provisional
            ax.text(d["anio"], ax.get_ylim()[1], f"{d['anio']} (RSI {d['RSI']:.2f}{', provisional' if prov else ''})", fontsize=5.8,
                    color=c.INK2 if prov else "#a3341b", ha="right" if prov else "center", va="bottom")
        ax.axvline(2012.5, color="#a3341b", lw=0.6, ls="--"); ax.axvspan(2015.5, 2018.5, color=c.GRID, alpha=0.5, lw=0)
        ax.axvspan(PROV0 - 0.5, Y1 + 0.5, color=c.GRID, alpha=0.25, lw=0)
        ax.set_ylabel(f"{pc} (puntaje)"); ax.grid(axis="y", color=c.GRID, lw=0.4); c.letter(ax, "ab"[i], x=-0.07)
        ax.set_xlim(2002.5, Y1 + 0.5); ax.set_xticks(range(2003, Y1 + 1, 2))
    ax = fig.add_subplot(gs[2])
    years = np.arange(2003, Y1 + 1)
    H = np.zeros((len(order), len(years)))
    for i, n in enumerate(order):
        for _, r in S[(S.serie == n) & S.anio_cambio.notna() & ~S.provisional].iterrows():
            H[i, int(r.anio_cambio) - 2003] = np.sign(r.cambio_DE) * min(abs(r.cambio_DE), 2.5)
    im = ax.imshow(H, aspect="auto", cmap="RdBu_r", vmin=-2.5, vmax=2.5, extent=(2002.5, Y1 + 0.5, len(order) - 0.5, -0.5),
                   interpolation="nearest")
    ax.set_yticks(range(len(order))); ax.set_yticklabels([n.replace("fen_", "fen. ") for n in order], fontsize=5.6)
    ax.set_xticks(years[::2]); ax.axvline(2012.5, color=c.INK, lw=0.6, ls="--")
    for i, n in enumerate(order):
        for _, r in S[(S.serie == n) & S.anio_cambio.notna() & S.provisional].iterrows():
            ax.text(r.anio_cambio, i, "○", ha="center", va="center", fontsize=5, color=c.INK2)
    ax.axvspan(PROV0 - 0.5, Y1 + 0.5, color=c.GRID, alpha=0.25, lw=0)
    for x0 in (2015.5, 2018.5):
        ax.axvline(x0, color=c.INK2, lw=0.4, ls=":")
    ax.set_xlabel("Año fenológico (primer año del régimen nuevo); ○ = cambio provisional en los últimos 4 años (sombreado)")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01); cb.set_label("cambio de media (DE)", fontsize=6)
    c.letter(ax, "c", x=-0.12)
    ax.set_title(f"STARS (L = 5 años, p = 0.10, Huber H = 1, preblanqueo IP4) por variable", fontsize=7, loc="left", color=c.INK2)
    save_png(fig, out, "A3_stars_resultados")


def save_png(fig, out, name):
    import matplotlib.pyplot as plt
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig); print("figura", out / f"{name}.png")


if __name__ == "__main__":
    main()

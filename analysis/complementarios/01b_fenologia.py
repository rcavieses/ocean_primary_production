#!/usr/bin/env python3
"""
Análisis 1, pasos 2-5: fenología del florecimiento de invierno-primavera (CHL y DIATO; GlobColour y MODIS-Aqua).

Entrada: compuestos de 8 días de 01a_compuestos_8d.py (GlobColour) y de 01c_compuestos_modis.py (MODIS, opcional).
  - Compuestos con cobertura < 20 % = faltantes.
  - Año fenológico de agosto a julio, con la etiqueta del año del florecimiento (2013 = agosto de 2012 a julio de 2013).
    Cada año fenológico tiene 46 compuestos; un compuesto pertenece al año por su fecha de inicio.
  - Solo para las métricas: huecos de 1-2 compuestos rellenados por interpolación lineal (los huecos más largos
    quedan sin rellenar) y media móvil centrada de 3 compuestos. Un año con algún compuesto faltante tras el relleno
    no se usa.
Métricas por año (día del año fenológico = días desde el 1 de agosto, al centro del compuesto):
  inicio        primer compuesto > mediana anual x 1.05 (Siegel et al., 2002)
  fin           último compuesto > mediana anual x 1.05
  duracion      fin - inicio + 8 días;  dias_sobre_umbral = suma de los días de los compuestos sobre el umbral
  pico_dia, pico_mag   fecha y magnitud del máximo (mg m-3)
  biomasa_integrada    suma de valor x días entre inicio y fin (mg m-3 d)
  t15, t50, t85        día en que la suma acumulada del año fenológico alcanza 15, 50 y 85 % (interpolación lineal)
Estadística por métrica, variable y dominio, 2003-FIN (FIN = año final de comun.py; 2025 = agosto 2024-julio 2025):
  Mann-Kendall modificado (Hamed y Rao, 1998) con pendiente de Sen (días o unidades por año) e IC95 % (Gilbert, 1987);
  diferencia 2013-FIN menos 2003-2011 con p por permutación de años completos (10,000) e IC95 % por bootstrap de años;
  Pettitt (año del cambio). BH (q < 0.05) por versión y prueba, sobre todas las métricas x variables x dominios.
Versiones: principal (polígono y 5 bandas); sens_excl_2016_2018 (sin los años fenológicos 2016-2018, que contienen
junio de 2016 a mayo de 2018); sens_mascara_prof (profundidad >= 50 m y >= 10 km de la costa); MODIS (solo CHL).

Uso:  python3 01b_fenologia.py
Salidas: salidas/tablas/A1_*.csv, salidas/figuras/A1_*.png; series intermedias en <COMP>/derivados/.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import comun as c

METRICS = ["inicio", "pico_dia", "fin", "duracion", "dias_sobre_umbral", "pico_mag", "biomasa_integrada", "t15", "t50", "t85"]
UNITS = {"inicio": "día", "pico_dia": "día", "fin": "día", "duracion": "días", "dias_sobre_umbral": "días", "pico_mag": "mg m-3",
         "biomasa_integrada": "mg m-3 d", "t15": "día", "t50": "día", "t85": "día"}
YEARS = (2003, c.FIN)
EXCL_YEARS = [2016, 2017, 2018]
DOMS = ["Polígono"] + list(c.REGIONS)
MIN_COV = 0.20


def fill_short_gaps(s, max_gap=2):
    s = s.copy(); isn = s.isna().values
    filled = s.interpolate(method="linear", limit_area="inside")
    run = np.zeros(len(s), int); k = 0
    while k < len(s):
        if isn[k]:
            j = k
            while j < len(s) and isn[j]:
                j += 1
            run[k:j] = j - k; k = j
        else:
            k += 1
    keep = isn & (run <= max_gap)
    s[keep] = filled[keep]
    return s


def phen_year(t):
    t = pd.DatetimeIndex(t)
    return np.where(t.month >= 8, t.year + 1, t.year)


def prepare(df):
    """df: filas de un (variable, dominio). Devuelve DataFrame por compuesto con valor original, válido, relleno y suavizado."""
    s = df.set_index("inicio").sort_index()
    v = s["media"].where(s["cobertura"] >= MIN_COV)
    f = fill_short_gaps(v)
    sm = f.rolling(3, center=True, min_periods=3).mean()
    out = pd.DataFrame({"valor": s["media"], "cobertura": s["cobertura"], "valido": v.notna(), "relleno": f, "suavizado": sm,
                        "dias": s["dias"]})
    out["anio_fen"] = phen_year(out.index)
    center = out.index + pd.to_timedelta((out["dias"] - 1) / 2, unit="D")
    aug1 = pd.to_datetime((out["anio_fen"] - 1).astype(str) + "-08-01")
    out["dia_fen"] = ((center - aug1.values) / pd.Timedelta(days=1)).values.astype(float)
    return out


def metrics_year(g):
    v = g["suavizado"].values; d = g["dia_fen"].values; w = g["dias"].values.astype(float)
    if len(v) != 46 or np.isnan(v).any():
        return None
    thr = np.median(v) * 1.05
    ab = np.where(v > thr)[0]
    i0, i1 = ab[0], ab[-1]; k = int(np.argmax(v))
    cs = np.cumsum(v * w); cs = cs / cs[-1]
    ends = d + w / 2; xs = np.r_[d[0] - w[0] / 2, ends]; ys = np.r_[0.0, cs]
    t = {f"t{p}": float(np.interp(p / 100, ys, xs)) for p in (15, 50, 85)}
    return {"umbral": thr, "mediana": np.median(v), "inicio": d[i0], "fin": d[i1], "duracion": d[i1] - d[i0] + 8,
            "dias_sobre_umbral": float(w[ab].sum()), "pico_dia": d[k], "pico_mag": v[k],
            "biomasa_integrada": float((v[i0:i1 + 1] * w[i0:i1 + 1]).sum()), **t, "media_anual": float(np.mean(g["relleno"]))}


def all_metrics(C, fuente):
    rows, series = [], []
    for (var, dom), df in C.groupby(["variable", "dominio"]):
        P = prepare(df)
        P["variable"] = var; P["dominio"] = dom; P["fuente"] = fuente
        series.append(P.reset_index())
        for y, g in P.groupby("anio_fen"):
            if not (YEARS[0] <= y <= YEARS[1]):
                continue
            m = metrics_year(g)
            rows.append({"fuente": fuente, "variable": var, "dominio": dom, "anio_fen": int(y),
                         "compuestos_validos": int(g["valido"].sum()), "compuestos_faltantes_tras_relleno": int(g["suavizado"].isna().sum()),
                         **(m or {k: np.nan for k in METRICS})})
    return pd.DataFrame(rows), pd.concat(series, ignore_index=True)


def stats_table(M, version, doms, years_excl=()):
    rows = []
    for (fuente, var, dom), g in M[M.dominio.isin(doms)].groupby(["fuente", "variable", "dominio"]):
        g = g[~g.anio_fen.isin(years_excl)].set_index("anio_fen")
        for met in METRICS:
            x = g[met].astype(float)
            mk = c.mk_hamed_rao(x.index, x.values)
            pt = c.pettitt_years(x)
            pm = c.perm_years(x)
            rows.append({"version": version, "fuente": fuente, "variable": var, "dominio": dom.split("|")[0], "metrica": met,
                         "unidad": UNITS[met], "n_anios": int(x.notna().sum()), "media": float(x.mean()), **mk, **pt, **pm})
    T = pd.DataFrame(rows)
    for p, q in [("p_MK_HR", "q_MK_HR"), ("pettitt_p", "q_pettitt"), ("p_perm", "q_perm")]:
        T[q] = c.bh(T[p].values)
    return T


def modis_agreement(M):
    gc = M[(M.fuente == "GlobColour") & (M.variable == "CHL")]; mo = M[(M.fuente == "MODIS") & (M.variable == "CHL")]
    rows = []
    for dom in DOMS:
        a = gc[gc.dominio == dom].set_index("anio_fen"); b = mo[mo.dominio == dom].set_index("anio_fen")
        for met in METRICS:
            j = pd.concat([a[met].rename("gc"), b[met].rename("mo")], axis=1).dropna()
            if len(j) < 5:
                continue
            r = c.corr_neff(j["gc"], j["mo"])
            d = (j["mo"] - j["gc"])
            lo, hi = c.boot_years_ci(lambda ys: d.loc[ys].mean(), {y: None for y in d.index})
            rows.append({"dominio": dom, "metrica": met, "n_anios": len(j), "r": r["r"], "n_eff": r["n_eff"], "p": r["p"],
                         "dif_media_MODIS_menos_GC": float(d.mean()), "IC95_inf": lo, "IC95_sup": hi,
                         "dif_absoluta_media": float(d.abs().mean())})
    T = pd.DataFrame(rows)
    if len(T):
        T["q"] = c.bh(T.p.values)
    return T


# ------------------------------------------------------------------ figuras
def fig_cycles(S, M, out):
    plt = c.style()
    S = S[(S.fuente == "GlobColour") & S.dominio.isin(DOMS)]
    fig, axes = plt.subplots(len(DOMS), 2, figsize=(174 * c.MM, 230 * c.MM), sharex=True)
    per = [(c.PERIOD_A, "#2a78d6", "2003-2011"), (c.PERIOD_B, "#eb6834", f"2013-{c.FIN}")]
    ticks = [0, 31, 61, 92, 122, 153, 184, 212, 243, 273, 304, 334]
    labs = ["ago", "sep", "oct", "nov", "dic", "ene", "feb", "mar", "abr", "may", "jun", "jul"]
    for i, dom in enumerate(DOMS):
        for j, var in enumerate(["CHL", "DIATO"]):
            ax = axes[i, j]
            g = S[(S.variable == var) & (S.dominio == dom)]
            for (a, b), col, lab in per:
                h = g[(g.anio_fen >= a) & (g.anio_fen <= b)]
                piv = h.pivot_table(index="dia_fen", columns="anio_fen", values="suavizado")
                piv = piv.groupby((piv.index // 8) * 8).mean()
                mu, lo, hi = piv.mean(1), piv.quantile(.25, axis=1), piv.quantile(.75, axis=1)
                ax.fill_between(mu.index, lo, hi, color=col, alpha=0.18, lw=0)
                ax.plot(mu.index, mu, color=col, lw=1.1, label=lab)
                mm = M[(M.fuente == "GlobColour") & (M.variable == var) & (M.dominio == dom) & M.anio_fen.between(a, b)]
                for met, mk in [("inicio", "|"), ("pico_dia", "v"), ("fin", "|")]:
                    ax.plot(mm[met].mean(), mu.max() * 1.08 if met == "pico_dia" else lo.min(), marker=mk, color=col, ms=5, mew=1.2)
            ax.set_yscale("log"); ax.grid(axis="y", color=c.GRID, lw=0.4)
            if i == 0:
                ax.set_title(f"{'Clorofila total (CHL)' if var == 'CHL' else 'Diatomeas (DIATO)'}, mg m$^{{-3}}$", fontsize=7.5)
            if j == 0:
                ax.set_ylabel("Golfo completo" if dom == "Polígono" else dom, fontsize=7)
            c.letter(ax, "abcdefghijkl"[2 * i + j], x=-0.12)
    for ax in axes[-1]:
        ax.set_xticks(ticks); ax.set_xticklabels(labs)
    axes[0, 0].legend(frameon=False, loc="upper right", fontsize=6.5)
    fig.text(0.5, 0.005, "Año fenológico (agosto a julio). Línea: media de los años del periodo; banda: intercuartil; marcas: inicio, pico y fin medios",
             ha="center", fontsize=6.5, color=c.INK2)
    fig.tight_layout(rect=(0, 0.015, 1, 1), h_pad=0.3)
    save_png(fig, out, "A1_fenologia_ciclo_por_region")


def fig_metrics(M, T, out):
    plt = c.style()
    mets = ["inicio", "pico_dia", "fin", "duracion", "t50", "pico_mag"]
    cols = {"Polígono": c.INK, "Alto Golfo": "#eb6834", "Grandes Islas": "#a3341b", "Golfo central": "#2a78d6",
            "Golfo sur": "#1baf7a", "Entrada": "#eda100"}
    fig, axes = plt.subplots(len(mets), 2, figsize=(174 * c.MM, 215 * c.MM), sharex=True)
    G = M[M.fuente == "GlobColour"]
    for j, var in enumerate(["CHL", "DIATO"]):
        for i, met in enumerate(mets):
            ax = axes[i, j]
            for dom in DOMS:
                g = G[(G.variable == var) & (G.dominio == dom)].set_index("anio_fen")[met]
                ax.plot(g.index, g.values, color=cols[dom], lw=1.4 if dom == "Polígono" else 0.8, marker="o", ms=1.8,
                        label="Golfo completo" if dom == "Polígono" else dom)
                if dom == "Polígono":
                    t = T[(T.version == "principal") & (T.fuente == "GlobColour") & (T.variable == var) & (T.dominio == dom) & (T.metrica == met)]
                    if len(t):
                        t = t.iloc[0]
                        ax.text(0.99, 0.97, f"Sen {t.sen:+.2f}/año, q={t.q_MK_HR:.2f}; Δ {t.dif:+.1f}, q={t.q_perm:.2f}",
                                transform=ax.transAxes, ha="right", va="top", fontsize=5.8, color=c.INK2)
            ax.axvline(2012.5, color="#a3341b", lw=0.7, ls="--"); ax.axvspan(2015.5, 2018.5, color=c.GRID, alpha=0.5, lw=0)
            if met == "pico_mag":
                ax.set_yscale("log")
            ax.set_ylabel(f"{met.replace('_', ' ')} ({UNITS[met]})", fontsize=6.5); ax.grid(axis="y", color=c.GRID, lw=0.4)
            if i == 0:
                ax.set_title("CHL" if var == "CHL" else "DIATO", fontsize=8)
            c.letter(ax, "abcdefghijkl"[2 * i + j], x=-0.14)
    axes[0, 0].legend(frameon=False, ncol=3, fontsize=5.8, loc="lower left", bbox_to_anchor=(0, 1.08))
    axes[-1, 0].set_xlabel("Año fenológico (año del florecimiento)"); axes[-1, 1].set_xlabel("Año fenológico (año del florecimiento)")
    fig.text(0.5, 0.003, "Días contados desde el 1 de agosto. Línea discontinua: quiebre de noviembre de 2012; banda gris: años fenológicos 2016-2018.",
             ha="center", fontsize=6.2, color=c.INK2)
    fig.tight_layout(rect=(0, 0.012, 1, 1), h_pad=0.3)
    save_png(fig, out, "A1_fenologia_metricas_anuales")


def fig_modis(M, out):
    plt = c.style()
    mets = ["inicio", "pico_dia", "fin", "t50"]
    fig, axes = plt.subplots(1, len(mets), figsize=(174 * c.MM, 50 * c.MM))
    for ax, met in zip(axes, mets):
        a = M[(M.fuente == "GlobColour") & (M.variable == "CHL") & (M.dominio == "Polígono")].set_index("anio_fen")[met]
        b = M[(M.fuente == "MODIS") & (M.variable == "CHL") & (M.dominio == "Polígono")].set_index("anio_fen")[met]
        ax.plot(a.index, a, color=c.INK, marker="o", ms=2, lw=1, label="GlobColour")
        ax.plot(b.index, b, color="#2a78d6", marker="s", ms=2, lw=1, label="MODIS-Aqua")
        ax.axvline(2012.5, color="#a3341b", lw=0.7, ls="--"); ax.set_title(met.replace("_", " "), fontsize=7.5)
        ax.grid(axis="y", color=c.GRID, lw=0.4)
    axes[0].set_ylabel("días desde el 1 de agosto"); axes[0].legend(frameon=False, fontsize=6)
    fig.tight_layout()
    save_png(fig, out, "A1_fenologia_CHL_GlobColour_vs_MODIS")


def save_png(fig, out, name):
    import matplotlib.pyplot as plt
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)
    print("figura", out / f"{name}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gc", default=str(c.DER / "compuestos_8d_globcolour.csv"))
    ap.add_argument("--modis", default=str(c.DER / "compuestos_8d_modis.csv"))
    ap.add_argument("--out", default=str(c.OUT))
    a = ap.parse_args()
    tab = Path(a.out) / "tablas"; figd = Path(a.out) / "figuras"; tab.mkdir(parents=True, exist_ok=True)
    C = pd.read_csv(a.gc, parse_dates=["inicio"])
    M, S = all_metrics(C, "GlobColour")
    if Path(a.modis).exists():
        Cm = pd.read_csv(a.modis, parse_dates=["inicio"])
        Mm, Sm = all_metrics(Cm, "MODIS")
        M = pd.concat([M, Mm], ignore_index=True); S = pd.concat([S, Sm], ignore_index=True)
    else:
        print("AVISO: no hay compuestos de MODIS; se omite el paso 5")
    S.to_csv(c.DER / "A1_series_8d_procesadas.csv", index=False)
    M.to_csv(tab / "A1_metricas_anuales.csv", index=False)
    # años no utilizables
    bad = M[M.inicio.isna()].groupby(["fuente", "variable", "dominio"]).anio_fen.apply(list)
    print("años fenológicos sin métricas (faltantes tras el relleno):", bad.to_dict() if len(bad) else "ninguno")
    # cobertura de los compuestos
    cov = C[C.inicio >= "2002-08-01"].groupby(["variable", "dominio"]).cobertura.agg(
        media="mean", minimo="min", p05=lambda x: x.quantile(.05), compuestos="size",
        faltantes_lt20=lambda x: int((x < MIN_COV).sum())).reset_index()
    cov.to_csv(tab / "A1_cobertura_compuestos.csv", index=False)
    T = pd.concat([
        stats_table(M[M.fuente == "GlobColour"], "principal", DOMS),
        stats_table(M[M.fuente == "GlobColour"], "sens_excl_2016_2018", DOMS, EXCL_YEARS),
        stats_table(M[M.fuente == "GlobColour"], "sens_mascara_prof", [f"{d}|prof" for d in DOMS]),
    ] + ([stats_table(M[M.fuente == "MODIS"], "MODIS", DOMS)] if (M.fuente == "MODIS").any() else []), ignore_index=True)
    T.to_csv(tab / "A1_estadisticos_fenologia.csv", index=False)
    if (M.fuente == "MODIS").any():
        A = modis_agreement(M); A.to_csv(tab / "A1_concordancia_GlobColour_MODIS.csv", index=False)
        fig_modis(M, figd)
        print(A[A.dominio == "Polígono"].round(3).to_string(index=False))
    fig_cycles(S, M, figd); fig_metrics(M, T, figd)
    show = T[(T.dominio == "Polígono")][["version", "fuente", "variable", "metrica", "media", "sen", "sen_IC95_inf", "sen_IC95_sup",
                                         "q_MK_HR", "dif", "IC95_inf", "IC95_sup", "p_perm", "q_perm", "pettitt_anio", "q_pettitt"]]
    print(show.round(3).to_string(index=False))
    sig = T[(T.q_MK_HR < 0.05) | (T.q_perm < 0.05) | (T.q_pettitt < 0.05)]
    print("\nResultados con q < 0.05:\n", sig[["version", "fuente", "variable", "dominio", "metrica", "sen", "q_MK_HR", "dif", "q_perm",
                                               "pettitt_anio", "q_pettitt"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Comparación de los números clave con año final 2024 (salidas_fin2024/, OPP_FIN=2024; idéntico al commit 15203fd) y 2025
(salidas/, OPP_FIN=2025). Requiere haber corrido 01b, 02 y 03 con ambos valores de OPP_FIN.

Uso:  python3 04_comparacion_fin.py
Salida: salidas/tablas/C_comparacion_fin2024_fin2025.csv
"""
import pandas as pd

import comun as c

D = {2024: c.HERE / "salidas_fin2024" / "tablas", 2025: c.HERE / "salidas" / "tablas"}


def rows_for(fin):
    t = D[fin]; out = []
    add = lambda analisis, clave, est, ic_inf=None, ic_sup=None, q=None, nota="": out.append(
        {"analisis": analisis, "clave": clave, "fin": fin, "estimador": est, "IC95_inf": ic_inf, "IC95_sup": ic_sup, "q": q, "nota": nota})
    A1 = pd.read_csv(t / "A1_estadisticos_fenologia.csv")
    for ver in ["principal", "sens_excl_2016_2018", "sens_mascara_prof"]:
        for var, met in [("DIATO", "pico_mag"), ("DIATO", "biomasa_integrada"), ("CHL", "inicio"), ("DIATO", "inicio"), ("DIATO", "pico_dia")]:
            r = A1[(A1.version == ver) & (A1.dominio == "Polígono") & (A1.variable == var) & (A1.metrica == met)].iloc[0]
            add("A1", f"{ver}|{var}|{met}|dif_periodos", r.dif, r.IC95_inf, r.IC95_sup, r.q_perm, f"Pettitt {int(r.pettitt_anio)} q={r.q_pettitt:.3f}")
            add("A1", f"{ver}|{var}|{met}|sen", r.sen, r.sen_IC95_inf, r.sen_IC95_sup, r.q_MK_HR)
    A2 = pd.read_csv(t / "A2_pruebas_nutrientes.csv")
    for dom in ["Polígono", "Polígono|prof"]:
        for v in ["NO3_50_150", "SiN_50_150", "nitraclina", "NO3_0_50"]:
            r = A2[(A2.dominio == dom) & (A2.variable == v)].iloc[0]
            add("A2", f"{dom}|{v}|escalon_nov2012", r.escalon_nov2012_delta, r.escalon_IC95_inf, r.escalon_IC95_sup, r.q_escalon_perm,
                f"Pettitt {r.pettitt_fecha}")
    R = pd.read_csv(t / "A2_regresion_multiple.csv")
    for ver, dom in [("principal", "Polígono"), ("sens_excl_2016_2018", "Polígono"), ("sens_mascara_prof", "Polígono|prof")]:
        g = R[(R.version == ver) & (R.dominio == dom)]
        r = g[g.predictor == "NO3_50_150"].iloc[0]
        add("A2", f"{ver}|regresion|coef_NO3_50_150", r.coef_por_DE, r.IC95_inf, r.IC95_sup, r.q_BH)
        add("A2", f"{ver}|regresion|R2", r.R2, nota=f"solo TSM {r.R2_solo_TSM_misma_muestra:.3f}; n={int(r.n)}")
    G = pd.read_csv(t / "A2_gam_resumen.csv"); S = pd.read_csv(t / "A2_gam_suavizadores.csv")
    for ver, dom in [("principal", "Polígono"), ("sens_excl_2016_2018", "Polígono"), ("sens_mascara_prof", "Polígono|prof")]:
        g = G[(G.version == ver) & (G.dominio == dom)].iloc[0]
        add("A2", f"{ver}|GAM|devianza_explicada", g.devianza_explicada, nota=f"solo TSM {g.devianza_explicada_solo_TSM:.3f}")
        s = S[(S.version == ver) & (S.dominio == dom) & (S.termino == "s(NO3_50_150)")].iloc[0]
        add("A2", f"{ver}|GAM|s(NO3_50_150)_p_gamm_AR1", s.p_gamm_AR1, nota=f"p sin AR1 {s.p:.4f}")
    A3 = pd.read_csv(t / "A3_resumen_cambios.csv")
    for _, r in A3[A3.version.isin(["principal", "sin_PFT"])].iterrows():
        add("A3", f"{r.version}|{r.tipo_anio}|variables_con_cambio_2011_2013", r.variables_con_cambio_2011_2013,
            nota=f"de {r.n_variables}: {r.lista_2011_2013}")
        add("A3", f"{r.version}|{r.tipo_anio}|cambios_PC1", None, nota=str(r.cambios_PC1))
        add("A3", f"{r.version}|{r.tipo_anio}|CONISS_n_grupos", r.CONISS_n_grupos)
    V = pd.read_csv(t / "A3_pca_varianza.csv")
    for _, r in V[(V.version == "principal") & V.componente.isin(["PC1", "PC2"])].iterrows():
        add("A3", f"principal|{r.tipo_anio}|varianza_{r.componente}", r.varianza_explicada)
    return pd.DataFrame(out)


def main():
    a, b = rows_for(2024), rows_for(2025)
    m = a.drop(columns="fin").merge(b.drop(columns="fin"), on=["analisis", "clave"], suffixes=("_fin2024", "_fin2025"), how="outer")
    f = c.HERE / "salidas" / "tablas" / "C_comparacion_fin2024_fin2025.csv"
    m.to_csv(f, index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70)
    print(m.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

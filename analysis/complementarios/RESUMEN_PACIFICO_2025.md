# Análisis 2c: Nutrientes PISCES y grupos de fitoplancton en el Pacífico costero (2000–2025) y comparación con el Golfo de California

Extensión hasta diciembre de 2025 del dominio **Pacífico costero** (franja ≤ 100 km al oeste de Baja California, 23.0–30.0° N; 6,100 píxeles de 4 km) y evaluación completa del efecto de nutrientes PISCES (`NO₃`, `Si`, `Si:N`, `nitraclina`) sobre los 6 grupos de fitoplancton y 6 métricas de composición relativa, con el mismo marco metodológico que el Análisis 2 y 2b del Golfo de California.

**Scripts:** `analysis/complementarios/02c_preparar_pacifico_2025.py` y `02c_nutrientes_pacifico_2025.py` (reutilizando `02b_gam_grupos_pft.R`).  
**Insumos descargados (100 % de cobertura del recuadro `117.5°–109.5° O`, `22.5°–30.5° N`, 2000–2025):**
- PFT satelital mensual extendido a 2025: `data/processed/pft_monthly_statistics_pacifico_costero_2000_2025.nc` (312 meses, cobertura 2025: 6,098/6,100 píxeles = 99.97 %).
- PISCES (`cmems_mod_glo_bgc_my_0.25deg_P1M-m`, versión `202406`, 0–200 m, sin asimilación biogeoquímica): **171 celdas 1/4°** (**118** con dato a 147.4 m).
- GLORYS12 (`cmems_mod_glo_phy_my_0.083deg_P1M-m`, versión `202311`, `mlotst`): **1,552 celdas 1/12°**.
- OSTIA TSM mensual (`data/processed/sst_monthly_pft_grid_2000_2025.nc`, 4 km).

---

## 1. Hallazgo clave de validación: PISCES SÍ valida en el Pacífico costero

A diferencia del Golfo de California (donde la resolución de 1/4° fallaba la validación), en el Pacífico costero abierto el mismo reanálisis PISCES (`202406`) **reproduce fielmente la clorofila observada por GlobColour (2002-07 a 2025-12, `n = 282` meses)**:

| Métrica de validación (`chl_sup` PISCES vs GlobColour) | Golfo de California (`A2`) | Pacífico costero (`A2c`) |
|---|---:|---:|
| Correlación ciclo estacional (`r`) | −0.53 (invertido) | **+0.974** (máx. mes 5 vs 6) |
| Correlación mensual `log₁₀` (`r`, `p`) | negativo / no válido | **+0.851** (`p < 0.001`) |
| Correlación anomalías (`r`, `n_eff`, `p`) | +0.06 (no sig.) | **+0.702** (`n_eff = 34.1`, `p < 0.001`) |
| Razón media PISCES / GlobColour | 0.15 (6× menor) | **0.44** (0.47 vs 0.94 mg m⁻³) |
| Escalón 2012 en `chl_sup` de PISCES | No (Pettitt 2019-04) | **Sí** (Pettitt **2012-09**, `q_escalon = 0.034`) |

Esto confirma que la falla de PISCES dentro del Golfo responde a limitaciones de resolución espacial (1/4°) en una cuenca semicerrada con islas y umbrales, mientras que sobre el margen abierto del Pacífico el modelo capta con alta fidelidad la dinámica estacional, interanual y el quiebre de 2012.

---

## 2. Cambio en nutrientes PISCES en el Pacífico costero (2003–2011 vs 2013–2025)

| Variable (Pacífico costero) | 2003–2011 | 2013–2025 | Escalón nov-2012 (`q_perm`) | Δ periodos (`q_dif`) | Pettitt |
|---|---:|---:|---:|---:|---|
| `NO₃ 50–150 m` (µmol L⁻¹) | 10.44 | 7.98 | **−2.36 (0.018)** | **−2.46 (0.007)** | 2009-09 |
| `NO₃ 0–50 m` (µmol L⁻¹) | 2.09 | 1.29 | **−0.76 (0.018)** | **−0.80 (0.037)** | 2012-09 |
| `Si 50–150 m` (µmol L⁻¹) | 14.94 | 12.55 | **−2.26 (0.034)** | −2.39 (0.057) | 2012-06 |
| `PO₄ 50–150 m` (µmol L⁻¹) | 1.86 | 1.69 | **−0.16 (0.018)** | **−0.17 (0.007)** | 2014-01 |
| `Si:N 50–150 m` | 1.44 | 1.58 | **+0.14 (0.018)** | **+0.14 (0.037)** | 2010-11 |
| `Nitraclina` (m) | 35.6 | 47.1 | **+11.1 (0.020)** | +11.5 (0.051) | 2012-09 |
| `chl_sup` (`log₁₀`) | −0.363 | −0.532 | **−0.158 (0.034)** | −0.169 (0.057) | 2012-09 |
| `nppv_0_100` (`log₁₀`) | 2.755 | 2.649 | **−0.101 (0.020)** | −0.106 (0.057) | 2012-09 |

- La caída de `NO₃ 50–150 m` (−2.36 µmol L⁻¹) y el hundimiento de la nitraclina (+11.1 m, con pico >75 m en 2014–2016) son aproximadamente el **doble** de los estimados en el Golfo (−0.89 µmol L⁻¹ y +5.9 m).
- A diferencia del Golfo (donde `Si` no cambiaba), en el Pacífico **caen simultáneamente `NO₃`, `Si` y `PO₄`**, por lo que `Si:N` apenas sube (+0.14 vs +0.97 en el Golfo). Hacia 2021–2025 se observa una recuperación parcial de `NO₃`, `Si` y nitraclina hacia niveles previos a 2012.

---

## 3. Efecto de nutrientes sobre los grupos de fitoplancton (Pacífico costero, 2002–2025)

| Familia | Respuesta | R² TSM+CM | R² completo | ΔR² nut. | Dev. GAM | Coef. NO₃ (q_NW) | Coef. Si:N (q_NW) | φ AR(1) | p_AR1 NO₃ (q_AR1) | p_AR1 Si:N | p_AR1 CM | p_AR1 TSM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| biomasa | `CHL` | 0.549 | **0.640** | +0.091 | 64.1 % | **+0.062 (<0.001)** | +0.020 (0.092) | 0.63 | **<0.001 (<0.001)** | 0.091 | **<0.001** | **<0.001** |
| biomasa | `DIATO` | 0.473 | **0.626** | +0.153 | 65.8 % | **+0.169 (0.0001)** | +0.015 (0.646) | 0.77 | **0.0018 (0.0033)** | 0.628 | **<0.001** | **<0.001** |
| biomasa | `DINO` | 0.208 | 0.332 | +0.124 | 43.0 % | +0.080 (0.074) | **+0.070 (0.008)** | 0.95 | 0.602 (0.685) | 0.389 | **<0.001** | **<0.001** |
| biomasa | `HAPTO` | 0.370 | 0.470 | +0.099 | 47.0 % | **+0.052 (0.0002)** | +0.007 (0.369) | 0.81 | 0.212 (0.282) | 0.563 | **<0.001** | **<0.001** |
| biomasa | `PROKAR` | 0.044 | 0.182 | +0.138 | 22.5 % | +0.017 (0.074) | **−0.017 (0.047)** | 0.79 | 0.102 (0.153) | 0.728 | **0.003** | **<0.001** |
| biomasa | `GREEN`* | 0.134 | 0.182 | +0.048 | 27.5 % | +0.052 (0.206) | +0.031 (0.206) | 0.92 | 0.197 (0.279) | 0.712 | **<0.001** | **<0.001** |
| composicion | `pct_DIATO` | 0.299 | 0.396 | +0.097 | 44.1 % | **+5.65 (0.018)** | −0.34 (0.882) | 0.84 | **0.049** (0.090) | 0.765 | **0.001** | **<0.001** |
| composicion | `pct_DINO` | 0.020 | 0.131 | +0.111 | 28.0 % | −0.39 (0.816) | +1.69 (0.128) | 0.97 | 0.841 (0.841) | 0.062 | 0.664 | 0.352 |
| composicion | `pct_HAPTO` | 0.179 | 0.267 | +0.088 | 30.4 % | **−3.51 (0.003)** | −0.87 (0.405) | 0.78 | **0.017 (0.037)** | 0.235 | **0.024** | **0.010** |
| composicion | `pct_PROKAR` | 0.601 | **0.672** | +0.072 | 71.6 % | **−1.75 (0.003)** | −0.49 (0.151) | 0.81 | 0.125 (0.188) | 0.120 | **<0.001** | **<0.001** |
| composicion | `log_DIATO_DINO` | 0.162 | 0.269 | +0.108 | 36.4 % | +0.089 (0.227) | −0.055 (0.349) | 0.94 | 0.739 (0.799) | 0.396 | **0.010** | **<0.001** |
| composicion | `log_DIATO_PROKAR` | 0.489 | **0.599** | +0.109 | 61.8 % | **+0.152 (0.0006)** | +0.032 (0.349) | 0.77 | **0.012 (0.028)** | 0.655 | **<0.001** | **<0.001** |

### Síntesis comparativa Pacífico costero vs. Golfo de California (2002–2025)

1. **Acoplamiento bottom-up directo y robusto en el Pacífico:** los tres métodos convergen (correlaciones `n_eff` + OLS-NW + GAMM-AR1 + sensibilidad sin 2016–2018):
   - Correlaciones directas (`q_BH < 0.05`): `NO₃ 50–150 m` (desfase 0–1 mes), `NO₃ 0–50 m`, `Si 50–150 m` y `nitraclina` correlacionan fuertemente con **`CHL`** (`r = 0.64–0.67`), **`DIATO`** (`r = 0.59–0.69`), **`log₁₀(DIATO/PROKAR)`** (`r = 0.58–0.66`) e inversamente con **`pct_PROKAR`** (`r = −0.59` a `−0.65`).
   - En **GAMM-AR(1)**, **`NO₃ 50–150 m`** mantiene significancia tras BH para **`CHL`** (`q_AR1 < 0.001`), **`DIATO`** (`q_AR1 = 0.0033`, idéntico sin 2016–2018: `p = 0.0016`), **`log₁₀(DIATO/PROKAR)`** (`q_AR1 = 0.028`) y **`pct_HAPTO`** (efecto negativo, `q_AR1 = 0.037`), además de `p = 0.049` en `pct_DIATO`.
   - La **capa de mezcla (`CM`)** y la **`TSM`** son altamente significativas en `GAMM-AR(1)` (`p < 0.01`) en 11 de las 12 variables en el Pacífico, reflejando control clásico de surgencias costeras (`TSM` baja + mezcla profunda + afloramiento de `NO₃` → dominancia de diatomeas sobre procariotas y haptófitas).
2. **Contraste con el Golfo:**
   - En el **Golfo completo (`Polígono`)**, el acoplamiento de alta/media frecuencia se diluye al promediar 5 regiones heterogéneas (solo sobreviven `NO₃` en Grandes Islas, Golfo central y Entrada en GAMM-AR1) y `Si:N` domina los modelos sin AR(1) por el cambio de régimen compartido post-2012.
   - En el **Pacífico**, en cambio, `Si:N` no tiene efecto en GAMM-AR(1) (`p ≥ 0.06` en todas las variables) y el control recae directamente en el **suministro absoluto de nitrato (`NO₃ 50–150 m`) junto con `TSM` y `CM`**.
3. **Actualización a 2025 de las series PFT Pacífico vs. Golfo (`A2c_pft_pacifico_vs_golfo_2025.csv`):**
   - La primavera de 2025 en el Pacífico fue altamente productiva (`CHL` mayo 2025 = 2.36 mg m⁻³, `DIATO` = 0.260 mg m⁻³), atenuando levemente las tendencias de 2002–2025 (`CHL` −1.19 %/año, `DIATO` −4.60 %/año) sin modificar los escalones de 2012 (`DIATO` Pettitt `2012-07` en Pacífico vs `2012-11` en Golfo) ni la alta coherencia entre dominios (`DINO` `r = 0.84`, `DIATO` `r = 0.70`, `CHL` `r = 0.50`).

---

## 4. Salidas generadas
- **Tablas (`analysis/complementarios/salidas/tablas/`):**
  - `A2c_pacifico_pruebas_nutrientes.csv`, `A2c_pacifico_validacion_clorofila.csv`, `A2c_pacifico_validacion_escalones_clorofila.csv`
  - `A2c_pft_pacifico_vs_golfo_2025.csv`
  - `A2c_pacifico_correlaciones_desfase_pft.csv`, `A2c_pacifico_correlacion_maxima_pft.csv`, `A2c_pacifico_regresion_multiple_pft.csv`
  - `A2c_pacifico_gam_pft_resumen.csv`, `A2c_pacifico_gam_pft_suavizadores.csv`, `A2c_pacifico_gam_pft_efectos_parciales.csv`
- **Figuras (`analysis/complementarios/salidas/figuras/`, 300 ppp):**
  - `A2c_pacifico_nutrientes_series_escalones.png`
  - `A2c_pacifico_vs_golfo_nutrientes_pft.png`
  - `A2c_pacifico_gam_efectos_parciales_pft.png`

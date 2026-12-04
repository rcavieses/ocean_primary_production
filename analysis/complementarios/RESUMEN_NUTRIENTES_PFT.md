# Análisis 2b: Efecto de los nutrientes PISCES sobre todos los grupos funcionales de fitoplancton y composición relativa (2002–2025)

Extensión del Análisis 2 (`02_nutrientes_pisces.py` / `02_gam.R`, originalmente limitado a diatomeas) a los 6 grupos funcionales satelitales y 6 métricas de composición relativa en el Golfo de California (2002-07 a 2025-12; `n = 282` meses).

**Scripts:** `analysis/complementarios/02b_nutrientes_grupos_pft.py` y `02b_gam_grupos_pft.R`.  
**Control de reproducibilidad:** `DIATO` reproduce exactamente `A2_regresion_multiple.csv` (`max|Δcoef| = 9.8×10⁻⁹`, `max|ΔR²| = 1.2×10⁻⁸`).

> **Advertencia metodológica (igual que en Análisis 2):** la clorofila superficial de PISCES falla la validación frente a GlobColour/MODIS (`r = −0.53` en ciclo estacional, `r = 0.06` en anomalías; `A2_validacion_clorofila.csv`) y los nutrientes de PISCES no están validados aquí contra mediciones in situ. Por tanto, estos resultados deben interpretarse como **exploratorios**.

---

## 1. Diseño del análisis

- **Variables respuesta (anomalías mensuales desestacionalizadas, 2002-07 a 2025-12):**
  - *Familia `biomasa` (`log₁₀`):* `CHL`, `DIATO`, `DINO`, `HAPTO`, `PROKAR` y `GREEN` (clorofitas marcadas como sensibilidad por su escalón instrumental en 2016–2018).
  - *Familia `composicion`:* porcentajes mensuales sobre los 4 grupos robustos (`DIATO + DINO + HAPTO + PROKAR`, excluyendo `GREEN` para evitar contaminar las fracciones) — `pct_DIATO`, `pct_DINO`, `pct_HAPTO`, `pct_PROKAR` — más las razones logarítmicas `log_DIATO_DINO = log₁₀(DIATO/DINO)` y `log_DIATO_PROKAR = log₁₀(DIATO/PROKAR)`.
- **Predictores (idénticos a Análisis 2):**
  - Correlaciones con desfase 0–6 meses (nutriente adelanta a PFT; grados de libertad efectivos `n_eff` de Pyper y Peterman, 1998): `NO3_50_150`, `SI_50_150`, `SiN_50_150`, `NO3_0_50` y `nitraclina`.
  - Regresión múltiple estandarizada (errores HAC Newey-West, 12 rezagos): `y ~ NO3_50_150 + SiN_50_150 + TSM + CM`, comparada contra `y ~ TSM` (`R2_solo_TSM`) y contra el modelo físico completo `y ~ TSM + CM` (`R2_TSM_CM`) para aislar `ΔR²_nutrientes = R² − R²_TSM_CM`.
  - GAM (`mgcv`, `k = 4`, `REML`) y comprobación de autocorrelación residual mediante **GAMM con errores `AR(1)`** (`nlme::corAR1`).
- **Sensibilidades:** (i) sin junio de 2016 a mayo de 2018 (`sens_excl_2016_2018`) y (ii) máscara de aguas profundas y alejadas de la costa (`Polígono|prof`, ≥ 50 m y ≥ 10 km).
- **Corrección por pruebas múltiples:** Benjamini-Hochberg (q < 0.05) dentro de cada familia y versión.

---

## 2. Resultados principales en el Golfo completo (`Polígono`, 2002–2025)

| Familia | Respuesta | R² solo TSM | R² TSM+CM | R² completo | ΔR² nutrientes | Devianza GAM (Δnut) | Coef. NO₃ (q_NW) | Coef. Si:N (q_NW) | φ AR(1) | p_AR1 NO₃ | p_AR1 Si:N | p_AR1 TSM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| biomasa | `CHL` | 0.249 | 0.254 | 0.260 | +0.006 | 31.9 % (+4.4 %) | +0.010 (0.446) | +0.008 (0.490) | 0.62 | 0.619 | 0.470 | **<0.001** |
| biomasa | `DIATO` | 0.111 | 0.129 | 0.360 | +0.231 | 43.8 % (+29.8 %) | +0.062 (0.188) | −0.061 (0.144) | 0.84 | 0.200 | 0.705 | **<0.001** |
| biomasa | `DINO` | 0.026 | 0.054 | 0.490 | **+0.436** | 57.3 % (+48.6 %) | **+0.085 (0.003)** | **+0.157 (<0.001)** | 0.91 | 0.921 | 0.238 | **<0.001** |
| biomasa | `HAPTO` | 0.052 | 0.066 | 0.430 | **+0.364** | 48.5 % (+41.5 %) | **+0.063 (<0.001)** | **+0.073 (<0.001)** | 0.75 | **0.022** | **0.011*** | **0.045** |
| biomasa | `PROKAR` | 0.002 | 0.009 | 0.416 | **+0.407** | 46.4 % (+45.4 %) | +0.011 (0.374) | **−0.039 (<0.001)** | 0.94 | 0.622 | 0.319 | **<0.001** |
| biomasa | `GREEN`* | 0.014 | 0.016 | 0.431 | +0.415 | 55.5 % (+50.9 %) | +0.120 (0.009) | +0.201 (<0.001) | 0.97 | 0.792 | 0.397 | **<0.001** |
| composicion | `pct_DIATO` | 0.082 | 0.083 | 0.426 | **+0.343** | 52.2 % (+41.8 %) | +0.44 (0.843) | **−5.81 (<0.001)** | 0.82 | 0.129 | 0.351 | **<0.001** |
| composicion | `pct_DINO` | 0.001 | 0.016 | 0.553 | **+0.537** | 65.2 % (+61.7 %) | +1.04 (0.246) | **+4.31 (<0.001)** | 0.97 | 0.233 | 0.105 | 0.097 |
| composicion | `pct_HAPTO` | 0.054 | 0.061 | 0.391 | **+0.330** | 50.0 % (+41.5 %) | +0.43 (0.751) | **+4.10 (<0.001)** | 0.88 | 0.680 | 0.966 | **0.002** |
| composicion | `pct_PROKAR` | 0.102 | 0.113 | 0.310 | **+0.198** | 33.0 % (+21.7 %) | **−1.91 (<0.001)** | **−2.60 (<0.001)** | 0.71 | 0.052 | **0.035** | **<0.001** |
| composicion | `log_DIATO_DINO` | 0.030 | 0.030 | 0.481 | **+0.451** | 60.9 % (+55.9 %) | −0.023 (0.751) | **−0.218 (<0.001)** | 0.97 | 0.250 | 0.554 | **0.001** |
| composicion | `log_DIATO_PROKAR` | 0.163 | 0.197 | 0.307 | +0.110 | 37.2 % (+16.2 %) | +0.051 (0.214) | −0.022 (0.582) | 0.77 | 0.151 | 0.641 | **<0.001** |

*\*Nota:* en `HAPTO`, `Si:N` supera BH también en GAMM-AR(1) (`q_BH_AR1 = 0.036`). En `GREEN` (sensibilidad), el efecto de `Si:N` desaparece por completo bajo la máscara de aguas profundas (`q_NW = 0.658`), confirmando su sesgo costero/instrumental.

### Hallazgos clave a escala de cuenca (`Polígono`)

1. **Contraste drástico entre biomasa total (`CHL`) y estructura comunitaria (PFTs):**
   - Para `CHL` total, los nutrientes subsuperficiales de PISCES apenas añaden varianza sobre la física (`ΔR² = +0.6 %`, `Δdev = +4.4 %`), aunque `CHL` sí correlaciona directamente con el nitrato superficial (`NO3 0–50 m`: `r = +0.61`, desfase 0, `q < 0.001`) y la nitraclina (`r = −0.43`, `q = 0.008`).
   - En cambio, para los **grupos funcionales y la composición relativa**, la física (`TSM + CM`) sola explica apenas 1–11 % de la varianza (excepto `DIATO` 13 % y `log_DIATO_PROKAR` 20 %), mientras que incorporar `NO3` y `Si:N` eleva `R²` entre **+20 % y +54 %** (y devianza GAM hasta **65 %** en `pct_DINO` y **61 %** en `log_DIATO_DINO`).
2. **Dirección consistente del reordenamiento comunitario asociado a `Si:N` (menor `NO3` respecto a `Si`):**
   - En OLS-NW (y sostenido en ambas sensibilidades: sin 2016–2018 y máscara profunda), un aumento en `Si:N` (impulsado por el descenso de `NO3` en 50–150 m tras ~2012) se asocia con **caída de `%DIATO` (`−5.8 pp/DE`) y `log(DIATO/DINO)` (`−0.22/DE`)**, y **aumento de `%DINO` (`+4.3 pp/DE`), `%HAPTO` (`+4.1 pp/DE`), `DINO` y `HAPTO`**, con descenso de `PROKAR` y `%PROKAR`.
3. **Filtro crítico de autocorrelación (`GAMM-AR(1)` y `n_eff`):**
   - Las series de `DINO`, `PROKAR`, `pct_DINO` y `log_DIATO_DINO` presentan autocorrelación residual extrema (`φ = 0.91–0.97`) debido a los escalones multianuales compartidos.
   - Al controlar `AR(1)`, **casi todas las asociaciones en el Polígono completo pierden significancia (`p_AR1 > 0.10`)**, salvo **`HAPTO`** (`Si:N` `p_AR1 = 0.011`, `q_AR1 = 0.036`; `NO3` `p_AR1 = 0.022`) y **`pct_PROKAR`** (`Si:N` `p_AR1 = 0.035`).
   - La **`TSM`** se confirma como el único predictor robusto de alta/media frecuencia a escala de todo el golfo (`p_AR1 ≤ 0.002` en 10 de 12 variables; `0.045` en `HAPTO`).
   - **Interpretación:** a escala de todo el golfo, los altos `ΔR²` de `Si:N` reflejan principalmente **covariación de baja frecuencia** (transición post-2012 de un régimen rico en `NO3` y diatomeas hacia un régimen más pobre en `NO3`, con mayor `Si:N` y mayor peso relativo de dinoflagelados y haptófitas), pero no demuestran covariación mensual independiente en todo el polígono.

---

## 3. Patrón regional: dónde SÍ sobrevive el acoplamiento en GAMM-AR(1)

A diferencia del promedio de toda la cuenca, al desagregar por bandas de latitud aparecen efectos de nutrientes **robustos incluso tras `GAMM-AR(1)` + corrección BH (`q_AR1 < 0.05`)**:

1. **Grandes Islas y Golfo central (núcleo de mezcla y surgencias del golfo):**
   - Mayor **`NO3 50–150 m`** incrementa de forma robusta la dominancia de diatomeas y reduce la de dinoflagelados:
     - `pct_DIATO`: Grandes Islas (`q_AR1 = 0.007`), Golfo central (`q_AR1 = 0.0014`).
     - `pct_DINO`: efecto **negativo** en Grandes Islas (`q_AR1 = 0.0012`) y Golfo central (`q_AR1 = 0.0035`).
     - `DIATO` biomasa (`q_AR1 = 0.011`), `log_DIATO_DINO` (`q_AR1 = 0.0005`) y `log_DIATO_PROKAR` (`q_AR1 = 0.023`) en Golfo central.
   - Mayor **`Si:N 50–150 m`** reduce **`pct_PROKAR`** en Grandes Islas (`q_AR1 = 0.0003`) y Golfo central (`q_AR1 = 0.0008`), e incrementa **`HAPTO`** en Golfo central (`q_AR1 = 0.015`).
2. **Entrada del Golfo (región más abierta y mejor resuelta por PISCES a 1/4°):**
   - Único dominio donde los **tres métodos convergen** (correlaciones `n_eff` + OLS-NW + GAMM-AR1):
   - Correlaciones con desfase (`q_BH < 0.05`): `NO3 0–50 m`, `Si 50–150 m` y `nitraclina` se asocian con `CHL` (`r = +0.63` con `NO3 0–50 m`), `DIATO` (`r = +0.52` con `Si`), `DINO`, `HAPTO`, `pct_DIATO` y `log_DIATO_PROKAR`.
   - En GAMM-AR(1), `NO3 50–150 m` supera BH para **`DIATO` (`q_AR1 = 0.0005`)**, **`HAPTO` (`q_AR1 = 0.0004`)**, **`pct_DIATO` (`q_AR1 = 0.006`)** y **`CHL` (`q_AR1 = 0.036`)**; y `Si:N` supera BH para **`DIATO` (`q_AR1 = 0.003`)** y **`pct_DIATO` (`q_AR1 = 0.026`)**.
3. **Golfo sur y Alto Golfo:** respuestas más débiles o inconsistentes; en el Alto Golfo, PISCES solo dispone de 9 celdas a 147 m (`A2_celdas_por_dominio.csv`), por lo que sus series de 50–150 m no son fiables.

---

## 4. Archivos generados

- **Tablas (`analysis/complementarios/salidas/tablas/`):**
  - `A2b_correlaciones_desfase_pft.csv` (5,460 filas: 12 respuestas × 5 predictores × 7 desfases × dominios/sensibilidades)
  - `A2b_correlacion_maxima_pft.csv` (780 máximos por predictor)
  - `A2b_regresion_multiple_pft.csv` (coeficientes Newey-West, IC95 %, `R2_solo_TSM`, `R2_TSM_CM`, `R2`, `delta_R2_nutrientes`, `q_BH`)
  - `A2b_gam_pft_resumen.csv`, `A2b_gam_pft_suavizadores.csv`, `A2b_gam_pft_efectos_parciales.csv` (96 modelos GAM + GAMM-AR(1))
- **Figuras (`analysis/complementarios/salidas/figuras/`, 300 ppp):**
  - `A2b_nutrientes_pft_resumen_poligono.png`
  - `A2b_nutrientes_pft_matriz_regional.png`
  - `A2b_gam_efectos_parciales_pft.png`

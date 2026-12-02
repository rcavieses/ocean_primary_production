# Análisis complementarios: fenología, nutrientes (PISCES) y cambio de régimen en el Golfo de California

Rama `analisis-complementarios`. **Periodo: 2003–2025.** El año final se fija con `OPP_FIN` en `comun.py`: 2025 por defecto;
con `OPP_FIN=2024` se reproduce la entrega anterior (commit `15203fd`). Qué cambia al agregar 2025 se resume en la sección 6 y
en `salidas/tablas/C_comparacion_fin2024_fin2025.csv`.

Dominio: el polígono del golfo (13,928 píxeles de 4 km, `regionmarinamx.shp`) y sus 5 bandas de latitud (Alto Golfo, Grandes
Islas, Golfo central, Golfo sur, Entrada). No se usa el rectángulo de descarga. No se repiten el quiebre de diatomeas de
noviembre de 2012, las discontinuidades instrumentales de 2016 y 2018 ni el análisis de forzantes físicos (solo la TSM fue
relevante, R² = 0.12). Proclorococos excluidos; clorofitas solo como sensibilidad.

Reglas aplicadas en todo el análisis:
- **Sensibilidades:** todo análisis de PFT se repite (i) sin junio de 2016 a mayo de 2018 y (ii) con la máscara de aguas profundas y alejadas de la costa (≥ 50 m de profundidad y ≥ 10 km de la costa).
- **Corrección múltiple:** Benjamini-Hochberg (q < 0.05).
- **Permutaciones:** por bloques de años completos (10,000) e IC95 % por bootstrap de años. El periodo reciente es 2013–2025.
- **Errores estándar:** Newey-West con 12 rezagos.
- **Reproducibilidad:** semilla fija `SEED = 20261202` (`comun.py`). Versiones de paquetes en `salidas/versiones_paquetes.txt`.

Estado: **completo, salvo lo que depende de MODIS-Aqua para 2025** (ver sección 8):
- La fenología con MODIS de 8 días (paso 5 del Análisis 1) está pendiente.
- La clorofila MODIS mensual (CHL_MODIS) no entra en la matriz anual del Análisis 3, porque la serie de la revisión termina en octubre de 2024.

---

## 1. Fenología del florecimiento (GlobColour L3 diario → compuestos de 8 días)

**Método:**
- **Compuestos:** de 8 días, con la convención NASA (días julianos 1, 9, …, 361); los compuestos con cobertura < 20 % se tratan como faltantes.
- **Año fenológico:** de agosto a julio, etiquetado con el año del florecimiento. 23 años, de 2003 a 2025 (2025 = agosto de 2024 a julio de 2025).
- **Suavizado:** huecos de ≤ 2 compuestos rellenados y media móvil de 3 compuestos.
- **Métricas:** inicio y fin (mediana × 1.05; Siegel et al., 2002), día y magnitud del pico, duración, biomasa integrada y t15/t50/t85.
- **Pruebas:** Mann-Kendall modificado (Hamed y Rao) con pendiente de Sen, permutación 2003–2011 frente a 2013–2025 y Pettitt.
- **Corrección BH:** por versión y prueba, sobre todas las métricas × variables × dominios.

**Números para el manuscrito** (polígono, versión principal):

- **Lo que cae es la magnitud, no la fecha.**
  - El pico de diatomeas bajó de 0.363 a 0.177 mg m⁻³ (−51 %; diferencia −0.186 mg m⁻³, IC95 % −0.251 a −0.119; q_perm = 0.003).
  - La biomasa integrada del florecimiento bajó de 42.9 a 20.1 mg m⁻³ d (−53 %; −22.8, IC95 % −29.0 a −16.0; q_perm = 0.003).
  - Pettitt ubica el cambio en el año fenológico 2013 para ambas métricas (p = 0.002; q = 0.044).
  - Tendencia de Sen de la biomasa: −1.31 mg m⁻³ d año⁻¹ (IC95 % −2.13 a −0.61; q_MK = 0.049). La del pico es −0.012 mg m⁻³ año⁻¹ (IC95 % −0.019 a −0.004), pero no supera BH (q_MK = 0.066).
- **Ninguna métrica de fecha de las diatomeas cambió.** El inicio cambió −2.8 días (IC95 % −13.0 a +8.1), el día del pico +6.6 días
  (−16.7 a +32.4), la duración −1.2 días y el t50 −3.6 días (−10.2 a +3.1). En todas, q ≥ 0.62.
- **CHL total.**
  - El inicio del florecimiento se adelanta 20.5 días entre periodos (IC95 % −38.8 a −5.9; p_perm = 0.023), pero no supera BH (q = 0.13).
  - El fin se adelanta 12.6 días (p = 0.033; q = 0.17).
  - Ninguna otra métrica de CHL cambia.
- **Por región.** La caída de la biomasa de diatomeas aparece en las 5 bandas:
  - Mayor en Grandes Islas (−65.3 mg m⁻³ d, IC95 % −84.5 a −45.2; q = 0.003) y en el Alto Golfo (−36.2; q = 0.003).
  - Intermedia en el Golfo central (−26.8; q = 0.003) y el Golfo sur (−15.6; q = 0.004).
  - Menor en la Entrada (−10.8; q = 0.006).

  Los únicos cambios de fecha con q < 0.05 están en el Alto Golfo:
  - El t50 de CHL se adelanta 14.5 días (q = 0.003).
  - El t15 de CHL se adelanta 10.5 días (q = 0.005; Sen −0.75 días año⁻¹, q_MK = 0.031).
  - El t50 de DIATO se adelanta 11.9 días (q = 0.010).
- **Sensibilidades.**
  - Sin junio 2016–mayo 2018: la caída se mantiene (biomasa −20.5 mg m⁻³ d, IC95 % −26.5 a −13.9, q = 0.006; pico −0.162, q = 0.008).
  - Con la máscara de aguas profundas: la caída se mantiene (biomasa −14.0, IC95 % −19.4 a −8.4, q = 0.020; pico −0.112, q = 0.038).
  - En ambas versiones Pettitt sigue ubicando el cambio en 2013, pero no supera BH (q = 0.14–0.26).
  - Los adelantos del Alto Golfo se mantienen en ambas versiones (q = 0.007–0.038).
  - Ninguna métrica de fecha del polígono es significativa en ninguna versión.

**Tablas:**
- `A1_estadisticos_fenologia.csv`: estimador, IC95, p y q por prueba.
- `A1_metricas_anuales.csv`.
- `A1_cobertura_compuestos.csv`.

**Figuras:**
- `A1_fenologia_ciclo_por_region.png`.
- `A1_fenologia_metricas_anuales.png`.

---

## 2. Nutrientes del agua que aflora (PISCES, GLOBAL_MULTIYEAR_BGC_001_029)

**Producto:**
- **Dataset:** `cmems_mod_glo_bgc_my_0.25deg_P1M-m`, versión 202406 (la misma para 2000–2024 y para 2025), 1/4° mensual.
- **Configuración:** PISCES forzado por la física FREEGLORYS2V4. **No asimila datos biogeoquímicos** (ficha del producto: "No data assimilation in this product"), así que es independiente del satélite.
- **Variables:** chl, no3, si, po4, phyc, nppv, fe y o2, entre 0 y 200 m (31 niveles). Descripción en `~/datos_revision/complementarios/pisces/variables_PISCES.md`.
- **Celdas por dominio:** 367 celdas de 1/4° en el polígono, 277 de ellas con dato a 147 m. Por banda: Alto Golfo 41 (9 con dato a 147 m), Grandes Islas 43 (33), Golfo central 76 (67), Golfo sur 109 (92), Entrada 98 (76). Con la máscara profunda: 276 (239).

**Variables derivadas:**
- NO₃ y Si en 0–50 y 50–150 m: medias ponderadas por el grosor de capa.
- Si:N en 50–150 m.
- Nitraclina: primera profundidad con NO₃ ≥ 1 µmol L⁻¹.

**Números para el manuscrito** (polígono; diferencia 2013–2025 menos 2003–2011 y escalón forzado en noviembre de 2012):

| Variable | 2003–2011 | 2013–2025 | Escalón nov-2012 (IC95 %) | q (permutación) |
|---|---|---|---|---|
| NO₃ 50–150 m (µmol L⁻¹) | 4.21 | 3.25 | −0.89 (−1.28 a −0.50) | 0.009 |
| Si:N 50–150 m | 2.79 | 3.80 | +0.97 (+0.51 a +1.44) | 0.009 |
| Nitraclina (m) | 67.9 | 74.2 | +5.9 (+2.7 a +9.0) | 0.014 |
| NO₃ 0–50 m (µmol L⁻¹) | 0.13 | 0.07 | −0.06 (−0.13 a +0.01) | 0.12 |
| Si 50–150 m (µmol L⁻¹) | 11.6 | 12.1 | +0.63 (−0.73 a +1.98) | 0.46 |
| PO₄ 50–150 m (µmol L⁻¹) | 1.75 | 1.87 | +0.13 (−0.01 a +0.26) | 0.14 |

- El NO₃ de 50–150 m disminuye y la nitraclina se hace más profunda alrededor de 2012: Pettitt los ubica en febrero y en
  agosto de 2012. El Si no cambia, así que el aumento de Si:N se debe a la caída del NO₃.
- Con la máscara de aguas profundas se obtiene lo mismo: NO₃ −0.86 (q = 0.003), Si:N +0.80 (q = 0.003), nitraclina +6.3 m (q = 0.003).
- **Por región.**
  - El NO₃ de 50–150 m baja en Grandes Islas (−1.31; q = 0.009), en el Golfo central (−1.31; q = 0.009; Pettitt abril de 2011) y en el Golfo sur (−0.76; q = 0.025).
  - En la Entrada baja −0.55, con q = 0.054.
  - La nitraclina se hace más profunda en 3 de las 5 bandas: Golfo central +5.4 m (q = 0.009), Golfo sur +7.7 m (q = 0.028) y Entrada +8.6 m (q = 0.009).
- **Correlaciones con desfase de 0–6 meses** (anomalías mensuales; el nutriente adelanta a log₁₀ DIATO; grados de libertad
  efectivos de Pyper y Peterman):
  - En el polígono ninguna supera BH. La más alta es NO₃ 50–150 m sin desfase: r = 0.49, n_eff = 11, q = 0.40.
  - Solo en la Entrada hay correlaciones con q < 0.05: NO₃ 0–50 m r = 0.46 (q = 0.006), Si 50–150 m r = 0.52 (q = 0.029) y
    nitraclina r = −0.49 (q = 0.029). Se mantienen sin 2016–2018.
- **Regresión múltiple** (anomalías mensuales de log₁₀ DIATO ~ NO₃ 50–150 + Si:N + TSM + capa de mezcla, estandarizadas;
  Newey-West, 12 rezagos; n = 282 meses):
  - R² = 0.36, frente a 0.11 con solo TSM en la misma muestra (la referencia del manuscrito es 0.12).
  - Solo la TSM es significativa: −0.086 por DE (q < 0.001). El NO₃ tiene +0.062 (IC95 % −0.014 a +0.138; q = 0.17) y Si:N −0.061 (q = 0.13).
  - Sin 2016–2018: R² = 0.45 frente a 0.15; NO₃ +0.027 (q = 0.46); Si:N −0.094 (q = 0.003).
  - Con la máscara profunda: R² = 0.29 frente a 0.12; NO₃ +0.062 (q = 0.105).
  - Por región, el NO₃ es significativo en Grandes Islas, el Golfo central y la Entrada (q ≤ 0.001), pero no en el Alto Golfo ni en el Golfo sur.
- **GAM** (mgcv, k = 4, REML):
  - Devianza explicada: 43.8 % (R² ajustado 0.42), frente a 11.6 % con solo TSM. Sin 2016–2018: 47.5 % frente a 14.6 %. Con la máscara profunda: 32.2 % frente a 12.6 %.
  - Suavizadores (versión principal): NO₃ edf 2.78, p < 0.001; TSM edf 2.31, p < 0.001; capa de mezcla p = 0.001; Si:N edf 1.66, p < 0.001.
  - **Con autocorrelación AR(1) en los residuos** (gamm, φ = 0.84), solo la TSM sigue siendo significativa (p < 0.001). Para el NO₃, p = 0.20; sin 2016–2018, p = 0.27 (tampoco es significativo sin AR1: p = 0.25); con la máscara profunda, p = 0.091.
- **Validación de la clorofila de PISCES: FALLA.**
  - La clorofila superficial de PISCES tiene el ciclo estacional invertido frente a GlobColour (r = −0.53; máximo en julio, frente a marzo en las observaciones). Lo mismo frente a MODIS (r = −0.56).
  - Las anomalías no se correlacionan (r = 0.06 con GlobColour; r = −0.02 con MODIS).
  - La media es 6 veces menor (0.16 frente a 1.06 mg m⁻³).
  - PISCES no reproduce el escalón de noviembre de 2012 en su propia clorofila (Pettitt abril de 2019) ni en phyc (q = 0.83).
  - **Por ello, el paso 4 (correlaciones, regresión y GAM con nutrientes de PISCES) es exploratorio.** Los nutrientes de PISCES no están validados aquí contra datos in situ.

**Tablas:**
- `A2_pruebas_nutrientes.csv`, `A2_correlaciones_desfase.csv`, `A2_correlacion_maxima_por_predictor.csv`.
- `A2_regresion_multiple.csv`.
- `A2_gam_resumen.csv`, `A2_gam_suavizadores.csv`, `A2_gam_efectos_parciales.csv`.
- `A2_validacion_clorofila.csv`, `A2_validacion_escalones_clorofila.csv`.
- `A2_celdas_por_dominio.csv`, `A2_metadatos.json`.

**Figuras:**
- `A2_nutrientes_series_escalones.png`.
- `A2_gam_efectos_parciales.png`.

---

## 3. Cambio de régimen multivariado (2003–2025)

**Matriz anual, por año fenológico y por año calendario (24 variables en la versión principal):**
- **Biota:** CHL de GlobColour; DIATO, HAPTO y DINO.
- **Fenología:** inicio, día del pico, duración y t50 de CHL y de DIATO.
- **Física:** TSM, días de ola de calor marina, transporte de Ekman, capa de mezcla y estratificación.
- **Nutrientes PISCES:** NO₃, Si y Si:N en 50–150 m.
- **Índices:** Niño 3.4, PDO, NPGO y PMM.

Todas las variables están estandarizadas. Las clorofitas solo entran en la versión `con_GREEN`. CHL_MODIS queda fuera hasta tener
MODIS de 2025. Con 2003–2024 entraba y era la variable número 25.

**Métodos:**
- ACP.
- CONISS (rioja), con el número de grupos por vara quebrada.
- STARS (L = 5, p = 0.10, Huber H = 1, preblanqueo IP4) sobre PC1, PC2 y cada variable. Los cambios en 2022–2025 se marcan como provisionales y no se cuentan.

**Números para el manuscrito** (versión principal, año fenológico):

- **ACP.** PC1 explica el 30 % y PC2 el 18 % (el 28 % y el 19 % en año calendario).
  - PC1 opone la fenología y la biomasa de CHL (t50 de CHL +0.84, inicio de CHL +0.77, día del pico de CHL +0.76, CHL_GC +0.74) a la física cálida (TSM −0.79, Niño 3.4 −0.78, días de ola de calor −0.77, PDO −0.72).
  - PC2 opone DINO (+0.84), Si:N (+0.73) y HAPTO (+0.61) a NPGO (−0.77), DIATO (−0.56) y el inicio del florecimiento de DIATO (−0.52).
  - PC2 pasa de alrededor de −1.5 en 2003–2014 a valores de +2 a +3.7 desde 2019.
- **STARS.**
  - PC1 cambia en 2013 (RSI 0.26; −5.3 DE) y regresa en 2017 (RSI 0.18), pero por año fenológico ninguno de los dos supera BH (q = 0.054 y 0.059). Por año calendario sí: 2013 con q = 0.026 y 2017 con q = 0.033. El periodo 2013–2016 corresponde al calentamiento de 2014–2016, con el mínimo en 2016.
  - PC2 cambia en 2018 (RSI 1.05; +3.9 DE; q < 0.001).
- **CONISS.** Ninguna partición supera a la vara quebrada (1 grupo en todas las versiones). Como referencia, el corte en 2 grupos cae en 2017 y el de 3 grupos en 2013 y 2017.
- **Cambios en 2011–2013.**
  - Por año fenológico cambian **2 de 24 variables**: DIATO (2013, −1.68 DE) y Si 50–150 (2013, −1.05 DE). CHL_GC cambia en 2014 (−0.82 DE; q = 0.059).
  - Por año calendario cambian **5 de 24**: CHL_GC 2013, DIATO 2012, HAPTO 2012, Si 50–150 2012 y PMM 2013 (+1.23 DE).
  - El NO₃ de 50–150 m cambia en 2009 (−1.93 DE), no en 2012.
- **Cambios en 2016 y 2018.**
  - En 2016 no cambia ninguna variable por año fenológico y cambia 1 por año calendario (Si 50–150).
  - En 2018 cambian 2 por año fenológico (DINO +1.95 DE; Si 50–150 +1.99 DE) y 1 por año calendario (DINO). HAPTO cambia en 2017.
- **Sin las variables de PFT** (17 variables):
  - Por año fenológico cambia 1 de 17 en 2011–2013 (Si 50–150) y PC1 no tiene cambios.
  - Por año calendario cambian 3 de 17 (CHL_GC, Si 50–150 y PMM) y PC1 cambia en 2013 y 2017.
- **Otras versiones:**
  - Sin 2016–2018: 1 a 2 variables cambian en 2011–2013.
  - Con la máscara profunda: 2 a 4 variables.
  - Con clorofitas: 2 a 5 variables.
- **Cambios provisionales en 2025** (no se cuentan): DINO, NO₃ 50–150 (+1.5 DE) y Si 50–150 por año fenológico, además de PC2.

**Tablas:**
- `A3_resumen_cambios.csv` (conteos por versión).
- `A3_stars.csv`.
- `A3_pca_varianza.csv`, `A3_pca_cargas.csv`, `A3_pca_puntajes.csv`.
- `A3_coniss_grupos.csv`, `A3_coniss_vara_quebrada.csv`.
- `A3_matriz_anual_<versión>_<tipo>.csv`, `A3_versiones.csv`.

**Figuras:**
- `A3_pca_biplot.png`.
- `A3_stars_resultados.png`.

---

## 4. Hipótesis de nutrientes: qué la confirma, qué la contradice y qué queda sin resolver

**La confirman:**
1. En PISCES, una fuente independiente sin asimilación, el NO₃ de 50–150 m baja alrededor de 0.9–1 µmol L⁻¹ (−23 %) y la nitraclina se
   hace unos 6 m más profunda. Pettitt los ubica en 2012 y el resultado se mantiene con la máscara de aguas profundas y en 3 de
   las 5 bandas.
2. La respuesta de las diatomeas es de magnitud (−51 % en el pico y −53 % en la biomasa integrada), no de fecha. Eso es lo esperable si
   baja la cantidad de nutriente suministrado y no el momento de la mezcla invernal. Con 2025, Pettitt (2013) ya supera BH en la
   versión principal (q = 0.044).
3. Agregar NO₃ y Si:N a la TSM triplica la varianza explicada de las anomalías mensuales de diatomeas (R² de 0.11 a 0.36; devianza
   del GAM de 11.6 % a 43.8 %). El NO₃ es significativo por región en Grandes Islas, el Golfo central y la Entrada.

**La contradicen o la debilitan:**
1. Si:N **aumenta** (de 2.8 a 3.8). Una pérdida de diatomeas por limitación de sílice no tiene apoyo. Si el mecanismo fuera de
   nutrientes, sería por nitrógeno.
2. PISCES no reproduce la respuesta biológica: su clorofila no tiene el escalón de 2012 y tiene el ciclo estacional invertido.
   El modelo no muestra que su propia caída de NO₃ baje el fitoplancton.
3. **Con 2025, el efecto del NO₃ sobre las diatomeas del polígono ya no es significativo.**
   - En la regresión: q = 0.17, cuando con 2003–2024 era q = 0.028.
   - En el GAM con AR(1): p = 0.20, frente a 0.099 antes.
   - Sin 2016–2018, el suavizador del NO₃ no es significativo ni siquiera sin AR(1).
   - Ninguna correlación con desfase del polígono supera BH.
   - La TSM es el único predictor robusto en todas las versiones.
4. STARS ubica el cambio del NO₃ en 2009, no en 2012–2013. Solo 2 de 24 variables (5 de 24 en año calendario) cambian en
   2011–2013, y CONISS no apoya ninguna zonación. Es más un cambio de la biota que un cambio de régimen del sistema.

**Sin resolver:**
1. Si la caída del NO₃ subsuperficial de PISCES es real: aquí no hay validación con nutrientes in situ, y la clorofila del modelo
   falla.
2. Qué la causa: el hundimiento de la nitraclina coincide con el calentamiento de 2014–2016, pero empieza antes (2011–2012).
3. Si el aumento del NO₃ de 2025 (STARS provisional, +1.5 DE) es el inicio de una recuperación. Hacen falta más años.
4. Si la fenología de CHL con MODIS-Aqua de 8 días coincide con la de GlobColour (pendiente; ver la sección 8).
5. Los adelantos del florecimiento en el Alto Golfo (t50 de CHL −14.5 días): son robustos, pero esa región tiene solo 9 celdas de
   PISCES con dato a 147 m. Los valores de Si:N del Alto Golfo y de Grandes Islas (> 20 después de 2016) no son confiables.

---

## 5. Limitaciones

- **Resolución de PISCES (1/4°).** Es 6 veces más gruesa que el satélite. Las bandas someras, sobre todo el Alto Golfo, tienen pocas
  celdas con columna de 150 m. Las islas y los umbrales del golfo no se resuelven.
- **Cobertura de los compuestos de 8 días.** El producto L3 de GlobColour está interpolado y tiene una cobertura alta: de 91 % a
  100 % en promedio por dominio. La regla del 20 % solo elimina 3 compuestos de DIATO (Entrada, Entrada con máscara profunda y
  Golfo central, antes de julio de 2002). Las métricas heredan la interpolación del producto; no son observaciones de 8 días
  libres de nubes.
- **Años para STARS y CONISS.** n = 23 años. Con L = 5, STARS solo detecta regímenes de ≥ 5 años y no puede confirmar cambios
  en 2022–2025 (se marcan como provisionales). El preblanqueo IP4 con tan pocos años es inestable: ρ va de 0.02 a 0.74 según
  la serie. Las pruebas de Welch entre regímenes son anticonservadoras.
- **Mann-Kendall en la malla de 8 días.** Las métricas de fecha tienen muchos empates (múltiplos de 8 días). En 3 combinaciones la
  varianza de Hamed-Rao no es válida y se usa la de Mann-Kendall original (columna `metodo_MK`).
- **Pettitt sobre series mensuales (Análisis 2).** Con autocorrelación es anticonservador: da q ≈ 0 en casi todas las variables. Para
  la inferencia se usan el escalón con permutación de bloques y la diferencia de periodos con permutación de años.
- **Nutrientes de un modelo sin validar** in situ, y clorofila de PISCES que falla la validación (ver el Análisis 2).
- **MODIS mensual** termina en octubre de 2024 (serie de la revisión). Por eso CHL_MODIS no entra en el Análisis 3 con 2025, y la
  validación de PISCES contra MODIS usa 2002–2024.

---

## 6. Extensión a 2025

**Datos de 2025** (mismos productos y versiones que la revisión; nada de 2026):
- **GlobColour L3 diario:** `data/raw/pft_golfo_california_2025.nc`. Misma malla y mismo producto `cmems_obs-oc_glo_bgc-plankton_my_l3-multi-4km_P1D`, descargado el 2 de octubre de 2026, antes de la versión 202611.
- **OSTIA reprocesado:** versión 202003.
- **Viento WIND_GLO_PHY_L4_MY_012_006:** 0.125°, versión 202211.
- **GLORYS12 mensual:** versión 202311.
- **PISCES:** versión 202406.
- **Índices:** Niño 3.4 y PDO actualizados de NOAA PSL; NPGO y PMM ya incluían 2025.

**Series base:**
- `00b_series_base_2025.py` corre sin cambios `02_pasada_diaria.py` y las funciones de `04_ambientales.py` de la revisión, y concatena el resultado a las series 2000–2024. Lo deja en `~/datos_revision/ext2025` y no toca las originales.
- **Control:** en 2002-07…2024-12, las series extendidas son idénticas a las de la revisión (diferencia máxima 0 en las 5 covariables y 4×10⁻¹⁶ en la pasada; `control_solapamiento.csv`).
- Con `OPP_FIN=2024`, el código actual reproduce exactamente todas las tablas del commit `15203fd`.

**Qué cambia con 2025** (`C_comparacion_fin2024_fin2025.csv`):
- **Fenología:** igual. La caída del pico y de la biomasa de diatomeas no cambia (−0.186 frente a −0.188 mg m⁻³; −22.8 frente a −22.7 mg m⁻³ d), y Pettitt 2013 pasa a q = 0.044 (antes 0.066). Las fechas siguen sin cambios.
- **Escalones de PISCES:** casi iguales. NO₃ −0.89 frente a −0.95; nitraclina +5.9 frente a +6.5 m; q de 0.009–0.014, antes 0.004.
- **Vínculo NO₃–diatomeas:** se debilita. En la regresión el coeficiente pasa de 0.084 (q = 0.028) a 0.062 (q = 0.17). En el GAM con AR(1), p pasa de 0.099 a 0.20.
- **Régimen:** cambian en 2011–2013 2 de 24 variables por año fenológico (antes 3 de 25). PC1 sigue cambiando en 2013 y 2017, pero por año fenológico ya no supera BH (q = 0.054).

---

## 7. Reproducción

Entorno:
- **Python:** venv `opp_reanalisis` (Python 3.10).
- **R:** 4.5.2, con mgcv y rioja.

Datos:
- Datos crudos e intermedios fuera del repositorio:
  - GlobColour diario: `data/raw/pft_golfo_california_2000_2024.nc` y `pft_golfo_california_2025.nc`.
  - Máscaras y series de la revisión: `~/datos_revision/derivados`.
  - Series base extendidas: `~/datos_revision/ext2025`.
  - Descargas e intermedios de este análisis: `~/datos_revision/complementarios`.
- Rutas configurables en `comun.py` (variables de entorno `OPP_DATA`, `OPP_EXT`, `OPP_REV` y `OPP_FIN`).

Orden de ejecución:
1. `00_descargas.py pisces | indices | catalogo | anio2025 | modis8d`: PISCES y su ficha; NPGO y PMM; insumos de 2025 (OSTIA, viento, GLORYS, Niño 3.4 y PDO); MODIS de 8 días.
2. `00b_series_base_2025.py`: series base de la revisión extendidas a 2025, con control de solapamiento.
3. `01a_compuestos_8d.py`: compuestos de 8 días de CHL y DIATO de GlobColour.
4. `01c_compuestos_modis.py`: compuestos MODIS (pendiente).
5. `01b_fenologia.py`: Análisis 1.
6. `02_nutrientes_pisces.py`: Análisis 2; llama a `02_gam.R`.
7. `03_regimen.py`: Análisis 3; llama a `03_coniss.R`.
8. `04_comparacion_fin.py`: compara año final 2024 y 2025. Requiere correr antes los pasos 5–7 con `OPP_FIN=2024` (salen en `salidas_fin2024/`, que no se versiona).

---

## 8. Pendiente: MODIS-Aqua R2022.0 (8 días y mensual de 2025)

No se pudo descargar:
- El ERDDAP de NOAA PFEG (`erdMH1chla8day_R2022SQ`, en coastwatch y upwell) devolvió 404 durante toda la sesión del 2 de diciembre de 2026.
- La copia de PIFSC es la versión 2018.0 y termina en mayo de 2022, así que no cumple el encargo y se descartó.

Con credenciales de NASA Earthdata se bajarán de OB.DAAC:
- Los L3m de 8 días de 2002–2025.
- Los mensuales de 2025, para extender CHL_MODIS.

Todo lo demás está listo:

```bash
python3 00_descargas.py modis8d   # o descarga directa de OB.DAAC con credenciales de NASA Earthdata
python3 01c_compuestos_modis.py   # compuestos MODIS sobre las mismas máscaras (malla común de 1/24°)
python3 01b_fenologia.py          # agrega la versión "MODIS" y A1_concordancia_GlobColour_MODIS.csv
python3 03_regimen.py             # con CHL_MODIS mensual de 2025, vuelve a entrar en la matriz anual
```

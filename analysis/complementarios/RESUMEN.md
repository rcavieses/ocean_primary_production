# Análisis complementarios: fenología, nutrientes (PISCES) y cambio de régimen en el Golfo de California

Rama `analisis-complementarios`. Dominio: el polígono del golfo (13,928 píxeles de 4 km, `regionmarinamx.shp`) y sus 5 bandas
de latitud (Alto Golfo, Grandes Islas, Golfo central, Golfo sur, Entrada). No se usa el rectángulo de descarga. No se
repiten el quiebre de diatomeas de noviembre de 2012, las discontinuidades instrumentales de 2016 y 2018 ni el análisis de
forzantes físicos (solo la TSM fue relevante, R² = 0.12). Proclorococos excluidos; clorofitas solo como sensibilidad.

Reglas aplicadas en todo el análisis:
- **Sensibilidades:** todo análisis de PFT se repite (i) sin junio de 2016 a mayo de 2018 y (ii) con la máscara de aguas profundas y alejadas de la costa (≥ 50 m de profundidad y ≥ 10 km de la costa).
- **Corrección múltiple:** Benjamini-Hochberg (q < 0.05).
- **Permutaciones:** por bloques de años completos (10,000) e IC95 % por bootstrap de años.
- **Errores estándar:** Newey-West con 12 rezagos.
- **Reproducibilidad:** semilla fija `SEED = 20261202` (`comun.py`). Versiones de paquetes en `salidas/versiones_paquetes.txt`.

Estado: **completo salvo el paso 5 del Análisis 1 (fenología con MODIS-Aqua de 8 días, R2022.0)**, que está pendiente porque
no se pudo descargar (ver «Pendiente»).

---

## 1. Fenología del florecimiento (GlobColour L3 diario → compuestos de 8 días)

**Método:**
- **Compuestos:** de 8 días, con la convención NASA (días julianos 1, 9, …, 361); los compuestos con cobertura < 20 % se tratan como faltantes.
- **Año fenológico:** de agosto a julio, etiquetado con el año del florecimiento.
- **Suavizado:** huecos de ≤ 2 compuestos rellenados y media móvil de 3 compuestos.
- **Métricas:** inicio y fin (mediana × 1.05; Siegel et al., 2002), día y magnitud del pico, duración, biomasa integrada y t15/t50/t85.
- **Pruebas:** Mann-Kendall modificado (Hamed y Rao) con pendiente de Sen, permutación 2003–2011 frente a 2013–2024 y Pettitt.
- **Corrección BH:** por versión y prueba, sobre todas las métricas × variables × dominios.

**Números para el manuscrito** (polígono, versión principal, 22 años fenológicos 2003–2024):

- **Lo que cae es la magnitud, no la fecha.** El pico de diatomeas bajó de 0.363 a 0.175 mg m⁻³ (−52 %; diferencia −0.188 mg m⁻³,
  IC95 % −0.255 a −0.118; q_perm = 0.003). La biomasa integrada del florecimiento bajó de 42.9 a 20.2 mg m⁻³ d (−53 %;
  −22.7, IC95 % −29.1 a −15.8; q_perm = 0.003). La tendencia de Sen del pico es −0.013 mg m⁻³ año⁻¹ (IC95 % −0.019 a
  −0.006; q_MK = 0.019). Pettitt ubica el cambio en el año fenológico 2013 para ambas métricas (p = 0.002–0.003), pero no
  supera BH (q = 0.066).
- **Ninguna métrica de fecha de las diatomeas cambió.** El inicio cambió −2.9 días (IC95 % −13.5 a +8.5), el día del pico +7.1 días
  (−15.9 a +33.9), la duración −0.9 días y el t50 −3.2 días (−10.0 a +3.9). En todas, q ≥ 0.75.
- **CHL total.** El inicio del florecimiento se adelanta 20.9 días entre periodos (IC95 % −39.3 a −5.6; p_perm = 0.031), pero
  no supera BH (q = 0.16). El fin se adelanta 12.2 días (p = 0.043; q = 0.20). Ninguna otra métrica de CHL cambia.
- **Por región.** La caída de la magnitud y de la biomasa de diatomeas aparece en las 5 bandas. Es mayor en Grandes Islas
  (biomasa −65.0 mg m⁻³ d, IC95 % −84.8 a −44.8; q = 0.003) y en el Alto Golfo (−35.9; q = 0.003), y menor en la Entrada
  (−10.9; q = 0.008). El único cambio de fecha con q < 0.05 está en el Alto Golfo: el t50 de CHL se adelanta 14.4 días
  (q = 0.003), el t15 9.8 días (q = 0.006) y el t50 de DIATO 11.2 días (q = 0.011).
- **Sensibilidades.**
  - Sin junio 2016–mayo 2018: la caída de la biomasa de diatomeas del polígono se mantiene (−20.2 mg m⁻³ d, IC95 % −26.4 a −13.5;
    q_perm = 0.012), igual que la del pico (−0.162; q = 0.020).
  - Con la máscara de aguas profundas: la caída se mantiene (biomasa −14.0, q = 0.012; pico −0.115, q = 0.033).
  - Los adelantos del Alto Golfo se mantienen en ambas versiones (q = 0.02–0.04), salvo el t50 de DIATO con la máscara
    profunda (q_perm = 0.055).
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
- **Dataset:** `cmems_mod_glo_bgc_my_0.25deg_P1M-m`, versión 202406, 1/4° mensual, 2000–2024.
- **Configuración:** PISCES forzado por la física FREEGLORYS2V4. **No asimila datos biogeoquímicos** (ficha del producto: "No data assimilation in this product"), así que es independiente del satélite.
- **Variables:** chl, no3, si, po4, phyc, nppv, fe y o2, entre 0 y 200 m (31 niveles). Descripción en `~/datos_revision/complementarios/pisces/variables_PISCES.md`.
- **Celdas por dominio:** 367 celdas de 1/4° en el polígono, 277 de ellas con dato a 147 m. Por banda: Alto Golfo 41 (9 con dato a 147 m), Grandes Islas 43 (33), Golfo central 76 (67), Golfo sur 109 (92), Entrada 98 (76). Con la máscara profunda: 276 (239).

**Variables derivadas:**
- NO₃ y Si en 0–50 y 50–150 m: medias ponderadas por el grosor de capa.
- Si:N en 50–150 m.
- Nitraclina: primera profundidad con NO₃ ≥ 1 µmol L⁻¹.

**Números para el manuscrito** (polígono; diferencia 2013–2024 menos 2003–2011 y escalón forzado en noviembre de 2012):

| Variable | 2003–2011 | 2013–2024 | Escalón nov-2012 (IC95 %) | q (permutación) |
|---|---|---|---|---|
| NO₃ 50–150 m (µmol L⁻¹) | 4.21 | 3.20 | −0.95 (−1.32 a −0.57) | 0.004 |
| Si:N 50–150 m | 2.79 | 3.80 | +0.97 (+0.48 a +1.47) | 0.008 |
| Nitraclina (m) | 67.9 | 74.8 | +6.5 (+3.5 a +9.5) | 0.004 |
| NO₃ 0–50 m (µmol L⁻¹) | 0.13 | 0.06 | −0.07 (−0.14 a −0.01) | 0.058 |
| Si 50–150 m (µmol L⁻¹) | 11.6 | 11.9 | +0.40 (−0.97 a +1.77) | 0.60 |
| PO₄ 50–150 m (µmol L⁻¹) | 1.75 | 1.85 | +0.10 (−0.03 a +0.24) | 0.18 |

- El NO₃ de 50–150 m disminuye y la nitraclina se hace más profunda alrededor de 2012. Pettitt los ubica en marzo y en agosto
  de 2012. El Si no cambia, así que el aumento de Si:N se debe a la caída del NO₃.
- Con la máscara de aguas profundas se obtiene lo mismo: NO₃ −0.92 (q = 0.005), Si:N +0.80 (q = 0.007), nitraclina +6.9 m (q = 0.005).
- Por región, el NO₃ de 50–150 m baja en Grandes Islas (−1.30; q = 0.004), en el Golfo central (−1.38; q = 0.004) y en el
  Golfo sur (−0.85; q = 0.014) y en la Entrada (−0.59; q = 0.046). En las dos primeras, Pettitt lo ubica en 2011. La nitraclina
  se hace más profunda en 3 de las 5 bandas (Golfo central, Golfo sur y Entrada; +6.3 a +9.1 m; q = 0.004); en Grandes Islas
  sube 7.8 m, pero no es significativo (q = 0.14).
- **Correlaciones con desfase de 0–6 meses** (anomalías mensuales; el nutriente adelanta a log₁₀ DIATO; grados de libertad
  efectivos de Pyper y Peterman):
  - En el polígono ninguna supera BH. La más alta es NO₃ 50–150 m con 6 meses de desfase: r = 0.55, n_eff = 10, q = 0.34.
  - Solo en la Entrada hay correlaciones con q < 0.05: NO₃ 0–50 m r = 0.48 (q = 0.007), Si 50–150 m r = 0.54 (q = 0.025) y
    nitraclina r = −0.49 (q = 0.029).
- **Regresión múltiple** (anomalías mensuales de log₁₀ DIATO ~ NO₃ 50–150 + Si:N + TSM + capa de mezcla, estandarizadas;
  Newey-West, 12 rezagos; n = 270 meses): R² = 0.37, frente a 0.10 con solo TSM en la misma muestra (la referencia del
  manuscrito es 0.12). Coeficientes: NO₃ +0.084 por DE (IC95 % +0.015 a +0.154; q = 0.028) y TSM −0.076 (q < 0.001); Si:N y
  capa de mezcla no son significativos.
  - Sin 2016–2018: R² = 0.46 frente a 0.13; NO₃ +0.051 (q = 0.057).
  - Con la máscara profunda: R² = 0.29 frente a 0.11; NO₃ +0.083 (q = 0.009).
  - Por región, NO₃ es significativo en 4 de las 5 bandas, todas salvo el Alto Golfo.
- **GAM** (mgcv, k = 4, REML):
  - Devianza explicada: 45.5 % (R² ajustado 0.44), frente a 10.7 % con solo TSM. Sin 2016–2018: 48.0 % frente a 13.4 %. Con la máscara profunda: 33.8 % frente a 11.4 %.
  - Suavizadores (versión principal): NO₃ edf 2.85, p < 0.001; TSM edf 2.34, p < 0.001; capa de mezcla edf 2.25, p < 0.001; Si:N edf 1.0, p = 0.018.
  - **Con autocorrelación AR(1) en los residuos** (gamm, φ = 0.83), solo la TSM sigue siendo significativa (p < 0.001). Para el NO₃, p = 0.099 (sin 2016–2018 p = 0.070; con la máscara profunda p = 0.028).
- **Validación de la clorofila de PISCES: FALLA.**
  - La clorofila superficial de PISCES tiene el ciclo estacional invertido frente a GlobColour (r = −0.55; máximo en julio, frente a marzo en las observaciones). Lo mismo frente a MODIS (r = −0.56).
  - Las anomalías no se correlacionan (r = 0.05 con GlobColour; r = −0.02 con MODIS).
  - La media es 6 veces menor (0.16 frente a 1.06 mg m⁻³).
  - PISCES no reproduce el escalón de noviembre de 2012 en su propia clorofila (Pettitt abril de 2019) ni en phyc (q = 0.34).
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

## 3. Cambio de régimen multivariado (2003–2024)

**Matriz anual, por año fenológico y por año calendario (25 variables en la versión principal):**
- **Biota:** CHL de GlobColour y de MODIS (mensual R2022.0); DIATO, HAPTO y DINO.
- **Fenología:** inicio, día del pico, duración y t50 de CHL y de DIATO.
- **Física:** TSM, días de ola de calor marina, transporte de Ekman, capa de mezcla y estratificación.
- **Nutrientes PISCES:** NO₃, Si y Si:N en 50–150 m.
- **Índices:** Niño 3.4, PDO, NPGO y PMM.

Todas las variables están estandarizadas. Las clorofitas solo entran en la versión `con_GREEN`.

**Métodos:**
- ACP.
- CONISS (rioja), con el número de grupos por vara quebrada.
- STARS (L = 5, p = 0.10, Huber H = 1, preblanqueo IP4) sobre PC1, PC2 y cada variable. Los cambios en 2021–2024 se marcan como provisionales y no se cuentan.

**Números para el manuscrito** (versión principal, año fenológico):

- **ACP.** PC1 explica el 32 % y PC2 el 17 % (el 30 % y el 18 % en año calendario).
  - PC1 opone la clorofila (CHL_MODIS +0.84, t50 de CHL +0.84, CHL_GC +0.80) a la física cálida (TSM −0.81, Niño 3.4 −0.79, días de ola de calor −0.76, PDO −0.73).
  - PC2 opone DINO (+0.86), Si:N (+0.77) y HAPTO (+0.63) a NPGO (−0.76), DIATO (−0.54) y NO₃ 50–150 (−0.49). PC2 es la tendencia monótona del final de la serie: pasa de alrededor de −1.5 en 2003–2012 a más de +2.5 desde 2019.
- **STARS.**
  - PC1 cambia en 2013 (RSI 0.22; −5.5 DE; q = 0.039) y regresa en 2017 (RSI 0.11; q = 0.057). El periodo 2013–2016 corresponde al calentamiento de 2014–2016, con el mínimo en 2016.
  - PC2 cambia en 2018 (RSI 0.28; +4.0 DE; q < 0.001).
  - En el año calendario se obtiene lo mismo: PC1 en 2013 y 2017, PC2 en 2018.
- **CONISS.** Ninguna partición supera a la vara quebrada (1 grupo en todas las versiones). Como referencia, el corte en 2 grupos cae en 2017 y el de 3 grupos en 2013 y 2017.
- **Cambios en 2011–2013.** En la versión principal cambian **3 de 25 variables** por año fenológico: CHL_GC (2013, −0.97 DE),
  DIATO (2013, −1.66 DE) y Si 50–150 (2013, −1.30 DE). Por año calendario cambian **5 de 25**: CHL_GC 2013, DIATO 2012,
  HAPTO 2012, CHL_MODIS 2013 y PMM 2013 (+1.21 DE). El NO₃ de 50–150 m cambia en 2009 (−1.93 DE), no en 2012.
- **Cambios en 2016 y 2018.** En 2016 no cambia ninguna variable. En 2018 cambia 1 por año fenológico (DINO, +1.95 DE) y ninguna
  por año calendario; ahí DINO y HAPTO cambian en 2017.
- **Sin las variables de PFT** (18 variables): cambian 2 de 18 en 2011–2013 por año fenológico (CHL_GC y Si 50–150) y 3 de 18 por
  año calendario (CHL_GC, CHL_MODIS y PMM). PC1 cambia en 2013 y 2017 solo por año calendario.
- **Otras versiones:**
  - Sin 2016–2018: 1 a 2 variables cambian en 2011–2013 y PC1 no tiene cambios.
  - Con la máscara profunda: 2 a 4 variables.
  - Con clorofitas: 3 a 5 variables.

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
1. En PISCES, una fuente independiente sin asimilación, el NO₃ de 50–150 m baja alrededor de 1 µmol L⁻¹ (−24 %) y la nitraclina se
   hace unos 7 m más profunda. Pettitt los ubica en 2012 y el resultado se mantiene con la máscara de aguas profundas y en 4 de las 5
   bandas.
2. La respuesta de las diatomeas es de magnitud (−52 % en el pico y −53 % en la biomasa integrada), no de fecha. Eso es lo
   esperable si baja la cantidad de nutriente suministrado y no el momento de la mezcla invernal.
3. Agregar NO₃ y Si:N a la TSM triplica la varianza explicada de las anomalías mensuales de diatomeas (R² de 0.10 a 0.37; devianza
   del GAM de 10.7 % a 45.5 %). El coeficiente del NO₃ es positivo y significativo con Newey-West (q = 0.028) y en 4 de las 5 bandas.

**La contradicen o la debilitan:**
1. Si:N **aumenta** (de 2.8 a 3.8). Una pérdida de diatomeas por limitación de sílice no tiene apoyo. Si el mecanismo fuera de
   nutrientes, sería por nitrógeno.
2. PISCES no reproduce la respuesta biológica: su clorofila no tiene el escalón de 2012 y tiene el ciclo estacional invertido.
   El modelo no muestra que su propia caída de NO₃ baje el fitoplancton.
3. En el polígono, ninguna correlación con desfase supera BH (n_eff ≈ 10–30). Con autocorrelación AR(1) en el GAM, el
   suavizador del NO₃ deja de ser significativo (p = 0.099) y solo la TSM se mantiene.
4. STARS ubica el cambio del NO₃ en 2009, no en 2012–2013. Solo 3 de 25 variables (5 de 25 en año calendario) cambian en
   2011–2013, y CONISS no apoya ninguna zonación. Es más un cambio de la biota que un cambio de régimen del sistema.

**Sin resolver:**
1. Si la caída del NO₃ subsuperficial de PISCES es real: aquí no hay validación con nutrientes in situ, y la clorofila del modelo
   falla.
2. Qué la causa: el hundimiento de la nitraclina coincide con el calentamiento de 2014–2016, pero empieza antes (2011–2012).
3. Las pruebas de periodo y los IC de la caída de diatomeas se mantienen sin 2016–2018. Pettitt da 2013 en todas las versiones,
   pero ninguna supera BH.
4. Si la fenología de CHL con MODIS-Aqua de 8 días coincide con la de GlobColour (pendiente; ver abajo).
5. Los adelantos del florecimiento en el Alto Golfo (t50 de CHL −14 días): son robustos, pero esa región tiene solo 9 celdas de
   PISCES con dato a 147 m. Los valores de Si:N del Alto Golfo y de Grandes Islas (> 20 después de 2016) no son confiables.

---

## 5. Limitaciones

- **Resolución de PISCES (1/4°).** Es 6 veces más gruesa que el satélite. Las bandas someras, sobre todo el Alto Golfo, tienen pocas celdas
  con columna de 150 m. Las islas y los umbrales del golfo no se resuelven.
- **Cobertura de los compuestos de 8 días.** El producto L3 de GlobColour está interpolado y tiene una cobertura alta: de 91 % a
  100 % en promedio por dominio. La regla del 20 % solo elimina 3 compuestos de DIATO (Entrada, Entrada con máscara profunda y Golfo
  central, antes de julio de 2002). Las métricas heredan la interpolación del producto; no son observaciones de 8 días libres de nubes.
- **Años para STARS y CONISS.** n = 22 años. Con L = 5, STARS solo detecta regímenes de ≥ 5 años y no puede confirmar cambios
  en 2021–2024 (se marcan como provisionales). El preblanqueo IP4 con tan pocos años es inestable: ρ va de 0.02 a 0.89 según
  la serie. Las pruebas de Welch entre regímenes son anticonservadoras.
- **Mann-Kendall en la malla de 8 días.** Las métricas de fecha tienen muchos empates (múltiplos de 8 días). En 2 combinaciones la
  varianza de Hamed-Rao no es válida y se usa la de Mann-Kendall original (columna `metodo_MK`).
- **Pettitt sobre series mensuales (Análisis 2).** Con autocorrelación es anticonservador: da q ≈ 0 en casi todas las variables. Para
  la inferencia se usan el escalón con permutación de bloques y la diferencia de periodos con permutación de años.
- **Nutrientes de un modelo sin validar** in situ, y clorofila de PISCES que falla la validación (ver el Análisis 2).
- **MODIS mensual** termina en octubre de 2024. En el Análisis 3, el año 2024 de CHL_MODIS se calcula con 9 meses (media de anomalías).

---

## 6. Pendiente: fenología con MODIS-Aqua de 8 días (R2022.0)

No se pudo descargar. El ERDDAP de NOAA PFEG (`erdMH1chla8day_R2022SQ`, en coastwatch y upwell) devolvió 404 durante toda la
sesión del 2 de diciembre de 2026 (catálogo en reconstrucción). La copia de PIFSC es la versión 2018.0 y termina en mayo de 2022, así que no cumple
el encargo y se descartó. Todo está listo para cuando haya datos:

```bash
python3 00_descargas.py modis8d   # o descarga directa de OB.DAAC con credenciales de NASA Earthdata
python3 01c_compuestos_modis.py   # compuestos MODIS sobre las mismas máscaras (malla común de 1/24°)
python3 01b_fenologia.py          # agrega la versión "MODIS" y A1_concordancia_GlobColour_MODIS.csv
python3 03_regimen.py             # sin cambios esperados (usa MODIS mensual), se reejecuta por consistencia
```

---

## 7. Reproducción

Entorno:
- **Python:** venv `opp_reanalisis` (Python 3.10).
- **R:** 4.5.2, con mgcv y rioja.

Datos:
- Datos crudos e intermedios fuera del repositorio:
  - GlobColour diario: `data/raw/pft_golfo_california_2000_2024.nc`.
  - Máscaras y series de la revisión: `~/datos_revision/derivados`.
  - Descargas de este análisis: `~/datos_revision/complementarios`.
- Rutas configurables en `comun.py` (variable de entorno `OPP_DATA`).

Orden de ejecución:
1. `00_descargas.py pisces | indices | catalogo | modis8d`: PISCES y su ficha, NPGO y PMM, MODIS de 8 días.
2. `01a_compuestos_8d.py`: compuestos de 8 días de CHL y DIATO de GlobColour.
3. `01c_compuestos_modis.py`: compuestos MODIS (pendiente).
4. `01b_fenologia.py`: Análisis 1.
5. `02_nutrientes_pisces.py`: Análisis 2; llama a `02_gam.R`.
6. `03_regimen.py`: Análisis 3; llama a `03_coniss.R`.

Fuentes de los índices:
- NPGO: o3d.org.
- PMM: aos.wisc.edu.
- Niño 3.4 y PDO: las de la revisión mayor.

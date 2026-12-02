# Comparación Golfo de California vs. Pacífico costero (Baja California)

Mismos datos (Copernicus-GlobColour L3 diario, 4 km) y mismos métodos que la serie de cuenca del
manuscrito, aplicados a una franja costera del Pacífico frente a Baja California.

## Dominios

| Dominio | Definición |
|---|---|
| `golfo` | Polígono del Golfo de California (`regionmarinamx.shp`; 13,928 píxeles), misma función que `src/pipeline/preprocess_pft_data.py` |
| `pacifico_costero` | Píxeles oceánicos a ≤ 100 km (gran círculo) de la costa continental, al oeste de la península, entre 23.0 y 30.0° N. La tierra se deriva de los propios datos (sin dato válido de CHL en todo 2010); las islas no cuentan como costa. Al norte de ~30° N la franja quedaría truncada por el borde del recuadro de descarga (117° O) |

## Orden de ejecución (desde la raíz del repositorio)

```bash
R=data/raw/pft_golfo_california_2000_2024.nc
# 1. Máscaras (golfo y franja del Pacífico) en la malla del archivo diario
python3 manuscript/pacifico/mascara_pacifico_costero.py --raw $R --dist-km 100 --lat-min 23.0 --lat-max 30.0
# 2. Series mensuales de ambos dominios en una sola pasada; la del golfo se compara con la serie oficial del polígono
python3 manuscript/pacifico/preprocess_dominios.py --raw $R \
    --mascaras-nc manuscript/pacifico/salidas/mascaras/mascaras_dominios.nc \
    --mascaras golfo pacifico_costero --control data/processed/pft_monthly_statistics_poligono.nc
# 3. Comparación (composición, quinquenios, escalones, STL, tendencias HAC, coherencia, climatología y figuras)
python3 manuscript/pacifico/comparar_golfo_pacifico.py \
    --golfo data/processed/pft_monthly_statistics_poligono.nc \
    --pacifico data/processed/pft_monthly_statistics_pacifico_costero.nc
# 4. Mismos análisis de la revisión sobre la serie del Pacífico
P=data/processed/pft_monthly_statistics_pacifico_costero.nc
python3 manuscript/reanalysis/serie_cuenca.py --nc $P --etiqueta pacifico_costero
python3 manuscript/reanalysis/granger_revision.py --pft $P --indices data/raw --ref-validacion "" --out manuscript/pacifico/salidas/granger
python3 manuscript/reanalysis/hmm_semillas.py --pft $P --fig-actual no_existe.png --out manuscript/pacifico/salidas/hmm --forzar-figura
python3 manuscript/reanalysis/enso_fases.py --pft $P --nino data/raw/nino34.long.anom.csv --out manuscript/pacifico/salidas/enso
```

`preprocess_dominios.py` reproduce exactamente (diferencia 0) la serie de `preprocess_pft_data.py` cuando se le da
la máscara `golfo`; esa es la verificación del paso 2.

`--ref-validacion ""` y `--fig-actual no_existe.png` evitan que esos scripts comparen con resultados de la serie original del golfo.

# Experimentos de meses de entrenamiento (DMEyF, competencia 02)

Plantilla para comparar **qué meses usar para entrenar** un LightGBM de churn bancario. Cada experimento es un yaml con una receta de meses; un único notebook la optimiza con Optuna, la reentrena con varias semillas y la mide en un mes de test fijo, así todos los experimentos se comparan contra la misma vara.

**Modelos para producción (Competencia 02):** ver [MODELOS_PRODUCCION.md](MODELOS_PRODUCCION.md).

## Diseño

Cada receta se aplica dos veces, con la ventana corrida dos meses:

| Etapa | Train | Mide en |
|---|---|---|
| Optimización (Optuna, 50 trials) | `meses_train` | `mes_validacion` (AUC, early stopping) |
| Test (5 semillas) | `meses_train` + 2 meses | `mes_validacion` + 2 meses = 201910 |

- **Target:** se entrena con BAJA+1 y BAJA+2 como positivos, pero el AUC de validación y test se mide con **BAJA+2 contra el resto**, que es lo que el negocio puede retener.
- **Features:** lag y delta 1 y 2 de todas las variables, solo sobre 2019. El lag queda NULL si el cliente faltó el mes anterior.
- **Ganancia (informativa):** +1.072.500 por BAJA+2 estimulado, −27.500 por cualquier otro.
- Los meses de test se **deducen** del yaml, así que no se pueden desalinear.

## Estructura

```
configs/                   un yaml por experimento
baseline.ipynb             FE + Optuna + reentreno + test; corre el yaml de CONFIG
curva_ganancia.ipynb       ganancia por corte en test: boxplot por semilla y mediana
exportar_formato_comun.py  exporta un experimento a los 4 CSV del formato común del grupo
medir_reentreno.py         cronometra el reentreno final de experimentos ya corridos
data/                      (no versionado) dataset crudo y el parquet con lags
resultados/                (no versionado) una carpeta por corrida + resumen.csv
```

## Cómo usarla

1. **Entorno** (Python 3.10):
   ```
   pip install -r requirements.txt
   ```
2. **Datos:** copiar el dataset de la cátedra a `data/competencia_02.parquet`, o apuntar a otra ruta con la variable de entorno `DATASET_CRUDO`. La primera corrida genera `data/competencia_02_lags.parquet` (~7 min) y las siguientes lo reutilizan.
3. **Correr un experimento:** abrir `baseline.ipynb` y cambiar `CONFIG` en la celda 1, o desde la consola (PowerShell):
   ```
   $env:CONFIG='configs/h1_ultimo_mes.yaml'; jupyter nbconvert --to notebook --execute baseline.ipynb --output resultados/h1_ultimo_mes_ejecutado.ipynb
   ```
   Cada corrida escribe `resultados/<fecha>_<hora>_<nombre>/` con el config, los trials, la importancia de variables, `resultado.json` y `predicciones_test.parquet` (una probabilidad por semilla), y agrega una fila a `resultados/resumen.csv`.
4. **Comparar:** en `curva_ganancia.ipynb` poner los experimentos a comparar en `EXPERIMENTOS` (nombre del yaml → etiqueta y color).
5. **Experimentos en fila y comparación desde la consola:**
   - `sh correr.sh h6_rotas_a_nulo h9_baja3` corre varios yaml uno detrás del otro. Siempre devuelve exit 0, así que para saber si una corrida falló hay que mirar la salida.
   - `python comparar.py <base> <otros...>` compara con la regla de los incrementales (+2M de ganancia de zona sin perder más de 0,001 de AUC), usando solo las semillas de test que tienen todos.
   - `python semillerio.py <nombre>` mide cuánto rinde promediar 1, 5, 10, 20 y 30 semillas.
   - El detalle de los experimentos incrementales está en `REPORTE_incrementales.md`.

## Agregar una hipótesis

Crear un yaml nuevo en `configs/`:

```yaml
nombre: h4_mi_hipotesis
pregunta: Qué se quiere probar y por qué.
meses_train: [201903, 201904, 201905, 201906]
mes_validacion: 201908
recencia: false      # true: el mes k de n pesa k/n en el entrenamiento
```

Opciones del yaml que se pueden sumar. Todas tienen un default que deja el experimento igual que antes:

| Clave | Qué hace |
|---|---|
| `undersampling: 0.1` | Deja todas las bajas y el 10% de CONTINUA, que pasan a pesar 1/0,1 |
| `rotas_a_nulo: true` | Pone en NULL las variables que valen 0 para todos los clientes de un mes, junto con sus lags y deltas |
| `baja3: true` | Suma BAJA+3 como positiva. No se marca en el último mes de train, porque ahí todavía no se conoce |
| `pesos_optuna: [BAJA+3]` | Optuna elige el peso de esas clases, entre 0 y 1 |
| `fe_tarjetas`, `fe_relativos` | Features de Visa+Master y cambios relativos |
| `drift_psi: 0.2` | Saca las features con PSI mayor a 0,2 entre el reentreno y el mes de test |
| `epic: {semillerio: 32, maldicion: 3}` | Receta Epic de la cátedra: semillerío de modelos chiquitos dentro de Optuna |
| `trials`, `semillas_test`, `semilla_optuna` | Trials de Optuna, semillas de test y semilla del sampler |
| `imputar: ridge` o `imputar: indicadores` | Ridge iterativo más indicadores de ausencia, o solo los indicadores. Se ajusta con el train |
| `meses_retrain: [...]` | Pisa la ventana de reentreno, que por defecto es la de train corrida 2 meses |
| `hiperparametros: {...}` y `pesos_clase: {...}` | Hiperparámetros fijos: no corre Optuna |
| `semilla_undersampling: N` | Semilla del sorteo de CONTINUA. Por defecto, la de siempre |
| `undersampling_por_semilla: true` | Cada semilla del ensamble entrena con su propia muestra de CONTINUA |

El último mes de train tiene que estar a 2 meses de validación, y validación + 2 no puede pasar de 201910 (el último mes de 2019 con clase completa). El notebook lo verifica con asserts.

## Hipótesis incluidas

| Config | Idea |
|---|---|
| `baseline` | 4 meses (201903–201906), valida en 201908 |
| `h1_ultimo_mes` | Solo el último mes: si el drift pesa más que el volumen, rinde igual o mejor |
| `h2_seis_meses` | 6 meses en vez de 4: más historia, aunque 201901–201902 tengan lags incompletos |
| `h3_recencia` | Los 4 meses del baseline con peso lineal creciente (0,25 / 0,5 / 0,75 / 1) |

## Reproducibilidad

- `num_threads` fijo en 16 y `deterministic=True`: con otra cantidad de hilos los árboles pueden cambiar. Si tu máquina tiene otra cantidad, cambialo en `PARAMS_FIJOS`, sabiendo que los resultados no van a coincidir bit a bit con los de otra máquina.
- Las filas se leen siempre ordenadas por `foto_mes, numero_de_cliente`, porque LightGBM depende del orden.
- `numero_de_cliente` no se puede pasar a float32: llega a ~71 millones y float32 solo representa enteros exactos hasta 16.777.216, así que algunos ids colisionan.

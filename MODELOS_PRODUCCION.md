# Modelos para producción: especificación (7/12/2026)

Esta es la definición cerrada de los dos modelos que salen de los experimentos de este repo, para implementarlos en el pipeline mes a mes de Competencia 02. Por qué es así cada decisión está en [REPORTE_incrementales.md](REPORTE_incrementales.md).

**Nombres:**
- **CAMPEON** = H2c-US: 6 meses.
- **RETADOR** = H9-US: 4 meses.

"US" quiere decir **una muestra de CONTINUA por semilla**.

---

## 1. Qué hace el pipeline cada mes M

Se entra con los datos hasta M, y la clase completa llega hasta M-2.

1. **Features:** armar las features de todos los meses necesarios: los de train y M (sección 3).
2. **Entrenar y predecir:** entrenar CAMPEON y RETADOR, y que **los dos** predigan M. Cada uno es un ensamble de 10 modelos y su predicción es el promedio de las 10 probabilidades.
3. **Guardar:** guardar las predicciones de los dos para M, con `numero_de_cliente` y la probabilidad, aunque solo se entregue una.
4. **Elegir el modelo:** calcular la ganancia real en **M-2** de las predicciones que cada modelo guardó cuando predijo M-2 (sección 5). Predice M el CAMPEON, salvo que el RETADOR le haya ganado en M-2 por **más del 4%**.
   - Los primeros dos meses no hay M-2 evaluable, así que entrega el CAMPEON.
5. **Entregar:** con la predicción elegida, ordenar por probabilidad y enviar los primeros N (sección 6).

No hace falta entrenar nada extra para evaluar M-2: alcanza con las predicciones guardadas.

## 2. Los dos modelos

| | **CAMPEON (H2c-US)** | **RETADOR (H9-US)** |
|---|---|---|
| Meses de train para predecir M | **6: de M-7 a M-2** | **4: de M-5 a M-2** |
| Recencia: peso del mes k (1 el más viejo, n el último) | k/6 | k/4 |
| Peso de BAJA+3 | 0.8158505151677845 | 0.9131583744378526 |
| `num_leaves` | 126 | 70 |
| `learning_rate` | 0.02520337259601186 | 0.010849128286090911 |
| `min_data_in_leaf` | 376 | 185 |
| `feature_fraction` | 0.7581327907193326 | 0.4235928022637684 |
| `bagging_fraction` | 0.9123127545801368 | 0.8885046244983263 |
| `num_iterations` (fijo, sin early stopping) | 261 | 599 |
| Tiempo de 10 modelos (VM c2d-32, 16 hilos) | ~5 min | ~4 min |
| Ganancia en 201910 (ensamble, zona 3000–5000) | 294,4 | 294,8 |

**Común a los dos:**
- **Positivas:** BAJA+1, BAJA+2 y BAJA+3 (y = 1). Negativas: CONTINUA (y = 0).
- **Undersampling:** todas las positivas y el **10% de CONTINUA**. Cada CONTINUA que queda pesa 10.
- **Peso de cada fila:** `recencia(mes) × (10 si CONTINUA) × (peso_B3 si BAJA+3)`. Los factores que no corresponden valen 1.
- **Parámetros fijos de LightGBM:**
  ```python
  {'objective': 'binary', 'verbose': -1, 'bagging_freq': 1,
   'deterministic': True, 'force_row_wise': True, 'num_threads': 16}
  # lgb.Dataset(..., params={'feature_pre_filter': False}); max_bin por defecto (255)
  ```
- **Versiones:** LightGBM 4.7.0 de conda-forge, que es el env `dmeyf-cp02`. Con estas versiones la VM reproduce los resultados de la PC exactamente.
- **Hiperparámetros fijos:** no se re-optimizan mes a mes, porque Optuna no entra en los 15 min.

## 3. Datos y features

1. **Orden:** leer los meses ordenados por `foto_mes, numero_de_cliente`. LightGBM depende del orden, y el sorteo del undersampling también.
2. **Lags y deltas:**
   - Son de orden 1 y 2, para **todas** las variables crudas: `v_lag_1`, `v_lag_2`, `v_delta_1 = v - v_lag_1` y `v_delta_2 = v - v_lag_2`.
   - El lag de orden k existe solo si el cliente tiene el registro exactamente k meses antes. Si faltó un mes, el lag queda NULL y no se trae el dato de un mes anterior.
   - Se calculan con `dense_rank(foto_mes)` y el chequeo `lag(t, k) = t - k`.
3. **No son features:** `numero_de_cliente`, `foto_mes` y `clase_ternaria`.
4. **Variables rotas a NULL:**
   - Para cada mes m y cada variable cruda v, si v vale 0 o NULL para **todos** los clientes de m, v está rota en m.
   - En m se ponen en NaN `v`, `v_delta_1` y `v_delta_2`.
   - En m+1 se ponen en NaN `v_lag_1` y `v_delta_1`.
   - En m+2 se ponen en NaN `v_lag_2` y `v_delta_2`.
   - Se aplica a todos los meses, **incluido M**: solo mira features, no la clase.
5. **Tipos:** las features en float32. `numero_de_cliente` no, porque en float32 colisiona arriba de 16,7M.
6. **NULL:** no se imputan. LightGBM los maneja solo; imputar con Ridge perdió 7M.

## 4. Entrenamiento de un modelo (uno de los dos, mes M)

```python
SEMILLAS = [100019 + i for i in range(10)]
meses = [M-7 ... M-2]                       # CAMPEON; RETADOR: [M-5 ... M-2]

df = leer(meses)                             # con features, rotas a NULL, ordenado
# BAJA+3: CONTINUA del mes m que en m+1 es BAJA+2. No se marca en el ultimo mes (M-2),
# porque su BAJA+3 depende de la clase de M-1, que todavia no esta completa
for m in meses[:-1]:
    df.loc[(foto_mes == m) & (clase == 'CONTINUA') & (cliente es BAJA+2 en m+1), 'clase'] = 'BAJA+3'

recencia = {m: (k + 1) / len(meses) for k, m in enumerate(sorted(meses))}
probas = []
for s in SEMILLAS:
    # Una muestra de CONTINUA distinta para cada semilla
    azar = np.random.default_rng(s).random(len(df))
    d = df[(df.clase != 'CONTINUA') | (azar < 0.1)]
    y = d.clase.isin(['BAJA+1', 'BAJA+2', 'BAJA+3'])
    w = d.foto_mes.map(recencia) * np.where(d.clase == 'CONTINUA', 10, 1) \
        * np.where(d.clase == 'BAJA+3', PESO_B3, 1)
    modelo = lgb.train({**FIJOS, **HIPER, 'seed': s}, lgb.Dataset(X(d), y, weight=w))
    probas.append(modelo.predict(X(mes_M)))
proba_M = np.mean(probas, axis=0)
```

**Detalles que cambian el resultado:**
- El sorteo es `default_rng(s).random(len(df))` sobre **todas** las filas de la ventana, ya ordenadas y con BAJA+3 marcada. Las positivas se quedan siempre, salga lo que salga.
- La semilla del sorteo y la de LightGBM son la misma: de 100019 a 100028.
- Con esto, el modelo de la semilla 100019 del CAMPEON en 201910 es exactamente `h2c_us_semilla`.

## 5. Ganancia y evaluación en M-2

- **Ganancia:** ordenar por probabilidad y, sobre los N primeros, sumar **+1.072.500 por cada BAJA+2** y **−27.500 por cada uno que no lo sea**. BAJA+1 y BAJA+3 cuentan como "no".
- **Comparación en M-2:**
  - Usar la misma regla de corte para los dos modelos, la de la sección 6.
  - Para que el corte no la vuelva ruidosa, conviene comparar también el promedio de la ganancia en la zona de cortes de 3.000 a 5.000, en pasos de 250. Es la métrica con la que se eligieron los modelos.
- **Regla de cambio:** el RETADOR predice M solo si `ganancia_RETADOR(M-2) > 1.04 × ganancia_CAMPEON(M-2)`.
- **Margen:** el 4% son unos 11–12M. En 201910 los dos modelos están a 0,4M, así que en la práctica el CAMPEON casi nunca cambia. El cambio solo pasa si en algún mes el RETADOR gana claramente, y es justo lo que se busca.

## 6. Corte (cuántos enviar)

- **Meseta de 201910:** la ganancia es plana entre 3.000 y 5.000 envíos, sobre ~135.600 clientes. El máximo de los ensambles está en ~3.900 para RETADOR y ~4.200 para CAMPEON.
- **Recomendación:** enviar **4.000**, el centro de la meseta.
  - Si el pipeline ya tiene su propia lógica de corte, como el centro de la meseta medido en M-2, usar esa.
  - Como el tamaño de cada mes cambia, también se puede expresar como proporción: 4.000 / 135.600 ≈ 3%.
- **Salvedad:** esto es una recomendación, no se optimizó. En la competencia 01 el corte resultó ser una meseta, no una palanca.

## 7. Qué NO hacer

Todo esto se probó y perdió ganancia:
- Peso de BAJA+1 distinto de 1.
- Features de tarjetas Visa+Master.
- Cambios relativos.
- Sacar features por PSI.
- Receta Epic.
- Undersampling del 5% o del 20%.
- Imputar con Ridge.
- Indicadores de ausencia.
- Reentrenar con 7 meses.

Ocho meses empata con 6, pero los hiperparámetros se eligieron para 6.

**No usar una única muestra de CONTINUA para las 10 semillas.** El resultado depende de la suerte de esa muestra: ±1,6M por corrida, y −4M en promedio en el ensamble.

## 8. Cómo verificar la implementación

Con la ventana de 201910 (train de 201903 a 201908 para CAMPEON y de 201905 a 201908 para RETADOR, predicción de 201910), el pipeline tiene que reproducir los ensambles de este repo:
- **Configs:** `configs/h2c_us_semilla.yaml` y `configs/h9_us_semilla.yaml`.
- **CAMPEON:** zona 294,4, ganancia máxima 301,3, AUC del ensamble 0,9249.
- **RETADOR:** zona 294,8, ganancia máxima 302,5, AUC del ensamble 0,9239.
- **AUC por semilla:** el de la semilla 100019 de CAMPEON tiene que dar 0,92514, igual que `h2c_fijo`, porque la primera semilla usa la misma muestra.

Si no coincide exacto, revisar en este orden:
1. Orden de filas.
2. Lags con el chequeo de mes consecutivo.
3. Rotas a NULL.
4. Marcado de BAJA+3 (no se marca el último mes).
5. Sorteo del undersampling.
6. Versión y build de LightGBM.

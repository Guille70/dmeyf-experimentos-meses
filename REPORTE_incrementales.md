# Experimentos incrementales — 6/12/2026

Todos los experimentos usan el mismo diseño:
- **Optimización:** Optuna con 50 trials, entrena en 201903–201906 y mide el AUC en 201908.
- **Test:** reentrena en 201905–201908, mide en 201910 y promedia 5 semillas.

Cada paso agrega una sola cosa sobre la base vigente.

**Regla de decisión** (`comparar.py`):
- **Ganancia de zona:** para cada semilla se promedia la ganancia en los cortes de 3000 a 5000 envíos, de 250 en 250. Después se toma la mediana entre las 5 semillas.
- **Se queda** si mejora la ganancia de zona en al menos 2M y el AUC no cae más de 0,001.

## Resultados (test 201910, mediana de 5 semillas, ganancia en millones)

| Experimento | Qué agrega | Ganancia zona | Ganancia @4000 | Ganancia máx | Mejor corte | AUC | Optuna (min) | Decisión |
|---|---|---|---|---|---|---|---|---|
| baseline | 4 meses sin pesos | 287,5 | 290,4 | 292,7 | 4126 | 0,9222 | 243 | referencia |
| H3 | recencia k/n | 282,3 | 282,7 | 289,8 | 4382 | 0,9241 | 60 | referencia |
| **H4** | H3 + undersampling del 10% de CONTINUA | 281,7 | 286,0 | 287,5 | 3827 | **0,9245** | **26** | base inicial (elegida por vos) |
| H5 | H4 + peso de BAJA+1 en Optuna | 281,2 | 284,9 | 287,5 | 3724 | 0,9245 | 46 | ❌ −0,5M |
| **H6** | H4 + variables rotas a NULL | **288,7** | 288,2 | **293,9** | 4138 | 0,9224 | 32 | ✅ +7,0M (ver aviso) |
| H7 | H6 + features de tarjetas Visa+Master | 277,8 | 278,3 | 283,7 | 4432 | 0,9211 | 43 | ❌ −10,9M |
| H8 | H6 + cambios relativos (delta / (\|v\|+\|lag\|)) | 281,6 | 282,7 | 289,5 | 4746 | 0,9217 | 86 | ❌ −7,1M |

Ganancia de zona por semilla:
- **H4:** 282,3 / 283,9 / 281,7 / 281,6 / 281,1
- **H6:** 287,5 / 288,7 / 289,1 / 287,6 / 289,3. Las 5 semillas de H6 superan a la mejor de H4.

## Qué hizo cada paso

- **H5, peso de BAJA+1 en Optuna:** el peso se samplea por trial entre 0 y 1, y Optuna eligió 0,51. Así no mejora, aunque en Zulip el grupo de Targets había reportado una mejora.
- **H6, variables rotas a NULL:**
  - **Qué hace:** si una variable es 0 o NULL para todos los clientes de un mes, en ese mes se pone en NaN. También se ponen en NaN sus lags y deltas de los 2 meses siguientes, porque quedan contaminados.
  - **Cuántas hay:** en 201910 hay 14 rotas, entre ellas mrentabilidad, mcomisiones, márgenes, descuentos de tarjeta y chomebanking_transacciones. En 201905 hay 9.
  - **Cómo se implementó:** la función se llama `poner_rotas_en_nulo` y se activa con `rotas_a_nulo: true`.
- **H7, Visa + Master:**
  - **Qué agrega:** sumas de saldo, consumos, límite, pago, etc., ratios saldo/límite y pago/saldo, y el máximo de delinquency y status. Se calculan también sobre los lags.
  - **Resultado:** empeora claramente.
  - **Cómo se activa:** `fe_tarjetas: true`.
- **H8, cambios relativos:**
  - **Qué agrega:** `delta / (|v| + |lag|)` para cada variable, con lag 1 y 2. Son unas 300 columnas más.
  - **Resultado:** empeora. Además, Optuna tarda casi 3 veces más.
  - **Cómo se activa:** `fe_relativos: true`.

## Avisos para leer esto con cuidado

1. **H6 viola la regla del AUC.**
   - **El número:** el AUC cae 0,0021, el doble del límite que habíamos fijado.
   - **Por qué igual la dejé como base:** la ganancia, que es lo que se evalúa, sube 7M con las 5 semillas por encima, y la máxima supera incluso al baseline.
   - **Si preferís respetar la regla:** la base vuelve a ser H4 y H7/H8 habría que correrlos sobre H4.
   - **Actualización tras las réplicas:** el AUC de H4 solo cae 0,0024 al cambiar la semilla de Optuna, así que la caída de H6 no es significativa.
2. **AUC y ganancia no van de la mano.**
   - **Qué se ve:** el baseline sin pesos tiene el peor AUC (0,9222) y una de las mejores ganancias de zona (287,5). H4 tiene el mejor AUC y la peor ganancia.
   - **Lectura posible:** recencia y undersampling ordenan mejor en general, pero no en el tope de la lista, que es lo que se cobra.
   - **Implicancia:** decidir por AUC nos habría llevado a H4.
3. **Ruido de Optuna.**
   - **El riesgo:** cada experimento tiene una sola corrida de Optuna. En Zulip, el grupo de Sampling midió entre 2,4 y 4,7M de ruido entre corridas, lo cual es comparable a nuestro umbral de 2M.
   - **Cómo se mide:** con las réplicas de abajo.
4. **201910 ya no es test.** Al decidir cada paso mirando 201910, el número de la base ganadora es optimista.

## Réplicas con otra semilla de Optuna (200003)

| Experimento | Ganancia zona | Ganancia @4000 | Ganancia máx | AUC | Optuna (min) | Zona por semilla |
|---|---|---|---|---|---|---|
| H4 (semilla original) | 281,7 | 286,0 | 287,5 | 0,9245 | 26 | 282,3 / 283,9 / 281,7 / 281,6 / 281,1 |
| H4 réplica | 279,3 | 280,5 | 283,1 | 0,9221 | 71 | 279,3 / 280,3 / 279,3 / 277,7 / 278,8 |
| H6 (semilla original) | 288,7 | 288,2 | 293,9 | 0,9224 | 32 | 287,5 / 288,7 / 289,1 / 287,6 / 289,3 |
| H6 réplica | 286,7 | 288,2 | 290,8 | 0,9219 | 58 | 287,1 / 286,6 / 286,7 / 284,4 / 287,0 |

**Conclusión: la mejora de H6 es real.**
- **Con la misma semilla de Optuna:** H6 le gana a H4 por **+7,0M** con la semilla original y por **+7,5M** con la réplica.
- **Las 10 corridas de H6** superan a las 10 de H4.
- **Ruido de Optuna:** cambiar solo la semilla del sampler movió la ganancia de zona 2,4M en H4 y 2,0M en H6. Es del orden del umbral de 2M, igual que lo reportado en Zulip.
- **Implicancia para la regla:** una diferencia menor a ~3M con una sola corrida no se distingue del ruido. Por eso H5 (−0,5M) y H3 frente a H4 (+0,6M) son empates.
- **AUC:** también se mueve con la semilla. H4 pasó de 0,9245 a 0,9221, una caída del tamaño de la que tuvo H6. Esto debilita el aviso 1: la caída de AUC de H6 está dentro del ruido.

## Cambios de código (sin commitear)

- **`baseline.ipynb`:**
  - **Lectura:** lee los features como float32. Hizo falta porque con 4 meses en float64 se quedaba sin memoria.
  - **Opciones nuevas:** se activan con claves del yaml que tienen un default, así que los configs viejos corren igual que antes:
    - `undersampling`
    - `pesos_optuna`
    - `rotas_a_nulo`
    - `fe_tarjetas`
    - `fe_relativos`
    - `semilla_optuna`
  - **`resultado.json`:** ahora guarda también el config y los pesos de clase.
- **`configs/`:** se agregaron los yaml de H4 a H8 y de las dos réplicas.
- **`comparar.py`:** imprime la tabla de comparación y la decisión.
- **`correr.sh`:** corre varios configs en secuencia. Ojo: siempre devuelve exit 0, así que para saber si una corrida falló hay que mirar la salida.

## Próximos pasos sugeridos

- **Peso de BAJA+3:** es lo que mejor le funcionó al grupo de Targets, con peso 0,75. Hay que construir la clase BAJA+3 en el dataset.
- **Sacar variables con PSI alto entre train y 201910.** Lo propusieron en Zulip, pero nadie lo probó.
- **Imputar missings con Ridge** (IterativeImputer + BayesianRidge). Es caro en tiempo.
- **Más trials de Optuna.** Si las réplicas muestran mucho ruido, conviene subir los trials o promediar varias corridas antes de decidir diferencias chicas.

---

# Noche del 6 al 7/12: autoresearch (en curso)

## Cambios de método

- **Comparación apareada:** `comparar.py` ahora compara solo las semillas de test que tienen todos los experimentos. Así la diferencia entre dos experimentos no queda mezclada con la suerte de cada semilla.
- **10 semillas de test:** desde H11, cada experimento usa 10 semillas de test (`semillas_test: 10`).
- **Determinismo verificado:** volví a correr H6 y salieron exactamente los mismos hiperparámetros y las mismas 5 primeras semillas.
- **Opciones nuevas del yaml:**
  - `baja3`: suma la clase BAJA+3.
  - `drift_psi`: saca las features con PSI alto.
  - `trials`: cantidad de trials de Optuna.
  - `semillas_test`: cantidad de semillas de test.
  - `epic`: aplica la receta de la cátedra.

## Semillerío: H6 con 30 semillas (`semillerio.py h6_semillas30`)

| Semillas promediadas | Ensambles | Ganancia zona media | Desvío | AUC |
|---|---|---|---|---|
| 1 | 30 | 285,8 | 2,56 | 0,9219 |
| 5 | 6 | 287,3 | 1,75 | 0,9227 |
| 10 | 3 | 287,6 | 1,91 | 0,9228 |
| 20 | 1 | 288,0 | — | 0,9229 |
| 30 | 1 | 287,8 | — | 0,9229 |

- **Cuánto rinde:** promediar semillas suma unos +2M. La mejora se satura entre 10 y 20 semillas.
- **Desvío entre semillas:** un modelo solo tiene un desvío de 2,6M. Con 5 semillas, la mediana tiene un error de unos ±1,4M.
- **Las 5 semillas originales tuvieron suerte:** con 30 semillas, la mediana de H6 es 286,4 y no 288,7. Es otra razón para comparar siempre con las mismas semillas.

## Experimentos

| Exp | Qué agrega | Delta zona apareado | Decisión |
|---|---|---|---|
| H9 | H6 + BAJA+3 positiva con peso de Optuna (eligió 0,91). El último mes de train no se marca, porque su BAJA+3 todavía no se conoce | +1,1M (5 semillas) | dudoso: se repite con 10 semillas |
| H10 | H6 sin las 104 features con PSI > 0,2 entre el reentreno y 201910 | −2,8M (AUC +0,0014) | ❌ |
| H9 con 10 semillas | igual que H9 | **+2,4M** apareado: 9 de 10 semillas mejoran y el AUC sube 0,0006. Con un ensamble de 10 semillas da 290,0 contra 287,6 | ✅ **nueva base** |
| H2b (rama H2) | los 6 meses de H2 con la receta de H6 | −1,0M contra H6 | ❌ pero la rama sigue: H2c = H2b + BAJA+3 |
| H11 Epic | H9 con la receta Epic de la cátedra: semillerío de 32 modelos chiquitos dentro de Optuna, que maximiza la ganancia (lr 0,22, hessian 51) | −2,8M (AUC **+0,0024**, el mejor AUC de todos; Optuna tarda 23 min) | ❌ |
| H12 | H9 + peso de BAJA+1 elegido por Optuna (B+1 0,92, B+3 0,59) | −1,5M (con ensamble de 10 semillas da +1,1M) | ❌ |
| H13 | H9 con undersampling del 5% | −1,3M (Optuna tarda 20 min) | ❌ |
| **H2c** (rama H2) | los 6 meses + receta de H6 + BAJA+3 (B+3 0,82) | **+2,6M** contra H9, AUC +0,0010. Con ensamble de 10 semillas: **294,4** | ✅ **nueva base** |
| H2c réplica | H2c con otra semilla de Optuna (200003) | +0,1M contra H2c, y +2,75M contra H9 | ✅ **la mejora de H2c es robusta** |
| H14 | H2c sin recencia | +1,0M, AUC +0,0005. Con ensamble de 10 semillas da **295,4**, el mejor | empate: queda H2c por la regla, pero es candidata |
| H15 | H2c con undersampling del 20% | −2,5M, AUC −0,0027, Optuna tarda 146 min | ❌ el 10% es el punto justo (el 5% y el 20% pierden) |

## Resumen de la noche

Camino ganador: **H6 → H9 (+ BAJA+3) → H2c (6 meses + BAJA+3)**.

| | H6 | H9 | H2c |
|---|---|---|---|
| Ganancia de zona, 10 semillas apareadas | 287,4 | 289,9 | 292,5 |
| Ensamble de 10 semillas | 287,6 | 290,0 | 294,4 |
| Ganancia máxima | 293,2 | 295,6 | 298,3 |

- **Mejora total:** H2c le gana +5,1M a H6, con 10 semillas apareadas.
- **Contra el baseline original:** son unos +5–7M.

**Lo que no funcionó:**
- Peso de BAJA+1, que se probó dos veces.
- Features de tarjetas y cambios relativos.
- Sacar features por PSI.
- Undersampling del 5%.
- Receta Epic.

**Lecciones para Competencia 02:**
- BAJA+3 con un peso de ~0,8 suma. En el último mes de train no se puede marcar, porque su BAJA+3 todavía no se conoce.
- Más historia (6 meses) suma cuando va junto con BAJA+3.
- El semillerío de 10 a 20 semillas suma unos 2M.
- Hay que comparar con las mismas semillas: el ruido de una semilla sola es de unos 2,5M.

## Tiempos de reentreno de los candidatos (7/12)

Medido con `medir_reentreno.py --semillas 3`, en esta PC con 16 hilos. Son solo tiempos de reentreno: los hiperparámetros quedan fijos y no se corre Optuna. "Dataset" es la lectura, las transformaciones y el binning, y se paga una vez por mes.

| Candidato | Filas | Árboles × hojas | Dataset | Por semilla | 10 semillas | 20 semillas | Ganancia zona (mediana / ensamble de 10) |
|---|---|---|---|---|---|---|---|
| H2c (6 meses) | 86.547 | 261 × 126 | 0,48 min | 1,23 min | 12,8 min | 25,1 min | 292,5 / 294,4 |
| H9 (4 meses) | 57.936 | 599 × 70 | 0,24 min | 0,58 min | 6,0 min | 11,8 min | 289,9 / 290,0 |
| H13 (H9 con undersampling 5%) | 32.516 | 744 × 115 | 0,21 min | 0,36 min | 3,8 min | 7,4 min | 288,6 / 289,9 |
| H11 Epic (cada semilla = 32 modelos) | 57.936 | 32 × 32 | 0,20 min | 0,53 min | 5,5 min | — | 287,0 / 287,0 |

## Decisión para Competencia 02 (7/12)

- **Campeón:** H2c con un ensamble de 10 semillas: las probabilidades se promedian. Usa 6 meses, recencia, undersampling del 10%, variables rotas a NULL y BAJA+3 con peso de Optuna (~0,8). Reentrenarlo tarda unos 12,8 min.
- **Retador:** H9 con un ensamble de 10 semillas. Es la misma receta con 4 meses, y reentrenarlo tarda unos 6 min.
- **Regla:**
  - Cada mes, cuando se conoce la clase de M-2, se compara la ganancia real que tuvieron en M-2 las predicciones guardadas de cada modelo.
  - El retador pasa a predecir M solo si le gana al campeón por más del 4%.
  - El retador tiene que predecir todos los meses en paralelo, aunque no se use.
- **Presupuesto:** reentrenar los dos lleva unos 19 min por mes en esta PC. Escala con la cantidad de filas.
- **Mezclar campeón y retador no conviene.** En 201910, promediando los ensambles de 10 semillas:

  | Modelo | Ganancia zona | Ganancia máx | AUC |
  |---|---|---|---|
  | H2c | 294,4 | 298,9 | 0,9246 |
  | H9 | 290,0 | 296,0 | 0,9231 |
  | H2c + H9, promedio de probabilidades | 293,6 | 298,2 | 0,9244 |
  | H2c + H9, promedio de rankings | 292,8 | 298,9 | 0,9244 |

  La mezcla rinde menos que H2c solo.

## H16: imputación con Ridge e indicadores de ausencia (7/12)

**Por qué:** el grupo Missings midió +5,2M por semilla al imputar con Ridge iterativo frente a dejar los NaN (p Holm ≈ 1e-4), y su ensamble pasó de 287 a 297. Lo probamos sobre H9, porque reentrena rápido.

**Implementación (`imputar:` en el yaml):**
- `ridge`: `IterativeImputer(BayesianRidge, n_nearest_features=20, max_iter=5, add_indicator=True)`, más un indicador `<var>_na` por cada variable con NULL.
- `indicadores`: deja los NULL y solo agrega los indicadores.
- El imputador se ajusta con el train y se aplica igual a validación y test.
- Los datos se estandarizan y se acotan al rango visto en train. Sin eso, BayesianRidge se desborda con montos de hasta ~1e8 y devuelve NaN.
- El ajuste tarda ~3,5 min sobre 57k filas.

**Resultados** (10 semillas pareadas, test 201910):

| Experimento | Ganancia zona | Δ zona | AUC | Δ AUC | Ensamble 10: zona / máx / AUC | Decisión |
|---|---|---|---|---|---|---|
| H9 (base) | 289,9 | — | 0,9226 | — | 290,0 / 296,0 / 0,9231 | base |
| H16b: solo indicadores | 289,4 | −0,4 | 0,9224 | −0,0002 | — | se descarta |
| H16a: Ridge + indicadores | 282,6 | **−7,2** | 0,9231 | +0,0005 | 284,3 / 294,9 / 0,9239 | se descarta |

**Lectura:**
- **Ridge sube un poco el AUC pero baja la ganancia en 7M**, y pierde en las 10 semillas. Mejora el orden en la zona media, pero empeora justo arriba del corte, que es donde se gana. El mejor corte pasa de ~3.700 a ~4.300.
- **Hipótesis 1, NaN estructurales:** muchos NULL son estructurales. Por ejemplo, `Visa_Finiciomora` es NULL cuando el cliente no tiene mora o no tiene tarjeta. Ridge les inventa un valor, y los indicadores casi no se usan: aportan el 0,5% del gain y ninguno está en el top 50. Con `feature_fraction` 0,30 el indicador rara vez cae en el mismo árbol que su variable, así que se pierde el "no tiene".
- **Hipótesis 2, base distinta:** la base del grupo no es la nuestra. Nosotros ya tenemos variables rotas a NULL, BAJA+3 y undersampling. Lo que a ellos les sumó puede estar cubierto, o chocar con eso.
- **Conclusión:** queda fuera de H2c y H9. Si se retoma, conviene imputar solo las variables rotas, donde el NULL sí es un dato que no vino, y dejar los NULL estructurales para LightGBM.

## H17: H2c reentrenado con 7 y 8 meses (7/12, en la VM de GCP)

**Por qué:** pasar de 4 a 6 meses sumó, así que probamos si más historia sigue sumando.
- Con datos solo de 2019 no se puede optimizar con 8 meses: la ventana tendría que empezar en 201811.
- Por eso se reentrena H2c con sus **hiperparámetros fijos**, sin Optuna, y lo único que cambia es la ventana de reentreno.

**Opciones nuevas en el yaml:**
- `meses_retrain`: pisa la ventana corrida.
- `hiperparametros` y `pesos_clase`: saltean Optuna.

**Dónde corrió:** en `dmeyf-cp02-c2d`, en `~/dmeyf-experimentos-meses`, con el env `experimentos` (copia de `dmeyf-cp02` más optuna y nbconvert) y 16 hilos. El parquet de lags es el mismo de esta PC (md5 verificado). **`h2c_fijo` reproduce H2c exactamente:** mismo AUC en las 10 semillas, misma ganancia máxima y mismo corte. Tarda 4 min en lugar de 13.

**Resultados** (10 semillas pareadas contra `h2c_fijo`):

| Exp | Meses de reentreno | Filas | Ganancia zona | Δ | AUC | Ensamble de 10: zona / máx / AUC | Decisión |
|---|---|---|---|---|---|---|---|
| h2c_fijo | 6 (201903–08) | 86.547 | 292,5 | — | 0,9236 | 294,4 / 298,9 / 0,9246 | base |
| H17a | 7 (201902–08) | 101.072 | 283,2 | **−9,3** | 0,9229 | 284,8 / 290,8 / 0,9237 | ❌ |
| H17b | 8 (201901–08) | 115.413 | 289,9 | −2,6 | 0,9242 | 292,0 / 298,8 / 0,9252 | ❌ |
| H17c | 8, con min_data_in_leaf 501 | 115.413 | 290,6 | −1,8 | 0,9245 | 291,5 / 295,7 / 0,9252 | ❌ |

**Lectura:**
- **Más meses suben el AUC pero no la ganancia en la zona.** Seis meses sigue siendo lo mejor.
- **Siete meses pierde 9M en las 10 semillas, y ocho pierde mucho menos.** Que no sea monótono es raro. Una explicación posible es el undersampling: la muestra del 10% de CONTINUA se sortea sobre todas las filas, así que cambiar la ventana cambia qué CONTINUA quedan. Ese ruido nunca se midió.
- **Salvedades:**
  - Los hiperparámetros se eligieron para 6 meses.
  - 201901 no tiene lags y 201902 no tiene lag 2.
  - Con más historia y re-optimizando, como en la competencia con 2 años de datos, el resultado podría ser otro.

## Ruido del undersampling (7/12, VM)

**Qué se midió:** H2c con hiperparámetros fijos, corrido 6 veces. Lo único que cambia es la muestra del 10% de CONTINUA: la semilla de siempre (100019) y cinco nuevas (`semilla_undersampling` de 200001 a 200005). Cada corrida usa las mismas 10 semillas de LightGBM.

| Muestra | Ganancia zona (mediana de 10) | Ensamble de 10 | AUC |
|---|---|---|---|
| 100019 (la de siempre) | **292,5** | **294,4** | 0,9236 |
| 200001 | 288,3 | 289,8 | 0,9233 |
| 200002 | 289,3 | 292,0 | 0,9224 |
| 200003 | 288,0 | 289,3 | 0,9229 |
| 200004 | 289,4 | 292,8 | 0,9242 |
| 200005 | 288,8 | 288,9 | 0,9233 |
| **Media ± desvío** | **289,4 ± 1,6** | **291,2 ± 2,1** | |

**Hallazgos:**
1. **La muestra de siempre fue la más afortunada de las 6.** Con una muestra típica, H2c rinde unos 289,4 y no 292,5. Las ganancias de 2–3M de pasos anteriores (H9 +2,4, H2c +2,6) están dentro de este ruido. El salto de H6 (+7M) no.
2. **Revisión de H17:**
   - Ocho meses (289,9) empata con la media de H2c: es un empate, no una pérdida.
   - Siete meses (283,2) queda por debajo de las 6 muestras: sí pierde.
3. **Ensamblar muestras distintas suma unos +4M y estabiliza mucho.** Se compararon dos ensambles de 6 modelos:
   - Con la misma muestra y 6 semillas da 290,6 ± 2,2.
   - Con 6 muestras distintas, un modelo por muestra, da **294,7 ± 0,8**.
   - Con 60 modelos (6 muestras × 10 semillas) da 294,8: se satura con unas 6 muestras.
   - Salvedad: todo se midió en 201910, que también es el mes donde se toman las decisiones.

**Implicancia para el pipeline:** en el ensamble, cada semilla tendría que usar su propia muestra de CONTINUA. Cuesta rearmar el dataset una vez por semilla (~0,5 min en la PC, menos en la VM). Falta confirmarlo con una corrida directa de H2c y H9 así.

### Confirmación directa: una muestra de CONTINUA por semilla (`undersampling_por_semilla: true`)

En el ensamble de 10, la semilla i usa su propia muestra del 10% de CONTINUA, con semilla de undersampling 100019+i. La primera usa la muestra de siempre. Los hiperparámetros quedan fijos. `h9_fijo` reproduce H9 exactamente.

| Exp | Ensamble de 10: zona | Ganancia máx | AUC | Tiempo en la VM |
|---|---|---|---|---|
| h2c_fijo (una sola muestra, la afortunada) | 294,4 | 298,9 | 0,9246 | 4,0 min |
| **h2c_us_semilla** | **294,4** | **301,3** | 0,9249 | 5,1 min |
| h9_fijo (una sola muestra) | 290,0 | 296,0 | 0,9231 | 3,2 min |
| **h9_us_semilla** | **294,8** | **302,5** | 0,9239 | 4,0 min |

**Lectura:**
- **Lo que hay que mirar es el ensamble.** La mediana de los modelos individuales no cambia, porque cada modelo sigue teniendo su propio ruido.
- **H2c:** con una muestra por semilla iguala a la muestra afortunada (294,4), cuando con una muestra típica daba ~291,2. Además sube la ganancia máxima.
- **H9:** sube +4,8M (290,0 → 294,8) y **queda empatado con H2c**, con la mitad del costo.
- **Recomendación para el pipeline:** usar `undersampling_por_semilla` en los dos modelos. Con esto, la ventaja de H2c sobre H9 desaparece en 201910.

## Contraste con 2020 en el pipeline (8/12)

El pipeline corrió los seis meses de 2020 con H2c-US y H9-US, y los comparó con la corrida anterior, que usaba los modelos A y B previos a estos experimentos.

**Resultado:**
- **Los modelos nuevos no son peores.** Con el N elegido en cada mes, la ganancia total de 201911 a 202004 es prácticamente igual: H2c-US 1370,6M contra 1374,2M del A anterior, y H9-US 1359,4M contra 1359,2M del B anterior.
- **El AUC es algo mejor** en 4 de 6 meses para H2c-US y en 5 de 6 para H9-US.
- **La mejora de 201910 (+5–7M) no aparece en 2020.**

**Por qué:**
- **El diseño de cada experimento está bien.** Optuna valida en 201908 y el test reentrena con 201905–201908 y mide en 201910.
- **El problema es dónde se decidió.** Cada paso se decidió mirando 201910. Con unas quince variantes comparadas contra el mismo mes, un umbral de 2M y un ruido de 2 a 5M entre corridas, algunas "mejoras" son variantes a las que les tocó un buen 201910.
- **Por eso el número del ganador en 201910 es optimista.** Es el aviso del punto 4 de arriba: 201910 dejó de ser test.

**Lección para la próxima:** decidir cada paso en un mes y guardar otro sin mirar para confirmar una sola vez al final. Por ejemplo, decidir en 201909 y confirmar en 201910.

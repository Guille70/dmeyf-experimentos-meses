"""Exporta un experimento de resultados/ al formato comun del grupo (los 4 CSV que lee z807).

Lee predicciones_test.parquet (una probabilidad por semilla) y replica los calculos de
z803: semillerio = promedio de las semillas, ganancia con umbral 0.025, cortes fijos,
mejor corte y curva de ganancia acumulada hasta 20.000 clientes. Todo contra BAJA+2.

uso: python exportar_formato_comun.py <carpeta_en_resultados> <nombre_experimento>
ej.: python exportar_formato_comun.py 20261117_014702_h3_recencia H03_ValB2
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

GANANCIA_ACIERTO = 1_072_500
COSTO_ESTIMULO = 27_500
UMBRAL = 0.025
LIMITE = 20_000
CORTES = np.arange(2000, 8001, 500)
DIR_SALIDA = Path('resultados/formato_comun')

carpeta, experimento = Path('resultados') / sys.argv[1], sys.argv[2]
pred = pd.read_parquet(carpeta / 'predicciones_test.parquet')
clase = pred['clase_ternaria'].to_numpy()
y_b2 = (clase == 'BAJA+2').astype(int)
ganancia = np.where(clase == 'BAJA+2', GANANCIA_ACIERTO, -COSTO_ESTIMULO)

cols_semilla = [c for c in pred.columns if c.startswith('proba_')]
modelos = [(c.removeprefix('proba_'), pred[c].to_numpy()) for c in cols_semilla]
modelos.append(('semillerio', pred[cols_semilla].mean(axis=1).to_numpy()))

test, cortes, mejorN, curvas = [], [], [], []
for modelo, p in modelos:
    acum = np.cumsum(ganancia[np.argsort(p)[::-1]])       # mismo orden que z803
    mejor_n = int(np.argmax(acum[:LIMITE])) + 1
    test.append({'experimento': experimento, 'modelo': modelo,
                 'auc_test': roc_auc_score(y_b2, p), 'ganancia': ganancia[p >= UMBRAL].sum()})
    cortes.append(pd.DataFrame({'experimento': experimento, 'modelo': modelo, 'corte': CORTES,
                                'pct_clientes': CORTES / len(p) * 100, 'ganancia': acum[CORTES - 1]}))
    mejorN.append({'experimento': experimento, 'modelo': modelo, 'mejor_corte': mejor_n,
                   'pct_clientes': mejor_n / len(p) * 100, 'ganancia_maxima': acum[mejor_n - 1]})
    curvas.append(pd.DataFrame({'experimento': experimento, 'modelo': modelo,
                                'clientes': np.arange(1, LIMITE + 1), 'ganancia_acumulada': acum[:LIMITE]}))

DIR_SALIDA.mkdir(parents=True, exist_ok=True)
for tipo, df in [('test', pd.DataFrame(test)), ('cortes', pd.concat(cortes)),
                 ('mejorN', pd.DataFrame(mejorN)), ('curvas', pd.concat(curvas))]:
    df.to_csv(DIR_SALIDA / f'{experimento}_{tipo}.csv', index=False)
print(pd.DataFrame(test).to_string(index=False))
print(pd.DataFrame(mejorN).to_string(index=False))
print('Guardado en', DIR_SALIDA.resolve())

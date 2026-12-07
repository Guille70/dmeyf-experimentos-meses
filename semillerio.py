"""Cuanto rinde promediar semillas (semillerio) en un experimento corrido con muchas semillas de test.

Para cada tamano N arma ensambles con N semillas distintas (grupos disjuntos, todos los que entran)
y mide en 201910 la ganancia de zona (promedio de los cortes 3000..5000), la maxima y el AUC.
Con N=1 es lo que mide comparar.py; con N mas grande se ve cuanto sube y cuanto baja la dispersion.

uso: python semillerio.py <nombre> [N ...]      por defecto N = 1 5 10 20 30
"""
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from comparar import ZONA, GANANCIA_ACIERTO, COSTO_ESTIMULO, ultima

nombre, *tamanos = sys.argv[1:]
tamanos = [int(n) for n in tamanos] or [1, 5, 10, 20, 30]
pred = pd.read_parquet(ultima(nombre) / 'predicciones_test.parquet')
columnas = [c for c in pred.columns if c.startswith('proba_')]
ganancia = np.where(pred['clase_ternaria'] == 'BAJA+2', GANANCIA_ACIERTO, -COSTO_ESTIMULO)
y = (pred['clase_ternaria'] == 'BAJA+2').to_numpy()

filas = []
for n in tamanos:
    for g in range(len(columnas) // n):
        proba = pred[columnas[g * n:(g + 1) * n]].mean(axis=1).to_numpy()
        acum = np.cumsum(ganancia[np.argsort(proba, kind='stable')[::-1]])
        filas.append({'semillas': n, 'grupo': g, 'ganancia_zona': acum[ZONA - 1].mean() / 1e6,
                      'ganancia_max': acum.max() / 1e6, 'mejor_corte': acum.argmax() + 1,
                      'auc': roc_auc_score(y, proba)})
tabla = pd.DataFrame(filas)
resumen = tabla.groupby('semillas').agg(grupos=('grupo', 'size'),
                                        zona_media=('ganancia_zona', 'mean'), zona_desvio=('ganancia_zona', 'std'),
                                        zona_min=('ganancia_zona', 'min'), zona_max=('ganancia_zona', 'max'),
                                        max_media=('ganancia_max', 'mean'), auc_media=('auc', 'mean'))
print(f'{nombre}: {len(columnas)} semillas de test')
print(resumen.round(4).to_string())

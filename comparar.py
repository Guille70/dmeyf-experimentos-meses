"""Compara experimentos de resultados/ en 201910 con la regla de decision de los incrementales.

Metricas por semilla, y despues la mediana de las semillas de test que tienen todos los experimentos
comparados (comparacion apareada):
- ganancia_zona: promedio de la ganancia en los cortes 3000, 3250, ..., 5000. Es mas estable
  que un solo corte y cubre donde caen los optimos de todos los experimentos.
- ganancia_4000, ganancia_max, mejor_corte, auc

Regla: un paso se queda si la mediana de ganancia_zona sube al menos 2M contra la base y la
mediana del AUC no baja mas de 0.001.

uso: python comparar.py <nombre_base> <nombre> [<nombre> ...]   (nombres de los yaml)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

GANANCIA_ACIERTO, COSTO_ESTIMULO = 1_072_500, 27_500
ZONA = np.arange(3000, 5001, 250)
UMBRAL_GANANCIA, UMBRAL_AUC = 2.0, 0.001


def ultima(nombre):
    return sorted(d for d in Path('resultados').iterdir()
                  if d.is_dir() and d.name.split('_', 2)[-1] == nombre)[-1]


def semillas(nombre):
    return [c for c in pd.read_parquet(ultima(nombre) / 'predicciones_test.parquet').columns if c.startswith('proba_')]


def medir(nombre, comunes=None):
    '''Metricas por semilla. Con comunes, solo esas semillas: la comparacion queda apareada.'''
    carpeta = ultima(nombre)
    res = json.loads((carpeta / 'resultado.json').read_text(encoding='utf-8'))
    pred = pd.read_parquet(carpeta / 'predicciones_test.parquet')
    ganancia = np.where(pred['clase_ternaria'] == 'BAJA+2', GANANCIA_ACIERTO, -COSTO_ESTIMULO)
    filas = []
    for col, auc in zip([c for c in pred.columns if c.startswith('proba_')], res['auc_test_por_semilla']):
        if comunes is not None and col not in comunes:
            continue
        acum = np.cumsum(ganancia[np.argsort(pred[col].to_numpy(), kind='stable')[::-1]])
        filas.append({'ganancia_zona': acum[ZONA - 1].mean() / 1e6, 'ganancia_4000': acum[3999] / 1e6,
                      'ganancia_max': acum.max() / 1e6, 'mejor_corte': acum.argmax() + 1, 'auc': auc})
    fila = pd.DataFrame(filas).median().to_dict()
    fila.update(experimento=nombre, optuna_min=res['minutos_optimizacion'],
                zona_por_semilla=[round(f['ganancia_zona'], 1) for f in filas])
    return fila


if __name__ == '__main__':
    base, *otros = sys.argv[1:]
    # Solo las semillas de test que tienen todos: misma semilla, misma comparacion
    comunes = set.intersection(*[set(semillas(n)) for n in [base, *otros]])
    print(f'{len(comunes)} semillas de test en comun')
    tabla = pd.DataFrame([medir(n, comunes) for n in [base, *otros]]).set_index('experimento')
    ref = tabla.loc[base]
    tabla['delta_zona'] = tabla['ganancia_zona'] - ref['ganancia_zona']
    tabla['delta_auc'] = tabla['auc'] - ref['auc']
    tabla['decision'] = np.where((tabla['delta_zona'] >= UMBRAL_GANANCIA) & (tabla['delta_auc'] >= -UMBRAL_AUC),
                                 'SE QUEDA', 'se descarta')
    tabla.loc[base, 'decision'] = 'base'
    pd.set_option('display.width', 250)
    print(tabla.round(4).to_string())

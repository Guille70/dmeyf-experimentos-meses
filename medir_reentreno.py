"""Mide el tiempo del reentreno final de experimentos ya corridos, en esta maquina.

Reentrena cada semilla con los mejores_params guardados (sin Optuna), cronometra solo
lgb.train y guarda tiempos_reentreno.json en la carpeta del experimento. Verifica que el
AUC de cada semilla coincida con el guardado: si no coincide, no es el mismo modelo.
Corre un experimento por vez, para que no compitan por los hilos.

uso: python medir_reentreno.py <carpeta_resultado> [<carpeta_resultado> ...]
"""
import json
import os
import sys
import time
from pathlib import Path

import nbformat

DIR = Path(__file__).resolve().parent
os.chdir(DIR)
nb = nbformat.read('baseline.ipynb', as_version=4)
CELDAS = (2, 4, 6, 10)   # constantes, config, dataset (ya existe), funciones de carga

for nombre in sys.argv[1:]:
    carpeta = Path('resultados') / nombre
    res = json.loads((carpeta / 'resultado.json').read_text(encoding='utf-8'))
    os.environ['CONFIG'] = str(carpeta / 'config.yaml')
    g = {}
    for i in CELDAS:
        exec(nb.cells[i].source, g)
    exec('''
d_retrain = dataset_train(meses_retrain)
X_test, y_test = matriz(leer_meses([mes_test]), POSITIVAS_EVAL)
''', g)
    params = {**g['PARAMS_FIJOS'], **res['mejores_params']}
    # El binning queda fuera del cronometro, pero se construye con los mismos parametros que
    # en el notebook (incluida la primera semilla): LightGBM muestrea filas con esa semilla
    # para armar los bins, y con otra semilla el modelo ya no es el mismo
    g['d_retrain'].params.update({**params, 'seed': g['SEMILLA']})
    g['d_retrain'].construct()
    segundos, aucs = [], []
    for i in range(g['SEMILLAS_TEST']):
        inicio = time.perf_counter()
        modelo = g['lgb'].train({**params, 'seed': g['SEMILLA'] + i}, g['d_retrain'])
        segundos.append(time.perf_counter() - inicio)
        aucs.append(g['roc_auc_score'](g['y_test'], modelo.predict(g['X_test'])))
        print(f'{nombre} semilla {g["SEMILLA"] + i}: {segundos[-1]:.1f} s', flush=True)
    assert all(abs(a - b) < 1e-9 for a, b in zip(aucs, res['auc_test_por_semilla'])), 'AUC distinto al guardado'
    salida = {'segundos_por_semilla': segundos,
              'minutos_media': sum(segundos) / len(segundos) / 60,
              'num_threads': params['num_threads'],
              'filas_retrain': int(g['d_retrain'].num_data()),
              'num_iterations': res['mejores_params']['num_iterations']}
    (carpeta / 'tiempos_reentreno.json').write_text(json.dumps(salida, indent=2), encoding='utf-8')
    print(f'{nombre}: {salida["minutos_media"]:.2f} min por semilla', flush=True)

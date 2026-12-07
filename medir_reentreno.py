"""Mide el tiempo del reentreno final de experimentos ya corridos, en esta maquina.

Reentrena cada semilla con los mejores_params guardados (sin Optuna), cronometra solo
lgb.train y guarda tiempos_reentreno.json en la carpeta del experimento. Verifica que el
AUC de cada semilla coincida con el guardado: si no coincide, no es el mismo modelo.
Mide tambien la carga y armado del dataset de reentreno (lectura, transformaciones y binning),
que en un pipeline mensual se paga una vez por mes. Con la receta Epic cada semilla es un
semillerio entero. Corre un experimento por vez, para que no compitan por los hilos.

uso: python medir_reentreno.py [--semillas N] <carpeta_resultado> [<carpeta_resultado> ...]
     N semillas medidas por experimento (por defecto, todas las del experimento)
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

args = sys.argv[1:]
n_semillas = None
if args[:1] == ['--semillas']:
    n_semillas, args = int(args[1]), args[2:]

for nombre in args:
    carpeta = Path('resultados') / nombre
    res = json.loads((carpeta / 'resultado.json').read_text(encoding='utf-8'))
    os.environ['CONFIG'] = str(carpeta / 'config.yaml')
    g = {}
    for i in CELDAS:
        exec(nb.cells[i].source, g)
    # Receta Epic y semillerio: la parte de la celda de Optuna que define parametros y funciones
    exec(nb.cells[13].source.split('t0 = time.time()')[0], g)
    g['pesos_clase'] = res.get('pesos_clase', {})
    inicio = time.perf_counter()
    exec('d_retrain = dataset_train(meses_retrain); aplicar_pesos_clase(d_retrain, pesos_clase)', g)
    params = {**g['PARAMS_FIJOS'], **res['mejores_params']}
    # El binning entra en el tiempo del dataset, y se construye con los mismos parametros que
    # en el notebook (incluida la primera semilla): LightGBM muestrea filas con esa semilla
    # para armar los bins, y con otra semilla el modelo ya no es el mismo
    g['d_retrain'].params.update({**params, 'seed': g['SEMILLA']})
    g['d_retrain'].construct()
    segundos_dataset = time.perf_counter() - inicio
    exec('X_test, y_test = matriz(leer_meses([mes_test]), POSITIVAS_EVAL)', g)
    epic = g.get('EPIC')
    segundos, aucs = [], []
    for i in range(n_semillas or len(res['auc_test_por_semilla'])):
        semilla = g['SEMILLA'] + i
        inicio = time.perf_counter()
        if epic:
            proba, _ = g['semillerio'](params, g['d_retrain'], g['X_test'],
                                       [semilla * 1000 + j for j in range(epic['semillerio'])])
        else:
            proba = g['lgb'].train({**params, 'seed': semilla}, g['d_retrain']).predict(g['X_test'])
        segundos.append(time.perf_counter() - inicio)
        aucs.append(g['roc_auc_score'](g['y_test'], proba))
        print(f'{nombre} semilla {g["SEMILLA"] + i}: {segundos[-1]:.1f} s', flush=True)
    assert all(abs(a - b) < 1e-9 for a, b in zip(aucs, res['auc_test_por_semilla'])), 'AUC distinto al guardado'
    salida = {'segundos_dataset': segundos_dataset,
              'segundos_por_semilla': segundos,
              'minutos_media': sum(segundos) / len(segundos) / 60,
              'num_threads': params['num_threads'],
              'filas_retrain': int(g['d_retrain'].num_data()),
              'num_iterations': res['mejores_params']['num_iterations']}
    (carpeta / 'tiempos_reentreno.json').write_text(json.dumps(salida, indent=2), encoding='utf-8')
    print(f'{nombre}: dataset {segundos_dataset / 60:.2f} min, {salida["minutos_media"]:.2f} min por semilla', flush=True)

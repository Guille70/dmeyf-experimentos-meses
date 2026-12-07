#!/bin/sh
# Corre uno o mas experimentos en fila: sh correr.sh h5_peso_baja1 [h6_... ...]
# Interprete de Python: el del PATH, u otro con PY=/ruta/a/python sh correr.sh ...
PY=${PY:-python}
for n in "$@"; do
  echo "$(date '+%H:%M:%S') inicio $n"
  CONFIG=configs/$n.yaml PYTHONIOENCODING=utf-8 $PY -m nbconvert --to notebook --execute baseline.ipynb \
    --ExecutePreprocessor.timeout=-1 --output-dir resultados --output ${n}_ejecutado.ipynb 2>&1 | grep -E "Writing|Error" | tail -3 
  echo "$(date '+%H:%M:%S') fin $n"
done

#!/bin/sh
# Corre una prueba completa: los cuatro notebooks en fila, sin parar en los boxplots.
# 00_datos se saltea solo lo que ya existe en ../data (la primera vez baja y arma todo).
#   cd gtoyos && sh correr.sh configs/p01_Guishe.yaml
# Pensado para una VM, dentro de tmux: la corrida sigue aunque se corte la conexión.
# Si un notebook falla, frena ahí (no sigue con los otros) y sale con error.
# Los notebooks ejecutados, con su código, salidas y gráficos, quedan en resultados/<nombre>/.
# Al final (también si frenó) junta lo que corrió en resultados/<nombre>/<nombre>.html, sin código.
# Interprete de Python: el del PATH, u otro con PY=/ruta/a/python sh correr.sh ...
set -e
cd "$(dirname "$0")"

export CONFIG=${1:-configs/p01_Guishe.yaml}
PY=${PY:-python}
NOMBRE=$($PY -c "import yaml; print(yaml.safe_load(open('$CONFIG', encoding='utf-8'))['nombre'])")
SALIDA=resultados/$NOMBRE
mkdir -p "$SALIDA"

NOTEBOOKS="00_datos 01_optimizacion 02_boxplots 03_publico_privado"
ESTADO=0
for nb in $NOTEBOOKS; do
  echo "$(date '+%d/%m %H:%M:%S') inicio $nb ($NOMBRE)"
  rm -f "$SALIDA/${nb}_ejecutado.ipynb"     # que el html no muestre uno viejo
  PYTHONIOENCODING=utf-8 $PY -m nbconvert --to notebook --execute "$nb.ipynb" \
    --ExecutePreprocessor.timeout=-1 --output-dir "$SALIDA" --output "${nb}_ejecutado.ipynb" \
    || { ESTADO=1; echo "$(date '+%d/%m %H:%M:%S') FALLÓ $nb: frena acá"; break; }
  echo "$(date '+%d/%m %H:%M:%S') fin $nb"
done

PYTHONIOENCODING=utf-8 $PY herramientas/informe.py "$SALIDA" $NOTEBOOKS
if [ $ESTADO -eq 0 ]; then echo "Listo: $SALIDA"; fi
exit $ESTADO

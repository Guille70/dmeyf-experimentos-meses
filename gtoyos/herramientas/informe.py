"""Junta los notebooks ejecutados de una prueba en un solo <nombre>.html, sin el código.

    python herramientas/informe.py resultados/p01_Guishe 00_datos 01_optimizacion ...

Lee <carpeta>/<notebook>_ejecutado.ipynb de cada uno, en el orden dado, y escribe
<carpeta>/<nombre>.html (p. ej. p01_Guishe.html): títulos, tablas, mensajes y gráficos, todo dentro del archivo
(se abre con doble clic, sin Jupyter). Los que no estén (porque la corrida frenó antes)
se saltean con un aviso. El código queda en los notebooks ejecutados.
"""
import sys
from pathlib import Path

import nbformat
from nbconvert import HTMLExporter

carpeta, notebooks = Path(sys.argv[1]), sys.argv[2:]

informe = nbformat.v4.new_notebook()
for nb in notebooks:
    archivo = carpeta / f'{nb}_ejecutado.ipynb'
    if not archivo.exists():
        print(f'informe: falta {archivo}, se saltea')
        continue
    for i, celda in enumerate(nbformat.read(archivo, as_version=4).cells):
        celda['id'] = f'{nb}-{i:02d}'          # ids únicos entre notebooks
        informe.cells.append(celda)

exportador = HTMLExporter(exclude_input=True, exclude_input_prompt=True, exclude_output_prompt=True)
html, _ = exportador.from_notebook_node(informe, resources={'metadata': {'name': f'Informe {carpeta.name}'}})
(carpeta / f'{carpeta.name}.html').write_text(html, encoding='utf-8')
print(f'informe: {carpeta / f"{carpeta.name}.html"} ({len(html) / 1e6:.1f} MB)')

"""Funciones que usan los notebooks de gtoyos/.

Toda función que se use en más de un notebook va acá y se importa; nunca se copia.
"""
from pathlib import Path

import duckdb
import numpy as np
import yaml

# Ganancia de la cátedra: se cobra solo el BAJA+2 estimulado
GANANCIA_ACIERTO = 1_072_500
COSTO_ESTIMULO = 27_500

# Umbrales de variables rotas: los de config.yaml del pipeline (dmeyf-cp02, validacion:).
# Si el grupo los cambia allá, hay que cambiarlos acá
ROTA_NULOS_MIN = 0.999   # rota si al menos esta fracción es NA...
VACIA_EN_2019 = 0.95     # ...o si es constante, salvo que en 2019 ya fuera casi toda NA o cero


def sumar_meses(yyyymm, k):
    """yyyymm corrido k meses (k puede ser negativo). Ej.: sumar_meses(201901, -1) = 201812."""
    total = (yyyymm // 100) * 12 + yyyymm % 100 - 1 + k
    return (total // 12) * 100 + total % 12 + 1


def buscar_rotas(dataset, crudas, desde=201901, hasta=201912):
    """{mes: [variables rotas]} con el criterio del pipeline (validar._chequear_variables).

    Una variable está rota en un mes si:
    - tiene al menos ROTA_NULOS_MIN de NA, y en 2019 no solía estar vacía; o
    - es constante en todos los clientes (cualquier valor, no solo cero), y en 2019 solía
      tener varios valores y no estar casi toda en cero.
    "En 2019 solía" es la mediana de los meses desde..hasta, como vienen (sin neutralizar):
    así un mes roto de 2019 no vuelve "normal" una rotura.
    """
    exprs = ', '.join(f'''avg(("{c}" IS NULL)::int) AS "{c}__nulos",
                          avg(coalesce("{c}" = 0, false)::int) AS "{c}__ceros",
                          count(DISTINCT "{c}") AS "{c}__distintos"''' for c in crudas)
    por_mes = duckdb.sql(f'''SELECT foto_mes, {exprs} FROM read_parquet('{Path(dataset).as_posix()}')
                             WHERE foto_mes BETWEEN {desde} AND {hasta}
                             GROUP BY 1 ORDER BY 1''').df().set_index('foto_mes')
    ref = por_mes.median()
    rotas = {}
    for mes, f in por_mes.iterrows():
        rotas[int(mes)] = [
            c for c in crudas
            if (f[f'{c}__nulos'] >= ROTA_NULOS_MIN and ref[f'{c}__nulos'] < VACIA_EN_2019)
            or (f[f'{c}__distintos'] == 1 and ref[f'{c}__distintos'] > 1
                and ref[f'{c}__ceros'] < VACIA_EN_2019)]
    return rotas


def poner_rotas_en_nulo(df, rotas):
    """La variable rota a NA en su mes (con sus deltas), y su lag y delta en los dos meses
    siguientes. Da lo mismo que el pipeline, que neutraliza el crudo antes del FE y los lags
    y deltas heredan el NA. Modifica df y lo devuelve."""
    for mes, variables in rotas.items():
        for k, sufijos in [(0, ['', '_delta_1', '_delta_2']),
                           (1, ['_lag_1', '_delta_1']),
                           (2, ['_lag_2', '_delta_2'])]:
            filas = df['foto_mes'] == sumar_meses(mes, k)
            columnas = [v + s for v in variables for s in sufijos if v + s in df.columns]
            if filas.any() and columnas:
                df.loc[filas, columnas] = np.nan
    return df


def ganancia_acumulada(proba, clase):
    """Ganancia si se envía a los primeros 1, 2, 3... clientes ordenados por probabilidad
    (de mayor a menor). +GANANCIA_ACIERTO por BAJA+2, -COSTO_ESTIMULO por cualquier otro."""
    orden = np.argsort(-np.asarray(proba), kind='stable')
    ganancia = np.where(np.asarray(clase)[orden] == 'BAJA+2', GANANCIA_ACIERTO, -COSTO_ESTIMULO)
    return np.cumsum(ganancia)


def ganancia_zona(acumulada, desde, hasta, paso):
    """Promedio de la ganancia acumulada en los cortes desde, desde+paso, ..., hasta."""
    cortes = np.arange(desde, hasta + 1, paso)
    assert cortes[-1] <= len(acumulada), f'El corte {cortes[-1]} supera los {len(acumulada)} clientes'
    return float(np.mean(acumulada[cortes - 1]))


def carpeta_prueba(cfg, raiz='resultados'):
    """resultados/<nombre>, con una copia del yaml adentro.

    La crea si no existe. Si existe con la misma receta, la devuelve (así una corrida cortada
    retoma). Si existe con otra receta, frena: para una prueba nueva hay que cambiar `nombre`.
    """
    carpeta = Path(raiz) / cfg['nombre']
    copia = carpeta / 'config.yaml'
    if copia.exists():
        anterior = yaml.safe_load(copia.read_text(encoding='utf-8'))
        if anterior != cfg:
            distintas = sorted(k for k in set(anterior) | set(cfg) if anterior.get(k) != cfg.get(k))
            raise ValueError(f'{carpeta} ya existe con otra receta (cambian: {distintas}). '
                             'Para una prueba nueva, cambiar `nombre` en el yaml.')
    else:
        carpeta.mkdir(parents=True, exist_ok=True)
        copia.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding='utf-8')
    return carpeta

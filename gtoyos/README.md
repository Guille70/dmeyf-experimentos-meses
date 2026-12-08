# Pruebas de Guille: candidatos de Optuna con público/privado

Fork de `urbdaniel86/dmeyf-experimentos-meses`. Lo de Daniel queda intacto en la raíz;
todo lo mío está en `gtoyos/`, así *Sync fork* nunca da conflictos. Solo datos de 2019
(regla de la Competencia 02): 2020 no se usa para decidir nada.

**Objetivo:** en lugar de quedarse con el mejor trial de Optuna, pasar a test a los trials
empatados con el mejor y elegir entre ellos por ganancia, con un esquema público/privado.
El ganador va al pipeline (`dmeyf-cp02`) como un modelo nuevo.

## Diseño

1. **Datos:** 2019 con clase, lags y deltas 1 y 2. Las variables rotas pasan a NA con el
   criterio del pipeline (`validar._chequear_variables`): su lag y delta también.
2. **Receta:** 6 meses con recencia (el mes k de 6 pesa k/6), positivas BAJA+1 y BAJA+2,
   todas las bajas y el 10% de CONTINUA.
3. **Optuna:** 50 trials. Cada trial entrena 2 folds × 3 semillas (cada una con su muestra
   de CONTINUA) y su puntaje es el AUC medio de las 6, medido con BAJA+2:

   | Fold | Train | Valida |
   |---|---|---|
   | 1 | 201901–201906 | 201908 |
   | 2 | 201902–201907 | 201909 |

4. **Candidatos:** los trials con AUC medio ≥ mejor − 1 desvío; entre 5 y 10.
5. **Test:** cada candidato se reentrena con 201903–201908, 20 semillas (cada una con su
   muestra de CONTINUA), y predice 201910. Se guardan las probabilidades.
6. **Parada:** boxplots de ganancia por candidato y por corte.
7. **Público/privado:** 100 sorteos 25% / 75% estratificados. En cada sorteo, el puntaje de
   un candidato es el promedio, en los cortes de 2.000 a 7.000 cada 500, de la mediana de
   sus 20 semillas. Se cuentan las victorias en público y en privado.
8. **Ganador:** uno solo, que va al pipeline como modelo nuevo.

201910 se usa una sola vez, al final: la optimización decide con agosto y septiembre.

## Estructura

```
gtoyos/
├── README.md
├── environment.yml              el entorno: el del pipeline + optuna y nbconvert
├── correr.sh                    corre los cuatro notebooks en fila (en tmux, en una VM)
├── configs/
│   └── p01_Guishe.yaml          una prueba = un yaml
├── herramientas/
│   ├── funciones_comunes.py     lo que usan los tres notebooks: se importa, nunca se copia
│   └── semillas.py              las 100 semillas de random.org (no regenerar)
├── 00_datos.ipynb               una vez por máquina: baja el crudo, clase ternaria, lags y deltas
├── 01_optimizacion.ipynb        rotas → Optuna → candidatos → 20 semillas → predice 201910
├── 02_boxplots.ipynb            la parada: boxplots por candidato y por corte
├── 03_publico_privado.ipynb     100 sorteos → ganador
├── exploracion/                 pruebas sueltas
└── resultados/                  no se sube (.gitignore)
    ├── resumen.csv              una fila por prueba terminada
    └── <nombre de la prueba>/
        ├── <nombre>.html        el informe: todo lo que corrió, sin código (doble clic)
        ├── config.yaml
        ├── rotas.json           variables rotas por mes (criterio del pipeline)
        ├── optuna.db            para retomar Optuna si se corta
        ├── trials.csv
        ├── candidatos.csv
        ├── modelos/             .txt de LightGBM (candidato × semilla), para retomar
        ├── probabilidades.parquet   201910: una columna por candidato × semilla
        ├── ganancias_por_corte.csv   candidato × semilla × corte (de 02)
        ├── boxplots/            por_candidato, por_corte, medianas (.png) y resumen.csv
        ├── publico_privado.csv  puntaje de cada candidato en cada sorteo
        ├── publico_privado.png  victorias en público y privado
        └── ganador.json         hiperparámetros, árboles y receta: lo que va al pipeline
```

- `p01`, `p02`… son **pruebas** (un yaml y una carpeta de resultados del mismo nombre).
- `01`, `02`, `03` son **pasos**: los mismos notebooks corren cualquier prueba.
- Si una corrida se corta, se vuelve a lanzar con el mismo yaml y retoma. Si la carpeta
  existe con otra receta, frena: para una prueba nueva, cambiar `nombre` en el yaml.

## Cómo se corre

Una vez por máquina, desde la raíz del fork, se crea el entorno:

```
conda env create -f gtoyos/environment.yml
```

Cada corrida, en la VM y dentro de tmux (la corrida sigue aunque se corte la conexión):

```
conda activate gtoyos
cd gtoyos
sh correr.sh configs/p01_Guishe.yaml
```

Corre 00 → 01 → 02 → 03 sin parar y al final deja `resultados/p01_Guishe/p01_Guishe.html`.
La primera vez, 00 baja el crudo y arma `../data/`; después se saltea. Si algo falla, frena
ahí, arma el html con lo que llegó a correr y, relanzado igual, retoma.

**Ganador:** el candidato con más victorias en privado en los 100 sorteos; si empatan, el de
mayor puntaje medio en privado. El público se informa pero no decide.

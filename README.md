# HemoNet

Proyecto universitario que genera un dataset sintético de la demanda diaria de
sangre (hematíes) en Castilla y León. El generador está dividido en bloques
(B1 a B8). De momento está hecho el B1, que lee el consumo anual real por
provincia y comprueba que llega bien a Python.

## Crear el entorno

```
conda env create -f environment.yml
conda activate hemonet
```

## Datos: el Excel maestro no está en el repo

El archivo `HemoNet_comprobacion_fuentes.xlsx` no se sube a git. Hay que
copiarlo a mano en `data/raw/`, con ese nombre exacto.

## Carpetas

- `data/raw/`: datos originales, tal cual. No se modifican nunca.
- `data/processed/`: datos intermedios.
- `data/synthetic/`: dataset generado. No se sube a git.
- `synthetic_dataset/config/`: configuración del generador (todavía vacía).
- `synthetic_dataset/notebooks/`: exploración paso a paso.
- `synthetic_dataset/src/`: funciones finales de cada bloque.
- `tests/`: pruebas automáticas. Los datos de `tests/fixtures/` son inventados.

## Ejecutar los tests

Desde la carpeta raíz del repo, con el entorno activado:

```
pytest
```

Para ver también la cobertura (qué parte del código prueban los tests):

```
pytest --cov=synthetic_dataset
```

Si el Excel no está en `data/raw/`, el test que usa los datos reales se salta.

# HemoNet

Proyecto universitario que genera un dataset sintético de la demanda diaria de
sangre (hematíes) en Castilla y León. Solo se usan datos de Castilla y León.

El generador está dividido en bloques (B1 a B8). De momento está hecho el B1,
que lee el consumo anual real por provincia (fuente F01) y comprueba que la
tabla está completa y tiene sentido. Los bloques B2 a B8 están pendientes y se
harán de uno en uno, siguiendo el documento de metodología del equipo
(«HemoNet - Metodología de construcción y validación del dataset sintético»).

El registro de lo que se va haciendo está en `docs/registro_de_trabajo.md`.

## Crear el entorno

```
conda env create -f environment.yml
conda activate hemonet
```

## Datos: el Excel maestro no está en el repo

El archivo `HemoNet_comprobacion_fuentes.xlsx` no se sube a git. Hay que
copiarlo a mano en `data/raw/`, con ese nombre exacto.

## Exportar el Excel a CSV (y apuntar su versión)

Desde la carpeta raíz, con el entorno activado:

```
python -m synthetic_dataset.src.exportar_maestro
```

Guarda cada hoja que usa el generador como CSV en `data/processed/` y añade una
línea a `data/processed/manifest.csv` con la fecha, el nombre del Excel y su
huella SHA-256. Si dos personas tienen huellas distintas, sus Excel no son
iguales. Los CSV no se suben a git (se pueden regenerar); el manifest sí.

## Carpetas

- `data/raw/`: datos originales, tal cual. No se modifican nunca.
- `data/processed/`: CSV exportados del Excel y `manifest.csv`.
- `data/synthetic/`: dataset generado. No se sube a git.
- `docs/`: registro del trabajo.
- `synthetic_dataset/config/`: configuración del generador (todavía vacía).
- `synthetic_dataset/notebooks/`: exploración paso a paso de cada bloque.
- `synthetic_dataset/src/`: funciones finales de cada bloque. Es la versión
  oficial: el notebook explora y al final llama a estas funciones.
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

## Limitaciones

- F01 da totales anuales por provincia. Todo lo que sea por día será simulado.
- El consumo observado (lo transfundido) no es exactamente la demanda: no
  incluye, por ejemplo, peticiones que no se llegaron a cubrir.

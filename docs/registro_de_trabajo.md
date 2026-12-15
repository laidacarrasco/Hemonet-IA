# Registro de trabajo: generador del dataset sintético (HemoNet)

Este documento apunta, por fechas, qué se ha hecho en el repositorio, por qué
y qué queda pendiente. Se actualiza en cada sesión: no se crean versiones nuevas.

Solo se usan datos de Castilla y León.

---

## 15 de diciembre de 2026

### 1. Punto de partida

- Laida dejó el repositorio con esta estructura: un **notebook** por bloque
  para explorar, un **archivo de Python en `src/`** con las funciones finales y
  **tests con pytest**. B1 estaba hecho; B2 a B8, pendientes.
- Valoración: la estructura es buena y se mantiene. El notebook explora, `src/`
  es la versión oficial y los tests avisan si algo se rompe.
- Una auditoría externa (otra IA) revisó el repo y encontró 19 puntos. Los más
  importantes: B1 aceptaba datos malos sin avisar.

### 2. Arreglos en B1 (`synthetic_dataset/src/b1_consumo_anual.py`)

Cada arreglo se hizo así: primero un test que demuestra el fallo (sale en
rojo), luego el arreglo y después el test en verde. Cada cambio importante se
pasó a otra IA para que lo revisara.

| # | Fallo que había | Arreglo |
|---|---|---|
| 1 | Una fila duplicada (mismo año y provincia) pasaba | `comprobar_hematies` rechaza duplicados de año + provincia |
| 2 | Si faltaba un año entero, pasaba | Parámetro opcional `anios_esperados`: avisa si faltan o sobran años |
| 3 | «Madrid» en lugar de «Ávila» pasaba (solo se contaban 9 provincias) | Lista `PROVINCIAS_CYL` con las 9 oficiales; cualquier otra da error |
| 3b | «Ávila » (con espacio) o una tilde guardada de otra forma contaba como provincia distinta | `limpiar_texto` (quita espacios y normaliza tildes, NFC) en provincia y en componente |
| 3c | «Hematíes » con espacio hacía perder un año entero sin avisar | Componente se limpia antes de filtrar los hematíes |
| 4 | Unidades con decimales (1000.5) o infinitas pasaban | Las unidades deben ser enteras y finitas |
| 4b | Unidades como texto daban un error raro; True/False pasaban | La columna unidades debe ser numérica y no booleana |
| 5 | `astype(int)` convertía el año 2023.5 en 2023 sin avisar | `preparar_hematies` comprueba que el año es entero antes de convertir |

Orden de las comprobaciones en `comprobar_hematies`: vacíos, tipo numérico,
negativos, enteros y finitos, duplicados, provincias de CyL, 9 provincias en
total, 9 provincias por año y años esperados.

Decisiones tomadas (y por qué):

- **Se mantiene el conteo total de 9 provincias**, aunque casi siempre sobra,
  porque es lo que hace fallar a una tabla vacía.
- **«ÁVILA» y «Avila» se rechazan**: la limpieza solo arregla espacios y la
  forma de guardar tildes; el nombre tiene que ser el oficial de F01.
- **No se limitan valores enormes (1e20)**: en F01 una provincia tiene como
  mucho unas 25.000 unidades al año. Tampoco se miran números complejos: un
  Excel no los produce.
- **Las unidades se pasarán a entero más adelante**, en el script que una los
  bloques, después de validar.
- **Cuando el generador llame a B1**, siempre con
  `anios_esperados=range(2018, 2026)`.

### 3. Tests (`tests/`)

- Se añadió un test por cada fallo arreglado, más los que pidió la auditoría.
- Los datos de prueba (`tests/fixtures/consumo_anual_ficticio.csv`) son
  inventados y ahora incluyen hematíes, **plaquetas** y plasma.
- `test_preparar_se_queda_solo_con_hematies` compara la tabla entera fila a
  fila, en vez de solo contar filas.
- `test_leer_hoja_ancla_con_un_excel_ficticio` crea un Excel temporal para
  probar la lectura sin necesitar el Excel maestro.
- El test con el Excel real comprueba las cifras de referencia: CyL 2024 =
  94.606, CyL 2025 = 92.521 y Valladolid 2024 = 24.448 unidades.
- Resultado esperado: **30 tests superados** (29 si falta el Excel real, porque
  ese test se salta).
- Decisión: **no hacer más tests de B1**. En los próximos bloques, solo 1 o 2
  tests básicos por bloque.

### 4. Exportación del Excel con huella (`synthetic_dataset/src/exportar_maestro.py`)

- Nuevo script: `python -m synthetic_dataset.src.exportar_maestro`.
- Guarda cada hoja que usa el generador (de momento `F01_Ancla`) como CSV en
  `data/processed/` y añade una línea a `data/processed/manifest.csv` con la
  fecha, el Excel de origen y su **huella SHA-256**.
- Motivo: la auditoría vio dos Excel maestros con huellas distintas. Con el
  manifest siempre se sabe qué versión se usó.
- Tiene 1 test (`tests/test_exportar_maestro.py`).

### 5. Limpieza del repositorio

- `environment.yml`: quitada la línea `prefix:` con la ruta del ordenador de
  Laida, para que el entorno funcione en cualquier ordenador.
- `.gitignore`: ordenado y completado (`.pytest_cache/`, `.coverage`,
  `htmlcov/`, `.env`, temporales de Excel, `data/processed/` salvo el manifest).
  Ahora solo se excluyen los Excel de `data/raw/`.
- `.gitattributes` nuevo: evita que git marque como cambiados ficheros en los
  que solo cambian los saltos de línea de Windows.
- `egutegi_jaiak.ipynb` estaba vacío (0 bytes, no se podía abrir): ahora es un
  notebook válido preparado para B2.
- Notebook de B1: nueva sección «Origen de los datos» (fuente F01, públicos +
  privados, hoja del Excel maestro, huella y diferencia entre consumo observado
  y demanda sintética).
- `README.md`: ampliado con la exportación, las carpetas y las limitaciones.

### 6. Auditoría final (otra IA)

- Resultado: **30/30 tests superados**, sin avisos (`pytest -W error`).
  Cobertura: 99 % en B1, 95 % en el exportador y 97 % en total. El notebook de
  B1 se ejecuta entero y su comprobación final (`equals`) da True. El exportador
  probado con el Excel real da 220 filas y los mismos hematíes que desde el Excel.
- Fallos reales que encontró, ya corregidos:
  - El notebook de B1 llamaba a `comprobar_hematies` sin `anios_esperados`, así
    que no habría avisado si faltaba un año entero. Ahora pasa
    `range(2018, 2026)`.
  - Los dos notebooks tenían una celda sin `id` (lo exige el formato de
    notebook 4.5). Añadidos.
- Veredicto: **B1 cerrado.** No se añaden más comprobaciones ni tests.

### 7. Exportación con el Excel real

- Ejecutado el exportador: `F01_Ancla` exportada con 220 filas (216 de datos,
  1 vacía y 3 notas).
- Huella SHA-256 del Excel maestro usado:
  `1e491bf331a5eedddd5e63a9c603568ed06a76e51806c1ac55afd7f1413f9b5f`
  (apuntada en `data/processed/manifest.csv`).

### 8. Commit de cierre de B1

- Commit `87bd714` en la rama `laida`: «B1 cerrado: validaciones, tests,
  exportador con huella y registro».

### 9. B2: calendario y festivos (fuente F11)

Qué hace: crea una fila por día y provincia (2018-2025: 2.922 días x 9 =
26.298 filas) y marca fin de semana, festivo autonómico, festivo local de la
capital, `laborable` y `laborable_con_locales`. Sigue el apartado B2 de la
metodología.

- **Entradas:** hojas `F11_Datos` (festivos, fecha de disfrute) y
  `F03_CyL_anual` (días hábiles, solo para comprobar). Se añadieron al
  exportador, así que B2 lee los CSV de `data/processed/`, no el Excel.
- **Código:** `synthetic_dataset/src/b2_calendario.py`. Funciones:
  `preparar_festivos`, `crear_calendario`, `marcar_festivos`,
  `comprobar_festivos`, `comprobar_calendario`, `contar_dias_habiles`,
  `comprobar_dias_habiles_con_f03` y `generar_calendario` (hace todo).
  `python -m synthetic_dataset.src.b2_calendario` guarda
  `data/processed/b2_calendario.csv` (no se sube a git, se regenera).
- **Decisión:** se usa la fecha de disfrute. Si un festivo cae en domingo y se
  pasa al lunes, el día sin actividad es el lunes (Inmaculada 2024: lunes 9).
- **Comprobaciones automáticas:** 366 días en años bisiestos y 365 en el resto,
  para cada provincia; 12 festivos autonómicos distintos al año; 2 festivos
  locales por capital y año; cada festivo en su año; días hábiles iguales a los
  de F03 en 2018-2024 (coherencia entre bloques, no validación independiente:
  F03 también toma sus días hábiles de F11).
- **Resultados:** días hábiles 2018-2025: 251, 250, 251, 251, 250, 248, 252 y
  251. Coinciden con F03 en todos los años que tiene (2018-2024). En 2024, los
  laborables por mes son 22, 21, 19, 21, 22, 20, 23, 21, 21, 23, 20 y 19, como
  en la metodología.
- **Tests:** `tests/test_b2_calendario.py`, 4 tests (366/365 días, marcado de
  fin de semana y festivos, error si faltan festivos, y datos reales: 252 días
  hábiles en 2024, cuadre con F03, Inmaculada el 9 de diciembre y 25 de julio
  laborable). En total el repositorio tiene 34 tests.
- **Notebook:** `egutegi_jaiak.ipynb`. Eneko escribió y ejecutó el código; antes de cada celda hay una
  explicación de qué hace, cómo funciona y para qué lo queremos en HemoNet.
- **Limitación:** los festivos locales son los de la capital; los hospitales de
  fuera de la capital (Ponferrada, Miranda, Aranda, Medina del Campo) tienen
  otros que F11 no recoge.
- **Pendiente de B2 (se decide en B4):** si se usan los festivos locales, en
  qué causas, y qué hacer con los días puente.
- **Revisión de otra IA:** 34/34 tests y las 26.298 filas correctas una a una
  frente a F11. Encontró dos fallos de validación, ya corregidos (36 tests):
  - `comprobar_calendario` solo contaba días: un día repetido y otro ausente
    pasaban. Ahora también rechaza fecha + provincia repetidas y fechas que no
    son de su año.
  - Un festivo con hora (por ejemplo, 12:00) no coincidía con el día del
    calendario y se perdía sin avisar. Ahora `preparar_festivos` quita la hora
    (`dt.normalize()`).
- **Para B4:** en F11, el 2 de mayo de 2022 en Ávila es a la vez festivo
  autonómico y local. Para saber si un día no se trabaja contando los locales,
  usar `~laborable_con_locales` y no sumar los dos efectos. Aplicar las fiestas
  de la capital a toda la provincia es una hipótesis del modelo y hay que
  documentarla.
- **Revisión del notebook (otra IA):** las explicaciones presentaban como hechos
  cosas que son hipótesis de B4 (cirugía programada solo en laborables, más
  trauma en festivos, menos sangre con menos laborables), decían que los 12
  festivos son los nacionales más el 23 de abril (en 2023 fue Santiago, 25 de
  julio) y llamaban «dos vías» a la comparación con F03. Corregido. Regla para
  todos los bloques: separar siempre **datos observados**, **decisiones
  metodológicas** e **hipótesis del generador**.

### 10. Pendiente

- Que B1 lea el CSV exportado (`data/processed/F01_Ancla.csv`) en vez del Excel.
- Rutas del notebook: siguen siendo relativas (`../../`) y con
  `sys.path.append`; funcionan si se abre desde su carpeta.
- Revisión de B2 por otra IA.

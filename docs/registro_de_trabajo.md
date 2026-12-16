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

### 10. B3: composición por causas (fuente F29)

Qué hace: reparte el total real de hematíes de cada año y provincia (B1, F01)
entre 10 causas. Resultado: 8 años x 9 provincias x 10 causas = 720 filas.

- **Pesos (hipótesis del generador, dato extrapolado):** composición base de la
  fuente F29, Taula 12 del estudio epidemiológico de la transfusión en
  Cataluña 2018-19 (16.614 unidades de hematíes). Son datos de Cataluña: se
  supone que en Castilla y León el reparto entre causas es parecido.
  F29 se cerró y auditó en otro hilo (aprobada para B3 con advertencias;
  pendiente la vía humana de Eneko sobre la página 33).

| Causa | Unidades 2019 | % |
|---|---|---|
| Cirugía y otros procedimientos invasivos | 4.645 | 27,96 |
| Neoplasias sin procedimiento | 4.376 | 26,34 |
| Digestivo médico | 2.035 | 12,25 |
| Trauma y causas externas | 1.721 | 10,36 |
| Sangre no neoplásica | 1.281 | 7,71 |
| Circulatorio médico | 791 | 4,76 |
| Infecciosa y respiratoria | 627 | 3,77 |
| Renal y genitourinaria | 592 | 3,56 |
| Residual (otros grupos) | 340 | 2,05 |
| Obstetricia | 206 | 1,24 |

- **Configuración:** los pesos están en `synthetic_dataset/config/b3_composicion.csv`
  (causa, regla de Taula 12, unidades, fuente y tipo). Si el equipo decide otra
  composición, se cambia ese fichero, no el código.
- **Decisiones metodológicas:**
  - Se usan las unidades (fracción exacta = unidades / 16.614) y no los
    porcentajes redondeados, para que los pesos sumen exactamente 1.
  - Reparto por **restos mayores**: se reparte la parte entera y las unidades
    que faltan van a las causas con mayor parte decimal. Así la suma de las
    causas es exactamente el total de F01 (B3 no añade ni quita unidades).
  - B3 lee B1 desde el CSV exportado (`data/processed/F01_Ancla.csv`).
- **Código:** `synthetic_dataset/src/b3_composicion.py`. Funciones:
  `leer_composicion`, `comprobar_composicion`, `repartir_con_restos_mayores`,
  `repartir_por_causas`, `comprobar_reparto` y `generar_composicion`.
  `python -m synthetic_dataset.src.b3_composicion` guarda
  `data/processed/b3_composicion_anual.csv` (no se sube, se regenera).
- **Comprobaciones:** 10 causas sin repetir, unidades enteras no negativas que
  suman 16.614, fracciones que suman 1; en el reparto, sin negativos y suma de
  causas = total de F01 en cada año y provincia.
- **Tests:** `tests/test_b3_composicion.py`, 4 tests (pesos del config, el
  ejemplo CyL 2024 de la hoja F29_Composicion reproducido exactamente, error si
  el reparto no cuadra con F01, y datos reales: 720 filas y CyL 2024 = 94.606).
  En total, 40 tests.
- **Resultado (ejemplo):** Valladolid 2024 (24.448 uds): cirugía 6.835,
  neoplasias 6.439, digestivo 2.995, trauma 2.533, sangre no neoplásica 1.885,
  circulatorio 1.164, infecciosa y respiratoria 923, renal 871, residual 500 y
  obstetricia 303.
- **Limitaciones y pendiente:**
  - Pesos de Cataluña 2018-19 aplicados igual a todas las provincias y años de
    CyL (2018-2025).
  - Variante B de F29 (todo lo que tiene procedimiento a cirugía) no se usa
    todavía: servirá para el análisis de sensibilidad.
  - Las fuentes de CyL de cada causa (F03, F18, F22, F21, F27, F28...)
    caracterizan la causa en B4 pero **no suman** unidades: hay que evitar
    contar dos veces (la hemorragia posparto de F27 está dentro de obstetricia).
  - Cuando F29 pase al Excel maestro, comprobar que el config coincide con la
    hoja F29_Composicion.
- **Auditoría de otra IA (PASS con advertencias), corregido:**
  - P1: una causa vacía o mal escrita («neoplassias») pasaba las
    comprobaciones y B4 la perdería al cruzar. Ahora hay una lista fija
    `CAUSAS` y se exige exactamente esas 10; en el reparto, además, una sola
    fila por año, provincia y causa y las 10 causas en cada año y provincia.
  - P2: los empates de restos se rompían por la coma flotante (con 426
    unidades, circulatorio y obstetricia tienen el mismo resto exacto).
    `repartir_con_restos_mayores` recibe ahora las unidades enteras y calcula
    con `divmod`; en un empate gana la causa que va antes en el config. Los 72
    repartos reales no cambian.
  - P3: el notebook se había guardado sin las explicaciones. Se han vuelto a
    poner y se han añadido: regla de clasificación, corrección inferida del
    grupo 3 (199 → 200), que las cantidades por causa son sintéticas y por qué
    se calcula con enteros.
  - P4: el ejemplo del docstring (24448 x 0,2796) no daba 6835,26; ahora es
    24448 x 4645 / 16614.
  - 2 tests nuevos (empate exacto y causa mal escrita): 42 en total.
- **Cierre de B3 (16-dic):** el notebook volvió a guardarse desde una pestaña
  antigua de Jupyter (8 celdas, sin explicaciones). Se restauró la versión de
  git (16 celdas) y se ejecutó entera: composición True, Valladolid 2024 suma
  24.448, reparto True con (720, 4) y CyL 2024 = 94.606. 42 tests en verde
  con `pytest -W error`. Las ramas `eneko-b3` y `eneko` ya incluyen B3
  (merge «Merge B3 - Composición por causas»). **B3 queda cerrado.**
  - Lección para los siguientes notebooks: si el código o las explicaciones
    cambian fuera de Jupyter, cerrar la pestaña **sin guardar** y volver a
    abrirla; si no, Jupyter sobrescribe el fichero con la versión vieja.

### 11. B4: patrones temporales por causa

Qué hace: para cada año, provincia y causa da un **peso por día**. Los pesos de
un año suman 1, así que B4 no cambia el total de B3: solo dice qué parte cae
cada día. B5 multiplicará las unidades de B3 por estos pesos.

- **Cálculo:** peso = índice del mes x índice del día de la semana (con la
  regla de festivos), dividido por la suma del año. Cada causa puede tener
  varios componentes con su ritmo; el peso de la causa es su media ponderada.
- **Decisiones de Eneko (16-dic, las 4 recomendadas):**
  1. Cirugía y procedimientos = programada (59,9 %) + urgente (40,1 %).
     Fracción urgente: urgentes / (urgentes + programadas con ingreso) de F03
     en CyL 2019 (26,5 %), ponderada por el riesgo de transfusión urgente /
     programada de F18 (1,86). Año 2019 para cuadrar con F29. Otros años
     darían 37-46 %: queda para el análisis de sensibilidad. Hipótesis:
     los «otros procedimientos» se reparten igual que la cirugía.
  2. Gripe: las causas médicas siguen a F19 (urgencias); F13 solo para validar.
  3. Trauma = tráfico (3,3 %: escenario base de F28 2024, 324 uds / 9.801) +
     resto (96,7 %). Para el resto no hay fracción de cadera con fuente, así
     que se usa la hipótesis de que sigue el ritmo mensual de la fractura de
     cadera (F19) y el semanal de urgencias. Fuente candidata para precisarlo:
     un TFG de la UVa sobre transfusión en fractura de cadera.
  4. Cirugía programada: solo `laborable_con_locales` y desfase entre
     operación y transfusión 0,6 / 0,3 / 0,1 (días 0, +1, +2), hipótesis.
- **Perfiles y fuentes** (en `synthetic_dataset/config/`):
  - `b4_indices_mes.csv`: cirugía programada (F03_Mes_cirugia: propio en
    2019-2023, típico en 2018, 2024 y 2025), urgencias (F19 2022-2025),
    tráfico (F09), partos (F27), cadera (F19 2020-2025) y plano.
  - `b4_indices_semana.csv`: urgencias (F19), tráfico (F09), laborables
    (L-V) y plano.
  - `b4_componentes.csv`: causa, componente, fracción, perfiles, regla de
    festivo, festivos locales, desfase, fuente y tipo.
- **Para no contar dos veces los laborables:** el índice de F03 es el total
  del mes (ya incluye vacaciones y festivos), así que primero se da a cada mes
  su parte y luego se reparte entre sus laborables. Los demás índices son «por
  día medio» y se multiplican directamente.
- **Festivos:** urgencias, festivo L-V = x 0,9376 (F19, solo autonómicos, como
  se midió); tráfico, festivo = domingo (S-F11b); programada y hospital de día,
  festivo = 0 (con locales); obstetricia, sin efecto.
- **Hipótesis más fuerte:** neoplasias y sangre no neoplásica solo en
  laborables (hospital de día). Con la cirugía programada, cerca de la mitad
  de la sangre se concentra en L-V. Hay que contrastarlo en B8 con el patrón
  semanal del total de F29 (solo validación, nunca para ajustar).
- **Código:** `synthetic_dataset/src/b4_patrones.py` (`leer_configuracion`,
  `comprobar_configuracion`, `pesos_de_componente`, `calcular_patrones`,
  `comprobar_patrones`, `generar_patrones`). Salida:
  `data/processed/b4_patrones_diarios.csv` (262.980 filas = 2.922 días x 9
  provincias x 10 causas; no se sube, se regenera).
- **Tests:** `tests/test_b4_patrones.py`, 3 tests (fracciones que no suman 1,
  la cirugía programada conserva el reparto mensual de F03 y no opera en fin
  de semana ni festivo, y datos reales). En total, 45 tests.
- **Notebook:** `synthetic_dataset/notebooks/b4_patrones.ipynb`. Eneko escribió
  las 5 celdas de código; se añadieron las explicaciones (qué es dato,
  aproximación e hipótesis, por qué F03 se reparte dentro del mes, y cómo leer
  los ritmos semanal y mensual de Valladolid 2024). Resultados: configuración
  True, patrones True con (262980, 5).
- **Auditoría de otra IA (PASS con advertencias, 0 altas, 5 medias, 3 bajas),
  corregido:**
  - M1: el 26,5 % (urgentes / con ingreso, F03 2019) es una aproximación que
    puede sobreestimar (las urgentes incluyen ambulatorias); con la
    reconstrucción por TSI sería 25,7 % y la fracción final 39,2 %. Se
    mantiene 40,1 % como base y se documenta.
  - M2: F18 es **nacional** (estudio DELPO, 43 hospitales, 4 de CyL) y mide
    probabilidad de transfusión, no unidades: se declara que se supone igual
    número de unidades por transfundido urgente y programado.
  - M3: el desfase unía años no consecutivos (31-12-2020 → 1-1-2025). Ahora
    usa fechas reales; un año que no se genera corta el desfase.
  - M4: el notebook decía «casi la mitad de la sangre en L-V». Lo correcto:
    las causas solo laborables son el 50,8 % de la sangre y el modelo pone el
    85,3 % de la demanda esperada de Valladolid 2024 en L-V (71,4 % si fuera
    uniforme).
  - M5: la validación permitía mezclar tipos de índice entre años de un mismo
    perfil. Ahora se comprueba por perfil completo.
  - B1: `comprobar_patrones` compara ahora los días y provincias de cada causa
    con el calendario de B2 (antes solo contaba filas).
  - B2: tests nuevos del desfase (sábado 0,3 y domingo 0,1 de un viernes; nada
    pasa entre 2020 y 2025) y de un día fuera del calendario.
  - B3: explicación de festivos precisada (tráfico: solo festivos nacionales y
    autonómicos de L-V; en fin de semana se queda el índice del día) y de la
    gripe (riesgo de contar dos veces parte del invierno, no certeza).
  - Añadido **escenario B** (`generar_patrones(escenario="B")`): neoplasias y
    sangre por igual todos los días. A y B se contrastarán en B8 con el patrón
    semanal de F29 (solo validación; si se calibrara con F29, ya no valdría
    para validar).
  - Documentados el supuesto de independencia mes x semana y los efectos de
    borde (2017 y 2026).
  - 48 tests en verde (6 de B4).
- **Fuente para el futuro:** F18-C (registro de fractura de cadera de CyL, 13
  hospitales): el 55,5 % de los pacientes se transfunde. Puede servir para dar
  una fracción con fuente a la cadera dentro del trauma.
- **B4 queda cerrado** (con las hipótesis declaradas).

### 12. Pendiente

- Que B1 lea el CSV exportado (`data/processed/F01_Ancla.csv`) en vez del Excel.
- Rutas del notebook: siguen siendo relativas (`../../`) y con
  `sys.path.append`; funcionan si se abre desde su carpeta.
- Cuando F29 entre en el Excel maestro (hoja `F29_Composicion`), comprobar que
  `config/b3_composicion.csv` coincide con ella.
- Variante B de la composición, para el análisis de sensibilidad.
- B5: demanda esperada (unidades de B3 x pesos de B4).
- B8: contrastar los escenarios A y B de B4 con el patrón semanal de F29.
- Reunión del 17-dic: preguntar si basta el nivel provincia o quieren nivel
  hospital (feedback de los expertos, apartado 1.3 de la metodología).

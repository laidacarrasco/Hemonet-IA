"""B1: lee el consumo anual real de hematíes por provincia (fuente F01)."""

import unicodedata

import pandas as pd

# Nombre de la hoja del Excel maestro donde está la tabla
HOJA_ANCLA = "F01_Ancla"

# Nombres de las columnas, escritos exactamente igual que en el Excel
COLUMNA_ANIO = "Año"
COLUMNA_PROVINCIA = "Provincia"
COLUMNA_COMPONENTE = "Componente"
COLUMNA_UNIDADES = "Unidades transfundidas (públicos + privados)"

# Valores esperados
COMPONENTE_HEMATIES = "Hematíes"
# Las 9 provincias de Castilla y León, escritas igual que en el Excel
PROVINCIAS_CYL = [
    "Ávila", "Burgos", "León", "Palencia", "Salamanca",
    "Segovia", "Soria", "Valladolid", "Zamora",
]
NUMERO_PROVINCIAS = len(PROVINCIAS_CYL)


def limpiar_texto(valor):
    """Quita espacios sobrantes y unifica cómo se guardan las tildes.

    Recibe: un valor de una celda.
    Devuelve: el texto limpio. Si no es texto (por ejemplo, una celda
    vacía), lo devuelve tal cual para que la comprobación lo detecte.
    """
    if isinstance(valor, str):
        # Una "Á" se puede guardar como una sola letra o como "A" + tilde.
        # NFC las deja todas de la primera forma, así "Ávila" == "Ávila".
        return unicodedata.normalize("NFC", valor.strip())
    return valor


def leer_hoja_ancla(ruta_excel):
    """Lee la hoja F01_Ancla del Excel maestro.

    Recibe: la ruta del archivo Excel.
    Devuelve: la tabla tal cual está en la hoja, con las notas incluidas.
    Comprueba: nada. De eso se encarga comprobar_hematies.
    """
    tabla = pd.read_excel(ruta_excel, sheet_name=HOJA_ANCLA)
    return tabla


def preparar_hematies(tabla):
    """Limpia la tabla y se queda solo con los hematíes.

    Recibe: la tabla que devuelve leer_hoja_ancla.
    Devuelve: una tabla con las columnas anio, provincia y unidades.
    Comprueba: solo que el año sea un número entero antes de convertirlo.
    El resto lo comprueba comprobar_hematies.
    """
    # La fila vacía y las notas del final no tienen componente,
    # así que las reconocemos porque esa celda está vacía.
    datos = tabla.dropna(subset=[COLUMNA_COMPONENTE])

    # El generador solo trabaja con hematíes: plaquetas y plasma sobran.
    # Limpiamos antes el texto: si pusiera "Hematíes " (con espacio) o la
    # tilde estuviera guardada de otra forma, esas filas se perderían sin avisar.
    componente = datos[COLUMNA_COMPONENTE].apply(limpiar_texto)
    es_hematies = componente == COMPONENTE_HEMATIES
    hematies = datos[es_hematies]

    # La columna Componente ya no hace falta: ahora todas las filas son hematíes.
    hematies = hematies[[COLUMNA_ANIO, COLUMNA_PROVINCIA, COLUMNA_UNIDADES]]

    # Nombres cortos y sin tildes, más cómodos para escribir código.
    nombres_nuevos = {
        COLUMNA_ANIO: "anio",
        COLUMNA_PROVINCIA: "provincia",
        COLUMNA_UNIDADES: "unidades",
    }
    hematies = hematies.rename(columns=nombres_nuevos)

    # "Ávila " (con espacio) o una tilde guardada de otra forma serían
    # una provincia distinta. Las limpiamos antes de comprobar nada.
    hematies["provincia"] = hematies["provincia"].apply(limpiar_texto)

    # El año puede llegar como decimal (2018.0) o como texto ("2018") y lo
    # queremos como 2018. Pero astype(int) convertiría 2023.5 en 2023 sin
    # avisar, así que antes miramos que no tenga decimales de verdad.
    # errors="coerce" convierte lo que no es un número en vacío (NaN).
    anio_numerico = pd.to_numeric(hematies["anio"], errors="coerce")
    es_anio_valido = anio_numerico.notna() & (anio_numerico % 1 == 0)
    if not es_anio_valido.all():
        anios_malos = hematies.loc[~es_anio_valido, "anio"].tolist()
        raise ValueError(f"Hay años que no son números enteros: {anios_malos}.")
    hematies["anio"] = anio_numerico.astype(int)

    # Al quitar filas, la numeración queda con saltos (0, 3, 6...).
    # La empezamos otra vez desde 0.
    hematies = hematies.reset_index(drop=True)

    return hematies


def comprobar_hematies(tabla, anios_esperados=None):
    """Comprueba que la tabla de hematíes está completa y tiene sentido.

    Recibe: la tabla que devuelve preparar_hematies y, si se quiere, la
    lista de años que deben estar (por ejemplo [2018, ..., 2025] o [2024]).
    Devuelve: True si todo está bien.
    Comprueba: que no hay vacíos ni negativos, que hay 9 provincias y que
    cada año tiene las 9. Si algo falla, lanza un ValueError.
    """
    # El primer sum() cuenta los vacíos de cada columna; el segundo los junta.
    numero_vacios = tabla.isna().sum().sum()
    if numero_vacios > 0:
        raise ValueError(f"Hay {numero_vacios} celdas vacías en la tabla.")

    # Las unidades tienen que ser números. Si llegan como texto ("1000")
    # o como True/False, paramos aquí con un mensaje claro. Ojo: pandas
    # considera que True/False son números, por eso se mira aparte.
    columna_unidades = tabla["unidades"]
    es_numerica = pd.api.types.is_numeric_dtype(columna_unidades)
    es_booleana = pd.api.types.is_bool_dtype(columna_unidades)
    if not es_numerica or es_booleana:
        raise ValueError(
            f"La columna unidades debe ser numérica y es de tipo {columna_unidades.dtype}."
        )

    # No se puede transfundir una cantidad negativa de sangre.
    negativos = tabla[tabla["unidades"] < 0]
    if len(negativos) > 0:
        raise ValueError(f"Hay {len(negativos)} filas con unidades negativas.")

    # Las unidades son bolsas de sangre: tienen que ser números enteros
    # y finitos. Un infinito puede salir de dividir entre 0 en el Excel.
    unidades = tabla["unidades"]
    es_finita = unidades.abs() != float("inf")
    es_entera = unidades % 1 == 0
    filas_malas = tabla[~(es_finita & es_entera)]
    if len(filas_malas) > 0:
        raise ValueError(
            f"Hay {len(filas_malas)} filas con unidades que no son enteras y finitas."
        )

    # Cada año y provincia debe salir una sola vez. Si sale dos veces,
    # el generador contaría esa provincia doble.
    duplicadas = tabla.duplicated(subset=["anio", "provincia"])
    numero_duplicadas = duplicadas.sum()
    if numero_duplicadas > 0:
        raise ValueError(
            f"Hay {numero_duplicadas} filas duplicadas (mismo año y provincia)."
        )

    # No basta con contar 9 provincias: tienen que ser las de Castilla y León.
    # Si Madrid se cuela en lugar de Ávila, seguiría habiendo 9.
    provincias_tabla = set(tabla["provincia"].unique())
    provincias_raras = provincias_tabla - set(PROVINCIAS_CYL)
    # key=str: si se cuela un número (por ejemplo 1) junto a un texto,
    # sorted no sabría ordenarlos y daría otro error distinto.
    if provincias_raras:
        raise ValueError(
            f"Hay provincias que no son de Castilla y León: {sorted(provincias_raras, key=str)}."
        )

    # Reutilizamos el conjunto de antes. Este conteo también hace que una
    # tabla vacía falle (0 provincias no son 9).
    numero_provincias = len(provincias_tabla)
    if numero_provincias != NUMERO_PROVINCIAS:
        raise ValueError(
            f"Hay {numero_provincias} provincias y debería haber {NUMERO_PROVINCIAS}."
        )

    # Puede haber 9 provincias en total y faltar una en un año concreto,
    # por eso miramos también los años uno a uno.
    for anio in tabla["anio"].unique():
        tabla_anio = tabla[tabla["anio"] == anio]
        provincias_anio = tabla_anio["provincia"].nunique()
        if provincias_anio != NUMERO_PROVINCIAS:
            raise ValueError(
                f"El año {anio} tiene {provincias_anio} provincias "
                f"y debería tener {NUMERO_PROVINCIAS}."
            )

    # Si nos dicen qué años deben estar, comprobamos que están todos
    # y que no sobra ninguno.
    if anios_esperados is not None:
        anios_tabla = set(tabla["anio"].unique())
        anios_deseados = set(anios_esperados)
        faltan = anios_deseados - anios_tabla
        sobran = anios_tabla - anios_deseados
        if faltan:
            raise ValueError(f"Faltan los años {sorted(faltan)}.")
        if sobran:
            raise ValueError(f"Sobran los años {sorted(sobran)}.")

    return True

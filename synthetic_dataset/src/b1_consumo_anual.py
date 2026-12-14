"""B1: lee el consumo anual real de hematíes por provincia (fuente F01)."""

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
NUMERO_PROVINCIAS = 9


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
    Comprueba: nada. De eso se encarga comprobar_hematies.
    """
    # La fila vacía y las notas del final no tienen componente,
    # así que las reconocemos porque esa celda está vacía.
    datos = tabla.dropna(subset=[COLUMNA_COMPONENTE])

    # El generador solo trabaja con hematíes: plaquetas y plasma sobran.
    es_hematies = datos[COLUMNA_COMPONENTE] == COMPONENTE_HEMATIES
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

    # El año puede llegar como decimal (2018.0) y lo queremos como 2018.
    hematies["anio"] = hematies["anio"].astype(int)

    # Al quitar filas, la numeración queda con saltos (0, 3, 6...).
    # La empezamos otra vez desde 0.
    hematies = hematies.reset_index(drop=True)

    return hematies


def comprobar_hematies(tabla):
    """Comprueba que la tabla de hematíes está completa y tiene sentido.

    Recibe: la tabla que devuelve preparar_hematies.
    Devuelve: True si todo está bien.
    Comprueba: que no hay vacíos ni negativos, que hay 9 provincias y que
    cada año tiene las 9. Si algo falla, lanza un ValueError.
    """
    # El primer sum() cuenta los vacíos de cada columna; el segundo los junta.
    numero_vacios = tabla.isna().sum().sum()
    if numero_vacios > 0:
        raise ValueError(f"Hay {numero_vacios} celdas vacías en la tabla.")

    # No se puede transfundir una cantidad negativa de sangre.
    negativos = tabla[tabla["unidades"] < 0]
    if len(negativos) > 0:
        raise ValueError(f"Hay {len(negativos)} filas con unidades negativas.")

    numero_provincias = tabla["provincia"].nunique()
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

    return True

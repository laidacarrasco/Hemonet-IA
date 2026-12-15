"""Tests del bloque B1.

OJO: los números de fixtures/consumo_anual_ficticio.csv son INVENTADOS.
Solo sirven para probar el código sin necesitar el Excel real.
"""

import unicodedata
from pathlib import Path

import pandas as pd
import pytest

from synthetic_dataset.src.b1_consumo_anual import (
    PROVINCIAS_CYL,
    comprobar_hematies,
    leer_hoja_ancla,
    preparar_hematies,
)

# Las rutas salen de la posición de este archivo, para que funcionen
# en cualquier ordenador. El primer parent es tests/ y el segundo la raíz.
CARPETA_TESTS = Path(__file__).parent
CARPETA_RAIZ = CARPETA_TESTS.parent
RUTA_FICTICIO = CARPETA_TESTS / "fixtures" / "consumo_anual_ficticio.csv"
RUTA_EXCEL = CARPETA_RAIZ / "data" / "raw" / "HemoNet_comprobacion_fuentes.xlsx"


def leer_hematies_ficticios():
    """Lee el CSV ficticio y devuelve los hematíes ya preparados."""
    tabla = pd.read_csv(RUTA_FICTICIO)
    return preparar_hematies(tabla)


def test_preparar_se_queda_solo_con_hematies():
    hematies = leer_hematies_ficticios()

    # En el CSV ficticio cada provincia tiene unos hematíes fijos
    # (Ávila 1000, Burgos 2000... Zamora 9000), iguales en 2023 y 2024.
    # Las plaquetas (200), el plasma (100) y la nota del final no deben salir.
    # Comparamos la tabla entera, fila a fila, con lo que esperamos.
    esperado = [
        (anio, provincia, (numero + 1) * 1000)
        for anio in [2023, 2024]
        for numero, provincia in enumerate(PROVINCIAS_CYL)
    ]
    obtenido = list(hematies.itertuples(index=False, name=None))
    assert obtenido == esperado


def test_leer_hoja_ancla_con_un_excel_ficticio(tmp_path):
    # tmp_path es una carpeta temporal que pytest crea y borra solo.
    # Guardamos ahí el CSV ficticio como Excel, con el nombre de hoja real,
    # para probar leer_hoja_ancla sin necesitar el Excel maestro.
    ruta_excel = tmp_path / "maestro_ficticio.xlsx"
    tabla_csv = pd.read_csv(RUTA_FICTICIO)
    tabla_csv.to_excel(ruta_excel, sheet_name="F01_Ancla", index=False)

    tabla = leer_hoja_ancla(ruta_excel)
    hematies = preparar_hematies(tabla)

    assert len(hematies) == 18
    assert comprobar_hematies(hematies, anios_esperados=[2023, 2024]) is True


def test_preparar_cambia_los_nombres_de_las_columnas():
    hematies = leer_hematies_ficticios()
    assert list(hematies.columns) == ["anio", "provincia", "unidades"]


def test_comprobar_da_true_con_datos_buenos():
    hematies = leer_hematies_ficticios()
    assert comprobar_hematies(hematies) is True


def test_comprobar_falla_si_hay_un_negativo():
    hematies = leer_hematies_ficticios()
    # Estropeamos un dato a propósito para ver si la función se da cuenta.
    hematies.loc[0, "unidades"] = -5
    with pytest.raises(ValueError, match="negativas"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_hay_un_vacio():
    hematies = leer_hematies_ficticios()
    hematies.loc[0, "unidades"] = None
    with pytest.raises(ValueError, match="vacías"):
        comprobar_hematies(hematies)


@pytest.mark.parametrize("valor_malo", [1000.5, float("inf")])
def test_comprobar_falla_si_las_unidades_no_son_enteras(valor_malo):
    hematies = leer_hematies_ficticios()
    # Una media bolsa o un infinito no son unidades reales.
    hematies.loc[0, "unidades"] = valor_malo
    with pytest.raises(ValueError, match="enteras"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_las_unidades_son_texto():
    hematies = leer_hematies_ficticios()
    # Pasamos la columna a "object" para poder meter un texto entre números.
    hematies["unidades"] = hematies["unidades"].astype(object)
    hematies.loc[0, "unidades"] = "1000"
    with pytest.raises(ValueError, match="numérica"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_las_unidades_son_true_false():
    hematies = leer_hematies_ficticios()
    # Toda la columna pasa a ser True: pandas la trataría como números.
    hematies["unidades"] = True
    with pytest.raises(ValueError, match="numérica"):
        comprobar_hematies(hematies)


@pytest.mark.parametrize("anio_malo", [2023.5, "2023a"])
def test_preparar_falla_si_el_anio_no_es_entero(anio_malo):
    # Una tabla mínima con las mismas columnas que el Excel.
    tabla = pd.DataFrame({
        "Año": [anio_malo],
        "Provincia": ["Ávila"],
        "Componente": ["Hematíes"],
        "Unidades transfundidas (públicos + privados)": [1000],
    })
    # Antes, 2023.5 se convertía en 2023 sin avisar.
    with pytest.raises(ValueError, match="no son números enteros"):
        preparar_hematies(tabla)


def leer_tabla_ficticia():
    """Lee el CSV ficticio tal cual, como si fuera la hoja del Excel.

    Ojo: por la nota del final, la columna Año se lee como texto ("2023").
    """
    return pd.read_csv(RUTA_FICTICIO)


def test_comprobar_falla_si_hay_una_fila_duplicada():
    hematies = leer_hematies_ficticios()
    # Copiamos la primera fila y la pegamos al final: Ávila 2023 sale dos veces.
    fila_repetida = hematies.iloc[[0]]
    hematies = pd.concat([hematies, fila_repetida], ignore_index=True)
    with pytest.raises(ValueError, match="duplicad"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_hay_duplicados_tras_limpiar_el_nombre():
    tabla = leer_tabla_ficticia()
    # Añadimos otra fila de Ávila 2023 escrita "Ávila " (con espacio).
    # Al limpiar el nombre, las dos filas son la misma provincia.
    fila = tabla[(tabla["Provincia"] == "Ávila") & (pd.to_numeric(tabla["Año"], errors="coerce") == 2023)
                 & (tabla["Componente"] == "Hematíes")].copy()
    assert len(fila) == 1
    fila["Provincia"] = "Ávila "
    tabla = pd.concat([tabla, fila], ignore_index=True)
    hematies = preparar_hematies(tabla)
    with pytest.raises(ValueError, match="duplicad"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_falta_un_anio():
    hematies = leer_hematies_ficticios()
    # Quitamos todas las filas de 2023: solo queda 2024.
    hematies = hematies[hematies["anio"] != 2023]
    with pytest.raises(ValueError, match="Faltan"):
        comprobar_hematies(hematies, anios_esperados=[2023, 2024])


def test_comprobar_falla_si_sobra_un_anio():
    hematies = leer_hematies_ficticios()
    # Solo esperamos 2023, pero en la tabla también está 2024.
    with pytest.raises(ValueError, match="Sobran"):
        comprobar_hematies(hematies, anios_esperados=[2023])


def test_comprobar_falla_si_la_tabla_esta_vacia():
    # Una tabla vacía pero con los mismos tipos que da preparar_hematies.
    tabla_vacia = pd.DataFrame({
        "anio": pd.Series(dtype="int64"),
        "provincia": pd.Series(dtype="object"),
        "unidades": pd.Series(dtype="float64"),
    })
    with pytest.raises(ValueError, match="Hay 0 provincias"):
        comprobar_hematies(tabla_vacia)


def test_comprobar_falla_si_hay_una_provincia_que_no_es_de_cyl():
    hematies = leer_hematies_ficticios()
    # Cambiamos Ávila por Madrid: sigue habiendo 9 provincias, pero una está mal.
    es_avila = hematies["provincia"] == "Ávila"
    hematies.loc[es_avila, "provincia"] = "Madrid"
    with pytest.raises(ValueError, match="no son de Castilla y León"):
        comprobar_hematies(hematies)


@pytest.mark.parametrize("nombre_mal_escrito", ["ÁVILA", "Avila"])
def test_comprobar_falla_si_la_provincia_no_es_el_nombre_oficial(nombre_mal_escrito):
    hematies = leer_hematies_ficticios()
    # La limpieza no arregla mayúsculas ni tildes que faltan: deben fallar.
    es_avila = hematies["provincia"] == "Ávila"
    hematies.loc[es_avila, "provincia"] = nombre_mal_escrito
    with pytest.raises(ValueError, match="no son de Castilla y León"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_hay_tipos_mezclados_en_provincia():
    hematies = leer_hematies_ficticios()
    # Pasamos la columna a "object" para poder meter un número entre textos.
    hematies["provincia"] = hematies["provincia"].astype(object)
    es_avila = hematies["provincia"] == "Ávila"
    es_2023 = hematies["anio"] == 2023
    es_2024 = hematies["anio"] == 2024
    # Ávila 2023 pasa a ser el número 1 y Ávila 2024 pasa a ser "Madrid".
    hematies.loc[es_avila & es_2023, "provincia"] = 1
    hematies.loc[es_avila & es_2024, "provincia"] = "Madrid"
    # Debe dar nuestro ValueError, no un TypeError al ordenar el mensaje.
    with pytest.raises(ValueError, match="no son de Castilla y León"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_falta_una_provincia_en_todos_los_anios():
    hematies = leer_hematies_ficticios()
    # Sin Ávila en ningún año quedan 8 provincias en total.
    hematies = hematies[hematies["provincia"] != "Ávila"]
    with pytest.raises(ValueError, match="Hay 8 provincias"):
        comprobar_hematies(hematies)


def test_comprobar_falla_si_falta_una_provincia_en_un_anio():
    hematies = leer_hematies_ficticios()
    # Quitamos Ávila solo en 2023. En total siguen saliendo 9 provincias
    # (Ávila está en 2024), pero 2023 tiene un hueco.
    es_avila_2023 = (hematies["provincia"] == "Ávila") & (hematies["anio"] == 2023)
    hematies = hematies[~es_avila_2023]
    with pytest.raises(ValueError, match="El año 2023 tiene 8 provincias"):
        comprobar_hematies(hematies)


@pytest.mark.parametrize(
    "provincia_sucia",
    ["Ávila ", " Ávila", unicodedata.normalize("NFD", "Ávila")],
)
def test_preparar_limpia_el_nombre_de_la_provincia(provincia_sucia):
    # Una tabla mínima con las mismas columnas que el Excel.
    tabla = pd.DataFrame({
        "Año": [2023],
        "Provincia": [provincia_sucia],
        "Componente": ["Hematíes"],
        "Unidades transfundidas (públicos + privados)": [1000],
    })
    hematies = preparar_hematies(tabla)
    assert hematies.loc[0, "provincia"] == "Ávila"


@pytest.mark.parametrize(
    "componente_sucio",
    ["Hematíes ", unicodedata.normalize("NFD", "Hematíes")],
)
def test_preparar_no_pierde_hematies_con_componente_sucio(componente_sucio):
    tabla = leer_tabla_ficticia()
    # Estropeamos el texto del componente en los hematíes de 2023.
    es_hematies_2023 = (tabla["Componente"] == "Hematíes") & (pd.to_numeric(tabla["Año"], errors="coerce") == 2023)
    assert es_hematies_2023.sum() == 9
    tabla.loc[es_hematies_2023, "Componente"] = componente_sucio
    hematies = preparar_hematies(tabla)
    # Si la limpieza no funcionara, se perderían las 9 filas de 2023.
    assert len(hematies) == 18


# El Excel no está en git. Si alguien no lo tiene, este test se salta
# en vez de fallar.
@pytest.mark.skipif(not RUTA_EXCEL.exists(), reason="Falta el Excel en data/raw")
def test_excel_real():
    tabla = leer_hoja_ancla(RUTA_EXCEL)
    hematies = preparar_hematies(tabla)

    anios_f01 = list(range(2018, 2026))
    assert comprobar_hematies(hematies, anios_esperados=anios_f01) is True
    assert len(hematies) == 72
    assert hematies["provincia"].nunique() == 9
    assert sorted(hematies["anio"].unique()) == [
        2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025
    ]

    datos_2024 = hematies[hematies["anio"] == 2024]
    datos_2025 = hematies[hematies["anio"] == 2025]
    valladolid_2024 = datos_2024[datos_2024["provincia"] == "Valladolid"]

    assert datos_2024["unidades"].sum() == 94606
    assert datos_2025["unidades"].sum() == 92521
    assert valladolid_2024["unidades"].sum() == 24448

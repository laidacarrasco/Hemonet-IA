"""Tests del bloque B1.

OJO: los números de fixtures/consumo_anual_ficticio.csv son INVENTADOS.
Solo sirven para probar el código sin necesitar el Excel real.
"""

from pathlib import Path

import pandas as pd
import pytest

from synthetic_dataset.src.b1_consumo_anual import (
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

    # 2 años x 9 provincias = 18 filas. Si quedara alguna fila de plasma
    # o la nota del final, habría más.
    assert len(hematies) == 18

    # En el CSV todos los hematíes son de 1000 o más y todo el plasma es de 100
    # o menos, así que un número pequeño sería plasma que se ha colado.
    assert hematies["unidades"].min() >= 1000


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


# El Excel no está en git. Si alguien no lo tiene, este test se salta
# en vez de fallar.
@pytest.mark.skipif(not RUTA_EXCEL.exists(), reason="Falta el Excel en data/raw")
def test_excel_real():
    tabla = leer_hoja_ancla(RUTA_EXCEL)
    hematies = preparar_hematies(tabla)

    assert comprobar_hematies(hematies) is True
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

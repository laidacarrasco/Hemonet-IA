"""Tests del bloque B3 (composición por causas)."""

from pathlib import Path

import pandas as pd
import pytest

from synthetic_dataset.src.b3_composicion import (
    comprobar_composicion,
    comprobar_reparto,
    generar_composicion,
    leer_composicion,
    repartir_con_restos_mayores,
    repartir_por_causas,
)

RUTA_F01 = Path(__file__).parent.parent / "data" / "processed" / "F01_Ancla.csv"


def test_la_composicion_del_config_es_correcta():
    composicion = leer_composicion()
    assert comprobar_composicion(composicion) is True
    # Porcentajes de la hoja F29_Composicion, redondeados a 2 decimales.
    porcentajes = (composicion.set_index("causa")["fraccion"] * 100).round(2)
    assert porcentajes["cirugia_procedimientos"] == 27.96
    assert porcentajes["neoplasias"] == 26.34
    assert porcentajes["residual"] == 2.05


def test_restos_mayores_reproduce_el_ejemplo_de_f29():
    # Ejemplo de la hoja F29_Composicion: CyL 2024 = 94.606 unidades.
    composicion = leer_composicion()
    reparto = repartir_con_restos_mayores(94606, composicion["fraccion"].tolist())
    assert sum(reparto) == 94606
    assert reparto == [26450, 24919, 7295, 11588, 4504, 3570, 3371, 9800, 1173, 1936]


def test_comprobar_reparto_falla_si_no_cuadra_con_f01():
    hematies = pd.DataFrame({"anio": [2024], "provincia": ["Ávila"], "unidades": [1000]})
    reparto = repartir_por_causas(hematies, leer_composicion())
    assert comprobar_reparto(reparto, hematies) is True
    # Quitamos una unidad a una causa: la suma ya no es 1000.
    reparto.loc[0, "unidades"] -= 1
    with pytest.raises(ValueError, match="no coincide"):
        comprobar_reparto(reparto, hematies)


@pytest.mark.skipif(not RUTA_F01.exists(), reason="Falta data/processed/F01_Ancla.csv")
def test_datos_reales_de_f01():
    reparto = generar_composicion(RUTA_F01)
    # 8 años x 9 provincias x 10 causas
    assert len(reparto) == 720
    cyl_2024 = reparto[reparto["anio"] == 2024]["unidades"].sum()
    assert cyl_2024 == 94606

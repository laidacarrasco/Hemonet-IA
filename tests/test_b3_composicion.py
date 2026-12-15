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
    reparto = repartir_con_restos_mayores(94606, composicion["unidades_2019"].tolist())
    assert sum(reparto) == 94606
    assert reparto == [26450, 24919, 7295, 11588, 4504, 3570, 3371, 9800, 1173, 1936]


def test_restos_mayores_empate_exacto_no_depende_de_decimales():
    # Con 426 unidades, circulatorio (791) y obstetricia (206) tienen el mismo
    # resto exacto (4686/16614). El empate se da a la causa que va antes.
    composicion = leer_composicion()
    reparto = dict(zip(
        composicion["causa"],
        repartir_con_restos_mayores(426, composicion["unidades_2019"].tolist()),
    ))
    assert sum(reparto.values()) == 426
    assert reparto["circulatorio"] == 21
    assert reparto["obstetricia"] == 5


def test_causa_vacia_o_mal_escrita_falla():
    composicion = leer_composicion()
    mal_escrita = composicion.copy()
    mal_escrita.loc[1, "causa"] = "neoplassias"
    with pytest.raises(ValueError, match="lista prevista"):
        comprobar_composicion(mal_escrita)

    hematies = pd.DataFrame({"anio": [2024], "provincia": ["Ávila"], "unidades": [1000]})
    reparto = repartir_por_causas(hematies, composicion)
    reparto.loc[0, "causa"] = ""
    with pytest.raises(ValueError, match="lista prevista"):
        comprobar_reparto(reparto, hematies)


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

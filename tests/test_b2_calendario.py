"""Tests del bloque B2 (calendario y festivos).

Los primeros tests usan festivos inventados, escritos aquí mismo. Los últimos
usan los datos reales de F11 y F03 exportados a data/processed/ y se saltan si
esos CSV no están (hay que ejecutar antes el exportador).
"""

from pathlib import Path

import pandas as pd
import pytest

from synthetic_dataset.src.b2_calendario import (
    AMBITO_AUTONOMICO,
    AMBITO_LOCAL,
    comprobar_calendario,
    comprobar_dias_habiles_con_f03,
    comprobar_festivos,
    contar_dias_habiles,
    crear_calendario,
    generar_calendario,
    marcar_festivos,
    preparar_festivos,
)

CARPETA_PROCESADOS = Path(__file__).parent.parent / "data" / "processed"
RUTA_FESTIVOS = CARPETA_PROCESADOS / "F11_Datos.csv"
RUTA_F03 = CARPETA_PROCESADOS / "F03_CyL_anual.csv"
HAY_DATOS_REALES = RUTA_FESTIVOS.exists() and RUTA_F03.exists()


def festivos_inventados():
    """Dos festivos de 2024 inventados para probar el marcado."""
    return pd.DataFrame({
        "anio": [2024, 2024],
        # Lunes 9 de diciembre (autonómico) y lunes 13 de mayo (solo Valladolid)
        "fecha": pd.to_datetime(["2024-12-09", "2024-05-13"]),
        "ambito": [AMBITO_AUTONOMICO, AMBITO_LOCAL],
        "provincia": ["Todas", "Valladolid"],
    })


def test_el_calendario_tiene_366_dias_en_2024_y_365_en_2025():
    calendario = crear_calendario([2024, 2025])
    # 9 provincias x (366 + 365) días
    assert len(calendario) == 9 * (366 + 365)
    assert comprobar_calendario(calendario, [2024, 2025]) is True


def test_marca_bien_fin_de_semana_festivos_y_laborables():
    calendario = marcar_festivos(crear_calendario([2024]), festivos_inventados())

    def dia(fecha, provincia):
        es_dia = (calendario["fecha"] == fecha) & (calendario["provincia"] == provincia)
        return calendario[es_dia].iloc[0]

    # Sábado 7 de diciembre: fin de semana, no laborable.
    assert not dia("2024-12-07", "Burgos")["laborable"]
    # Lunes 9 de diciembre: festivo autonómico en todas las provincias.
    assert not dia("2024-12-09", "Burgos")["laborable"]
    assert dia("2024-12-09", "Burgos")["festivo_autonomico"]
    # Lunes 13 de mayo: laborable en la comunidad, pero festivo local en Valladolid.
    assert dia("2024-05-13", "Valladolid")["laborable"]
    assert not dia("2024-05-13", "Valladolid")["laborable_con_locales"]
    # En Burgos el 13 de mayo es un día normal.
    assert dia("2024-05-13", "Burgos")["laborable_con_locales"]


def test_comprobar_calendario_falla_si_un_dia_se_repite():
    calendario = crear_calendario([2024])
    # Cambiamos el 2 de enero de Burgos por el 1 de enero: siguen siendo 366
    # filas en Burgos, pero el 1 de enero sale dos veces y falta el 2.
    es_2_enero_burgos = (calendario["fecha"] == "2024-01-02") & (calendario["provincia"] == "Burgos")
    calendario.loc[es_2_enero_burgos, "fecha"] = pd.Timestamp("2024-01-01")
    with pytest.raises(ValueError, match="repetidos"):
        comprobar_calendario(calendario, [2024])


def test_preparar_festivos_quita_la_hora():
    tabla = pd.DataFrame({
        "Año": [2024],
        "Fecha de disfrute (día inhábil)": ["2024-05-13 12:00"],
        "Ámbito": [AMBITO_LOCAL],
        "Provincia": ["Valladolid"],
    })
    festivos = preparar_festivos(tabla)
    # Con la hora quitada, el festivo coincide con el día del calendario.
    calendario = marcar_festivos(crear_calendario([2024]), festivos)
    assert calendario["festivo_local"].sum() == 1


def test_comprobar_festivos_falla_si_faltan_festivos():
    # Solo hay 1 festivo autonómico en 2024 y deberían ser 12.
    with pytest.raises(ValueError, match="festivos autonómicos"):
        comprobar_festivos(festivos_inventados(), [2024])


@pytest.mark.skipif(not HAY_DATOS_REALES, reason="Faltan los CSV de F11 y F03 en data/processed")
def test_datos_reales_de_f11():
    calendario = generar_calendario(RUTA_FESTIVOS, list(range(2018, 2026)))

    # 252 días hábiles en 2024 y los mismos que usa F03 en 2018-2024.
    dias_habiles = contar_dias_habiles(calendario)
    assert dias_habiles[2024] == 252
    assert comprobar_dias_habiles_con_f03(dias_habiles, pd.read_csv(RUTA_F03)) is True

    valladolid = calendario[calendario["provincia"] == "Valladolid"].set_index("fecha")
    # La Inmaculada de 2024 (domingo 8) se disfrutó el lunes 9.
    assert valladolid.loc["2024-12-09", "festivo_autonomico"]
    assert not valladolid.loc["2024-12-08", "festivo_autonomico"]
    # Santiago (25 de julio) no es festivo en Castilla y León en 2024.
    assert valladolid.loc["2024-07-25", "laborable"]

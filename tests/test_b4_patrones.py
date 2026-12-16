"""Tests del bloque B4 (patrones temporales por causa)."""

from pathlib import Path

import pandas as pd
import pytest

from synthetic_dataset.src.b2_calendario import generar_calendario
from synthetic_dataset.src.b4_patrones import (
    aplicar_desfase,
    comprobar_configuracion,
    comprobar_patrones,
    generar_patrones,
    leer_configuracion,
    pesos_de_componente,
)

RUTA_F11 = Path(__file__).parent.parent / "data" / "processed" / "F11_Datos.csv"
hay_datos = pytest.mark.skipif(not RUTA_F11.exists(), reason="Falta data/processed/F11_Datos.csv")


def test_configuracion_falla_si_las_fracciones_no_suman_1():
    indices_mes, indices_semana, componentes = leer_configuracion()
    assert comprobar_configuracion(indices_mes, indices_semana, componentes) is True
    componentes.loc[componentes["componente"] == "urgente", "fraccion"] = 0.5
    with pytest.raises(ValueError, match="sumar 1"):
        comprobar_configuracion(indices_mes, indices_semana, componentes)


def test_configuracion_falla_si_un_perfil_mezcla_tipos_de_indice():
    indices_mes, indices_semana, componentes = leer_configuracion()
    cambiar = (indices_mes["perfil"] == "cirugia_programada") & (indices_mes["anio"] == 2020)
    indices_mes.loc[cambiar, "tipo_indice"] = "por_dia"
    with pytest.raises(ValueError, match="mezclar tipos"):
        comprobar_configuracion(indices_mes, indices_semana, componentes)


@hay_datos
def test_cirugia_programada_respeta_el_reparto_mensual_de_f03():
    # El índice de F03 ya es el total del mes: los laborables solo reparten
    # dentro del mes, no deben cambiar cuánto le toca a cada mes.
    calendario = generar_calendario(anios=[2024]).reset_index(drop=True)
    indices_mes, indices_semana, componentes = leer_configuracion()
    programada = componentes[componentes["componente"] == "programada"].iloc[0].copy()
    programada["desfase"] = ""
    pesos = pesos_de_componente(calendario, indices_mes, indices_semana, programada)

    valladolid = calendario["provincia"] == "Valladolid"
    por_mes = pesos[valladolid].groupby(calendario.loc[valladolid, "mes"]).sum()
    tipico = indices_mes[(indices_mes["perfil"] == "cirugia_programada") & indices_mes["anio"].isna()]
    esperado = (tipico["indice"] / tipico["indice"].sum()).to_numpy()
    assert por_mes.to_numpy() == pytest.approx(esperado)
    # Sábado, domingo y festivo (Inmaculada el lunes 9-12-2024): sin operaciones.
    dias = calendario.loc[valladolid, "fecha"]
    assert pesos[valladolid][dias.dt.dayofweek >= 5].sum() == 0
    assert pesos[valladolid][dias == "2024-12-09"].iloc[0] == 0


@hay_datos
def test_desfase_usa_fechas_reales():
    calendario = generar_calendario(anios=[2020, 2025]).reset_index(drop=True)
    valladolid = calendario[calendario["provincia"] == "Valladolid"]
    # Un 1 en el viernes 6-3-2020 y en el martes 31-12-2020; 0 en el resto.
    pesos = pd.Series(0.0, index=calendario.index)
    pesos.loc[valladolid.index[valladolid["fecha"].isin(pd.to_datetime(["2020-03-06", "2020-12-31"]))]] = 1.0
    movidos = aplicar_desfase(pesos, calendario, [0.6, 0.3, 0.1])
    por_fecha = movidos[valladolid.index].set_axis(valladolid["fecha"])
    assert por_fecha[pd.Timestamp("2020-03-07")] == pytest.approx(0.3)  # sábado
    assert por_fecha[pd.Timestamp("2020-03-08")] == pytest.approx(0.1)  # domingo
    # 2021-2024 no están: nada del 31-12-2020 puede llegar a enero de 2025.
    assert por_fecha[pd.Timestamp("2025-01-01")] == 0
    assert por_fecha[pd.Timestamp("2025-01-02")] == 0


@hay_datos
def test_comprobar_patrones_detecta_un_dia_fuera_del_calendario():
    calendario = generar_calendario(anios=[2024])
    patrones = generar_patrones(anios=[2024])
    patrones.loc[0, "fecha"] = pd.Timestamp("2099-01-01")
    with pytest.raises(ValueError, match="no coinciden"):
        comprobar_patrones(patrones, calendario)


@hay_datos
def test_datos_reales():
    patrones = generar_patrones()
    # 2.922 días de 2018-2025 x 9 provincias x 10 causas
    assert len(patrones) == 2922 * 9 * 10
    sumas = patrones.groupby(["anio", "provincia", "causa"])["peso"].sum()
    assert sumas.to_numpy() == pytest.approx(1)

    valladolid = patrones[(patrones["provincia"] == "Valladolid") & (patrones["anio"] == 2024)]
    domingo = valladolid[valladolid["fecha"] == pd.Timestamp("2024-03-03")].set_index("causa")["peso"]
    # Domingo: sin hospital de día (escenario A) y con urgencias.
    assert domingo["neoplasias"] == 0
    assert domingo["digestivo"] > 0
    # Escenario B: neoplasias también en fin de semana.
    escenario_b = generar_patrones(anios=[2024], escenario="B")
    domingo_b = escenario_b[(escenario_b["provincia"] == "Valladolid")
                            & (escenario_b["fecha"] == pd.Timestamp("2024-03-03"))]
    assert domingo_b.set_index("causa")["peso"]["neoplasias"] > 0

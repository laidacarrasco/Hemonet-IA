"""B4: reparte la sangre de cada causa entre los días del año.

Qué hace: para cada año, provincia y causa calcula un PESO por día. Los pesos
de un año suman 1, así que B4 no cambia el total anual de B3: solo dice qué
parte de ese total cae cada día. B5 multiplicará las unidades de B3 por estos
pesos (demanda esperada).

Cómo se calcula el peso de un día:
    peso = índice del mes x índice del día de la semana (con la regla de festivos)
y después se divide por la suma del año para que los pesos sumen 1.

Cada causa puede tener varios COMPONENTES con su propio ritmo. Por ejemplo,
«cirugía y procedimientos» es una parte programada (solo laborables, perfil
mensual de F03) y otra urgente (todos los días, perfil de urgencias de F19).
El peso de la causa es la media de sus componentes según su fracción.

Todo lo que es número está en synthetic_dataset/config/:
- b4_indices_mes.csv: índices mensuales de cada perfil (F03, F19, F09, F27...).
- b4_indices_semana.csv: índices por día de la semana (0 = lunes ... 6 = domingo).
- b4_componentes.csv: qué perfiles usa cada causa, en qué fracción, la regla de
  festivos y, si hace falta, el desfase entre operación y transfusión.

Qué es dato y qué es hipótesis está en la columna «tipo» de b4_componentes.csv
y en docs/registro_de_trabajo.md. Lo más importante:
- Los índices de F03, F19, F09, F27 y cadera son datos de Castilla y León.
- Aplicar el ritmo de las urgencias a causas médicas es una aproximación.
- Las fracciones (cirugía urgente 0,401, tráfico 0,033), el «solo laborables»
  de neoplasias y sangre (escenario A; el B los reparte por igual) y el
  desfase 0,6 / 0,3 / 0,1 son hipótesis.
- Multiplicar índice de mes por índice de semana supone que los dos efectos
  son independientes (separables).
- Bordes: a principios de 2018 falta el desfase de 2017 y a finales de 2025 se
  pierde lo que iría a 2026; se vuelve a normalizar para conservar el total.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from synthetic_dataset.src.b2_calendario import generar_calendario
from synthetic_dataset.src.b3_composicion import CAUSAS

CARPETA_RAIZ = Path(__file__).resolve().parents[2]
CARPETA_CONFIG = CARPETA_RAIZ / "synthetic_dataset" / "config"
RUTA_INDICES_MES = CARPETA_CONFIG / "b4_indices_mes.csv"
RUTA_INDICES_SEMANA = CARPETA_CONFIG / "b4_indices_semana.csv"
RUTA_COMPONENTES = CARPETA_CONFIG / "b4_componentes.csv"
RUTA_SALIDA = CARPETA_RAIZ / "data" / "processed" / "b4_patrones_diarios.csv"
ANIOS_F01 = list(range(2018, 2026))

TIPOS_INDICE = {"total_mes", "por_dia"}
REGLAS_FESTIVO = {"factor", "domingo", "cero", "ninguna"}
DOMINGO = 6
# Margen para comparar sumas con decimales (por ejemplo 0,9999999 frente a 1).
TOLERANCIA = 1e-9


def leer_configuracion(ruta_mes=RUTA_INDICES_MES, ruta_semana=RUTA_INDICES_SEMANA,
                       ruta_componentes=RUTA_COMPONENTES):
    """Lee los tres CSV de configuración de B4.

    Devuelve: (indices_mes, indices_semana, componentes).
    En indices_mes, la columna anio vacía significa «todos los años».
    """
    indices_mes = pd.read_csv(ruta_mes, dtype={"anio": "Int64"})
    indices_semana = pd.read_csv(ruta_semana)
    componentes = pd.read_csv(ruta_componentes, dtype={"desfase": "str"})
    return indices_mes, indices_semana, componentes


def leer_desfase(texto):
    """Convierte "0.6;0.3;0.1" en [0.6, 0.3, 0.1]. Vacío = sin desfase ([1.0])."""
    if pd.isna(texto) or str(texto).strip() == "":
        return [1.0]
    return [float(parte) for parte in str(texto).split(";")]


def comprobar_configuracion(indices_mes, indices_semana, componentes):
    """Comprueba que los tres CSV tienen sentido antes de usarlos.

    Devuelve: True si todo está bien. Si algo falla, lanza un ValueError.
    """
    # Meses: cada perfil (y año, si lo tiene) debe tener los 12 meses una vez.
    if not indices_mes["tipo_indice"].isin(TIPOS_INDICE).all():
        raise ValueError(f"tipo_indice debe ser uno de {sorted(TIPOS_INDICE)}.")
    if (indices_mes["indice"] < 0).any() or indices_mes["indice"].isna().any():
        raise ValueError("Hay índices mensuales vacíos o negativos.")
    clave_mes = indices_mes.assign(anio=indices_mes["anio"].fillna(0))
    for (perfil, anio), grupo in clave_mes.groupby(["perfil", "anio"]):
        if sorted(grupo["mes"]) != list(range(1, 13)):
            raise ValueError(f"El perfil mensual {perfil} ({anio}) no tiene los 12 meses una vez.")
    # El tipo se mira en TODO el perfil (todos sus años): el cálculo usa uno solo.
    tipos = indices_mes.groupby("perfil")["tipo_indice"].nunique()
    if (tipos != 1).any():
        raise ValueError("Un perfil mensual no puede mezclar tipos de índice.")
    perfiles_sin_anio = set(indices_mes.loc[indices_mes["anio"].isna(), "perfil"])
    if set(indices_mes["perfil"]) - perfiles_sin_anio:
        raise ValueError("Cada perfil mensual necesita una versión para todos los años (anio vacío).")

    # Semana: cada perfil con los 7 días una vez.
    if (indices_semana["indice"] < 0).any() or indices_semana["indice"].isna().any():
        raise ValueError("Hay índices semanales vacíos o negativos.")
    for perfil, grupo in indices_semana.groupby("perfil"):
        if sorted(grupo["dia_semana"]) != list(range(7)):
            raise ValueError(f"El perfil semanal {perfil} no tiene los 7 días una vez.")

    # Componentes: causas conocidas, perfiles que existen, fracciones que suman 1.
    if set(componentes["causa"]) != set(CAUSAS):
        raise ValueError("Las causas de b4_componentes.csv no son las 10 de B3.")
    if componentes.duplicated(subset=["causa", "componente"]).any():
        raise ValueError("Hay componentes repetidos.")
    if not componentes["perfil_mes"].isin(indices_mes["perfil"]).all():
        raise ValueError("Algún componente usa un perfil mensual que no existe.")
    if not componentes["perfil_semana"].isin(indices_semana["perfil"]).all():
        raise ValueError("Algún componente usa un perfil semanal que no existe.")
    if not componentes["regla_festivo"].isin(REGLAS_FESTIVO).all():
        raise ValueError(f"regla_festivo debe ser una de {sorted(REGLAS_FESTIVO)}.")
    if not componentes["usa_festivo_local"].isin(["si", "no"]).all():
        raise ValueError("usa_festivo_local debe ser «si» o «no».")
    if ((componentes["fraccion"] <= 0) | (componentes["fraccion"] > 1)).any():
        raise ValueError("Las fracciones deben estar entre 0 (sin incluir) y 1.")
    sumas = componentes.groupby("causa")["fraccion"].sum()
    if ((sumas - 1).abs() > TOLERANCIA).any():
        raise ValueError("Las fracciones de los componentes de cada causa deben sumar 1.")
    for texto in componentes["desfase"]:
        desfase = leer_desfase(texto)
        if any(peso < 0 for peso in desfase) or abs(sum(desfase) - 1) > TOLERANCIA:
            raise ValueError(f"El desfase {texto} debe tener pesos no negativos que sumen 1.")
    return True


def indice_mes_por_dia(calendario, indices_mes, perfil):
    """Pone a cada día el índice de su mes, usando el del año si existe.

    Devuelve: (serie con el índice de cada día, tipo de índice del perfil).
    """
    tabla = indices_mes[indices_mes["perfil"] == perfil]
    generico = tabla[tabla["anio"].isna()].set_index("mes")["indice"]
    propio = tabla[tabla["anio"].notna()].set_index(["anio", "mes"])["indice"]

    indice = calendario["mes"].map(generico)
    if not propio.empty:
        claves = pd.MultiIndex.from_arrays([calendario["anio"], calendario["mes"]])
        indice_propio = pd.Series(propio.reindex(claves).to_numpy(), index=calendario.index)
        indice = indice_propio.fillna(indice)
    return indice.astype(float), tabla["tipo_indice"].iloc[0]


def indice_semana_por_dia(calendario, indices_semana, componente):
    """Pone a cada día su índice de día de la semana y aplica la regla de festivos.

    Reglas (columna regla_festivo):
    - factor: el festivo de lunes a viernes vale su día x factor_festivo
      (F19: un festivo tiene un 6 % menos de urgencias que un día igual normal).
    - domingo: el festivo de lunes a viernes vale como un domingo (S-F11b).
    - cero: el festivo no tiene actividad (cirugía programada, hospital de día).
    - ninguna: el festivo no cambia nada.
    """
    tabla = indices_semana[indices_semana["perfil"] == componente["perfil_semana"]]
    por_dia = tabla.set_index("dia_semana")["indice"]
    indice = calendario["dia_semana"].map(por_dia).astype(float)

    festivo = calendario["festivo_autonomico"].copy()
    if componente["usa_festivo_local"] == "si":
        festivo = festivo | calendario["festivo_local"]
    festivo_entre_semana = festivo & ~calendario["fin_de_semana"]

    regla = componente["regla_festivo"]
    if regla == "factor":
        indice = indice.where(~festivo_entre_semana, indice * componente["factor_festivo"])
    elif regla == "domingo":
        indice = indice.where(~festivo_entre_semana, por_dia[DOMINGO])
    elif regla == "cero":
        indice = indice.where(~festivo, 0.0)
    return indice


def aplicar_desfase(pesos, calendario, desfase):
    """Reparte el peso de cada día entre ese día y los siguientes.

    Ejemplo: con [0,6, 0,3, 0,1], de la sangre de una operación del jueves el
    60 % se usa el jueves, el 30 % el viernes y el 10 % el sábado.
    Se hace por provincia sobre las fechas reales: el 31 de diciembre pasa al
    1 de enero solo si ese año siguiente también está en el calendario. Si se
    piden años sueltos (por ejemplo 2020 y 2025), no se pasa nada entre ellos.
    """
    if len(desfase) == 1:
        return pesos
    resultado = pd.Series(0.0, index=pesos.index)
    for _, filas in calendario.groupby("provincia").groups.items():
        fechas = calendario.loc[filas, "fecha"]
        # Serie con TODOS los días entre la primera y la última fecha; los días
        # que no están en el calendario valen 0 y cortan el desfase.
        todos_los_dias = pd.date_range(fechas.min(), fechas.max(), freq="D")
        serie = pd.Series(pesos.loc[filas].to_numpy(), index=fechas.to_numpy())
        serie = serie.reindex(todos_los_dias, fill_value=0.0)
        movidos = np.convolve(serie.to_numpy(), desfase)[: len(serie)]
        movidos = pd.Series(movidos, index=todos_los_dias)
        resultado.loc[filas] = movidos.loc[fechas.to_numpy()].to_numpy()
    return resultado


def normalizar_por_anio(pesos, calendario):
    """Divide cada peso por la suma de su año y provincia, para que sumen 1."""
    suma = pesos.groupby([calendario["anio"], calendario["provincia"]]).transform("sum")
    if (suma <= 0).any():
        raise ValueError("Hay un año y provincia sin ningún día con actividad.")
    return pesos / suma


def pesos_de_componente(calendario, indices_mes, indices_semana, componente):
    """Calcula el peso diario de un componente (suma 1 por año y provincia)."""
    mes, tipo = indice_mes_por_dia(calendario, indices_mes, componente["perfil_mes"])
    semana = indice_semana_por_dia(calendario, indices_semana, componente)

    if tipo == "total_mes":
        # El índice dice cuánto se hace en TODO el mes (F03 ya incluye las
        # vacaciones y los festivos): se reparte entre los días del mes según
        # su índice de semana. Así no se cuentan dos veces los laborables.
        grupo = [calendario["anio"], calendario["mes"], calendario["provincia"]]
        suma_mes = semana.groupby(grupo).transform("sum")
        if ((suma_mes <= 0) & (mes > 0)).any():
            raise ValueError(f"Un mes con actividad no tiene días válidos ({componente['componente']}).")
        pesos = (mes * semana / suma_mes.where(suma_mes > 0, 1)).fillna(0.0)
    else:
        # Índice «por día»: cuánto se hace un día medio de ese mes.
        pesos = mes * semana

    pesos = normalizar_por_anio(pesos, calendario)
    desfase = leer_desfase(componente["desfase"])
    if len(desfase) > 1:
        pesos = normalizar_por_anio(aplicar_desfase(pesos, calendario, desfase), calendario)
    return pesos


def aplicar_escenario(componentes, escenario="A"):
    """Elige el escenario de sensibilidad para neoplasias y sangre no neoplásica.

    - A (base): solo laborables (hipótesis de hospital de día).
    - B: todos los días por igual (no hay datos del patrón semanal).
    Ninguno de los dos añade números nuevos. En B8 se contrastarán con el
    patrón semanal del total de F29.
    """
    if escenario not in {"A", "B"}:
        raise ValueError("El escenario debe ser «A» o «B».")
    componentes = componentes.copy()
    if escenario == "B":
        dia = componentes["componente"] == "hospital_dia"
        componentes.loc[dia, "perfil_semana"] = "plano"
        componentes.loc[dia, "regla_festivo"] = "ninguna"
        componentes.loc[dia, "usa_festivo_local"] = "no"
    return componentes


def calcular_patrones(calendario, indices_mes, indices_semana, componentes):
    """Calcula el peso diario de cada causa.

    Recibe: el calendario de B2 y la configuración de B4.
    Devuelve: una tabla con fecha, anio, provincia, causa y peso. Los pesos de
    cada año, provincia y causa suman 1.
    """
    calendario = calendario.reset_index(drop=True)
    trozos = []
    for causa in CAUSAS:
        peso_causa = pd.Series(0.0, index=calendario.index)
        for _, componente in componentes[componentes["causa"] == causa].iterrows():
            peso = pesos_de_componente(calendario, indices_mes, indices_semana, componente)
            peso_causa += componente["fraccion"] * peso
        trozos.append(pd.DataFrame({
            "fecha": calendario["fecha"],
            "anio": calendario["anio"],
            "provincia": calendario["provincia"],
            "causa": causa,
            "peso": peso_causa,
        }))
    return pd.concat(trozos, ignore_index=True)


def comprobar_patrones(patrones, calendario):
    """Comprueba la tabla de pesos.

    Devuelve: True si todo está bien. Si algo falla, lanza un ValueError.
    Comprueba: las 10 causas, una fila por fecha, provincia y causa, todos los
    días del calendario, ningún peso vacío o negativo, y que los pesos de cada
    año, provincia y causa suman 1 (B4 no cambia el total anual).
    """
    if set(patrones["causa"]) != set(CAUSAS):
        raise ValueError("Los patrones no tienen exactamente las 10 causas de B3.")
    if patrones.duplicated(subset=["fecha", "provincia", "causa"]).any():
        raise ValueError("Hay filas repetidas de fecha, provincia y causa.")
    # Cada causa debe tener exactamente los mismos días y provincias que B2.
    esperado = set(zip(calendario["fecha"], calendario["provincia"]))
    for causa, grupo in patrones.groupby("causa"):
        if set(zip(grupo["fecha"], grupo["provincia"])) != esperado:
            raise ValueError(f"Los días de {causa} no coinciden con el calendario de B2.")
    if patrones["peso"].isna().any() or (patrones["peso"] < 0).any():
        raise ValueError("Hay pesos vacíos o negativos.")
    sumas = patrones.groupby(["anio", "provincia", "causa"])["peso"].sum()
    if ((sumas - 1).abs() > 1e-6).any():
        raise ValueError("Los pesos de algún año, provincia y causa no suman 1.")
    return True


def generar_patrones(anios=ANIOS_F01, escenario="A"):
    """Hace todo el bloque B4: calendario de B2, configuración, pesos y comprobación."""
    calendario = generar_calendario(anios=anios)
    indices_mes, indices_semana, componentes = leer_configuracion()
    comprobar_configuracion(indices_mes, indices_semana, componentes)
    componentes = aplicar_escenario(componentes, escenario)
    patrones = calcular_patrones(calendario, indices_mes, indices_semana, componentes)
    comprobar_patrones(patrones, calendario)
    return patrones


if __name__ == "__main__":
    # Desde la raíz del repo: python -m synthetic_dataset.src.b4_patrones
    patrones = generar_patrones()
    patrones.to_csv(RUTA_SALIDA, index=False, encoding="utf-8")
    print(f"Patrones guardados en {RUTA_SALIDA} ({len(patrones)} filas).")

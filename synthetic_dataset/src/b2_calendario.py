"""B2: calendario diario por provincia con fines de semana y festivos (fuente F11).

Crea una fila por día y provincia (366 x 9 = 3.294 filas en 2024) y marca en
cada una si es fin de semana, festivo autonómico, festivo local de la capital y
laborable. B4 usará este calendario para aplicar sus hipótesis de
modelización (por ejemplo, que la cirugía programada se concentra en días
laborables). B2 no fija ninguna hipótesis: solo dice qué tipo de día es cada
fecha.

Decisión: se usa la fecha de DISFRUTE. Si un festivo cae en domingo y la Junta
lo pasa al lunes, el día sin actividad programada es el lunes.
"""

from pathlib import Path

import pandas as pd

from synthetic_dataset.src.b1_consumo_anual import PROVINCIAS_CYL, limpiar_texto

# Columnas de la hoja F11_Datos, escritas exactamente igual que en el Excel
COLUMNA_ANIO = "Año"
COLUMNA_FECHA_DISFRUTE = "Fecha de disfrute (día inhábil)"
COLUMNA_AMBITO = "Ámbito"
COLUMNA_PROVINCIA = "Provincia"

# Valores de la columna Ámbito
AMBITO_AUTONOMICO = "CyL (decreto: nacional y autonómico)"
AMBITO_LOCAL = "Local (capital)"

# Lo que dice la normativa cada año
FESTIVOS_AUTONOMICOS_POR_ANIO = 12
FESTIVOS_LOCALES_POR_CAPITAL = 2

# Columna de la hoja F03_CyL_anual con los días hábiles (para comprobar)
COLUMNA_F03_DIAS_HABILES = "Días hábiles CyL según F11"

CARPETA_RAIZ = Path(__file__).resolve().parents[2]
RUTA_FESTIVOS = CARPETA_RAIZ / "data" / "processed" / "F11_Datos.csv"
RUTA_F03 = CARPETA_RAIZ / "data" / "processed" / "F03_CyL_anual.csv"
RUTA_SALIDA = CARPETA_RAIZ / "data" / "processed" / "b2_calendario.csv"
ANIOS_F01 = list(range(2018, 2026))


def preparar_festivos(tabla):
    """Se queda con las columnas útiles de F11_Datos y les pone nombres cortos.

    Recibe: la hoja F11_Datos (del Excel o del CSV exportado).
    Devuelve: una tabla con anio, fecha (de disfrute), ambito y provincia.
    """
    columnas = {
        COLUMNA_ANIO: "anio",
        COLUMNA_FECHA_DISFRUTE: "fecha",
        COLUMNA_AMBITO: "ambito",
        COLUMNA_PROVINCIA: "provincia",
    }
    festivos = tabla[list(columnas)].rename(columns=columnas)

    # Mismo arreglo que en B1: fuera espacios sobrantes y tildes unificadas.
    festivos["ambito"] = festivos["ambito"].apply(limpiar_texto)
    festivos["provincia"] = festivos["provincia"].apply(limpiar_texto)

    # En el CSV la fecha llega como texto ("2024-12-09"): la pasamos a fecha.
    # normalize() quita la hora: si una fecha llegara como "2024-12-09 12:00",
    # no coincidiría con el día del calendario (que es a las 00:00) y ese
    # festivo se perdería sin avisar.
    festivos["fecha"] = pd.to_datetime(festivos["fecha"]).dt.normalize()
    festivos["anio"] = festivos["anio"].astype(int)
    return festivos


def crear_calendario(anios):
    """Crea una fila por cada día de cada año y cada provincia.

    Recibe: la lista de años (por ejemplo [2024] o range(2018, 2026)).
    Devuelve: una tabla con fecha, provincia, anio, mes, dia_semana y
    fin_de_semana. Los años bisiestos salen solos con 366 días.
    """
    trozos = []
    for anio in anios:
        dias = pd.date_range(f"{anio}-01-01", f"{anio}-12-31", freq="D")
        # Todas las combinaciones día x provincia.
        combinaciones = pd.MultiIndex.from_product(
            [dias, PROVINCIAS_CYL], names=["fecha", "provincia"]
        )
        trozos.append(combinaciones.to_frame(index=False))
    calendario = pd.concat(trozos, ignore_index=True)

    calendario["anio"] = calendario["fecha"].dt.year
    calendario["mes"] = calendario["fecha"].dt.month
    # 0 = lunes ... 5 = sábado, 6 = domingo
    calendario["dia_semana"] = calendario["fecha"].dt.dayofweek
    calendario["fin_de_semana"] = calendario["dia_semana"] >= 5
    return calendario


def marcar_festivos(calendario, festivos):
    """Añade al calendario las columnas de festivos y de laborable.

    Recibe: el calendario de crear_calendario y los festivos de preparar_festivos.
    Devuelve: el calendario con festivo_autonomico, festivo_local, laborable y
    laborable_con_locales. Cuál de los dos «laborable» se usa se decide en B4.
    """
    calendario = calendario.copy()

    es_autonomico = festivos["ambito"] == AMBITO_AUTONOMICO
    fechas_autonomicas = festivos.loc[es_autonomico, "fecha"]
    calendario["festivo_autonomico"] = calendario["fecha"].isin(fechas_autonomicas)

    # Un festivo local solo vale en su provincia: miramos la pareja (fecha, provincia).
    es_local = festivos["ambito"] == AMBITO_LOCAL
    locales = festivos.loc[es_local, ["fecha", "provincia"]]
    parejas_locales = pd.MultiIndex.from_frame(locales)
    parejas_calendario = pd.MultiIndex.from_frame(calendario[["fecha", "provincia"]])
    calendario["festivo_local"] = parejas_calendario.isin(parejas_locales)

    calendario["laborable"] = ~calendario["fin_de_semana"] & ~calendario["festivo_autonomico"]
    calendario["laborable_con_locales"] = calendario["laborable"] & ~calendario["festivo_local"]
    return calendario


def comprobar_festivos(festivos, anios_esperados):
    """Comprueba que la tabla de festivos está completa.

    Recibe: los festivos de preparar_festivos y la lista de años.
    Devuelve: True si todo está bien. Si algo falla, lanza un ValueError.
    Comprueba: que cada festivo cae en su año, 12 festivos autonómicos
    distintos cada año y 2 festivos locales en cada capital cada año.
    """
    fuera_de_su_anio = festivos[festivos["fecha"].dt.year != festivos["anio"]]
    if len(fuera_de_su_anio) > 0:
        raise ValueError(f"Hay {len(fuera_de_su_anio)} festivos que no caen en su año.")

    provincias_raras = set(festivos["provincia"]) - set(PROVINCIAS_CYL) - {"Todas"}
    if provincias_raras:
        raise ValueError(
            f"Hay provincias que no son de Castilla y León: {sorted(provincias_raras, key=str)}."
        )

    autonomicos = festivos[festivos["ambito"] == AMBITO_AUTONOMICO]
    locales = festivos[festivos["ambito"] == AMBITO_LOCAL]

    for anio in anios_esperados:
        # Contamos fechas distintas: dos festivos el mismo día quitarían un solo día.
        fechas_anio = autonomicos.loc[autonomicos["anio"] == anio, "fecha"]
        numero = fechas_anio.nunique()
        if numero != FESTIVOS_AUTONOMICOS_POR_ANIO:
            raise ValueError(
                f"El año {anio} tiene {numero} festivos autonómicos "
                f"y debería tener {FESTIVOS_AUTONOMICOS_POR_ANIO}."
            )

        locales_anio = locales[locales["anio"] == anio]
        for provincia in PROVINCIAS_CYL:
            numero = locales_anio.loc[locales_anio["provincia"] == provincia, "fecha"].nunique()
            if numero != FESTIVOS_LOCALES_POR_CAPITAL:
                raise ValueError(
                    f"{provincia} tiene {numero} festivos locales en {anio} "
                    f"y debería tener {FESTIVOS_LOCALES_POR_CAPITAL}."
                )
    return True


def comprobar_calendario(calendario, anios_esperados):
    """Comprueba que el calendario tiene todos los días de cada año y provincia.

    Recibe: el calendario de marcar_festivos y la lista de años.
    Devuelve: True si todo está bien. Si algo falla, lanza un ValueError.
    Comprueba: que no hay días repetidos en una provincia, que cada fecha es
    de su año y que cada provincia tiene 365 o 366 días cada año. Las tres
    juntas aseguran que están todos los días y ninguno dos veces.
    """
    # Contar días no basta: un día repetido y otro que falta darían 365 igual.
    repetidos = calendario.duplicated(subset=["fecha", "provincia"])
    if repetidos.sum() > 0:
        raise ValueError(f"Hay {repetidos.sum()} días repetidos (misma fecha y provincia).")

    fuera_de_su_anio = calendario["fecha"].dt.year != calendario["anio"]
    if fuera_de_su_anio.sum() > 0:
        raise ValueError(f"Hay {fuera_de_su_anio.sum()} filas con una fecha que no es de su año.")

    for anio in anios_esperados:
        # El 31 de diciembre es el día 366 en un año bisiesto y el 365 si no.
        dias_del_anio = pd.Timestamp(anio, 12, 31).dayofyear
        calendario_anio = calendario[calendario["anio"] == anio]
        for provincia in PROVINCIAS_CYL:
            numero = (calendario_anio["provincia"] == provincia).sum()
            if numero != dias_del_anio:
                raise ValueError(
                    f"{provincia} tiene {numero} días en {anio} y debería tener {dias_del_anio}."
                )
    return True


def contar_dias_habiles(calendario):
    """Cuenta los días laborables de cada año en Castilla y León.

    Recibe: el calendario de marcar_festivos.
    Devuelve: una serie con el número de días laborables por año.
    Sin festivos locales, «laborable» es igual en las 9 provincias, así que
    basta con mirar una.
    """
    una_provincia = calendario[calendario["provincia"] == PROVINCIAS_CYL[0]]
    return una_provincia.groupby("anio")["laborable"].sum()


def comprobar_dias_habiles_con_f03(dias_habiles, tabla_f03):
    """Compara los días hábiles calculados con los que usa F03.

    Recibe: la serie de contar_dias_habiles y la hoja F03_CyL_anual.
    Devuelve: True si coinciden en todos los años que tiene F03 (2018-2024).
    Ojo: no es una validación independiente, porque F03 también calcula sus
    días hábiles con F11. Garantiza que B2 y F03 usan el mismo calendario
    laboral y evita inconsistencias entre bloques.
    """
    for _, fila in tabla_f03.iterrows():
        anio = int(fila["Año"])
        esperado = int(fila[COLUMNA_F03_DIAS_HABILES])
        calculado = int(dias_habiles[anio])
        if calculado != esperado:
            raise ValueError(
                f"En {anio} salen {calculado} días hábiles y F03 dice {esperado}."
            )
    return True


def generar_calendario(ruta_festivos=RUTA_FESTIVOS, anios=ANIOS_F01):
    """Hace todo el bloque B2: lee, prepara, comprueba y marca.

    Recibe: la ruta del CSV de festivos (F11_Datos) y los años.
    Devuelve: el calendario comprobado.
    """
    festivos = preparar_festivos(pd.read_csv(ruta_festivos))
    comprobar_festivos(festivos, anios)
    calendario = marcar_festivos(crear_calendario(anios), festivos)
    comprobar_calendario(calendario, anios)
    return calendario


if __name__ == "__main__":
    # Desde la raíz del repo: python -m synthetic_dataset.src.b2_calendario
    calendario = generar_calendario()
    comprobar_dias_habiles_con_f03(contar_dias_habiles(calendario), pd.read_csv(RUTA_F03))
    calendario.to_csv(RUTA_SALIDA, index=False, encoding="utf-8")
    print(f"Calendario guardado en {RUTA_SALIDA} ({len(calendario)} filas).")

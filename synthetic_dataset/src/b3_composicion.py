"""B3: reparte el total anual de hematíes de cada provincia entre causas.

Qué hace: toma el total real de B1 (F01, por año y provincia) y lo reparte
entre 10 causas (cirugía, neoplasias, digestivo, trauma...) con los pesos de
la composición base.

De dónde salen los pesos: del estudio epidemiológico de la transfusión en
Cataluña 2018-19 (fuente F29, Taula 12: unidades de hematíes por diagnóstico
principal). Son datos de CATALUÑA: en HemoNet se usan como EXTRAPOLADO, es
decir, suponemos que en Castilla y León la sangre se reparte entre causas de
forma parecida. Es una hipótesis del generador, no un dato observado de CyL.

Reglas:
- La cantidad la pone solo F01: B3 no añade ni quita ninguna unidad.
- Cada unidad va a una sola causa: los pesos suman exactamente 1.
- Los pesos están en synthetic_dataset/config/b3_composicion.csv, con su
  fuente y su tipo. Si el equipo decide otra composición, se cambia ese
  fichero y no el código.
"""

from pathlib import Path

import pandas as pd

from synthetic_dataset.src.b1_consumo_anual import (
    comprobar_hematies,
    preparar_hematies,
)

CARPETA_RAIZ = Path(__file__).resolve().parents[2]
RUTA_COMPOSICION = CARPETA_RAIZ / "synthetic_dataset" / "config" / "b3_composicion.csv"
RUTA_F01 = CARPETA_RAIZ / "data" / "processed" / "F01_Ancla.csv"
RUTA_SALIDA = CARPETA_RAIZ / "data" / "processed" / "b3_composicion_anual.csv"
ANIOS_F01 = list(range(2018, 2026))

# Las 10 causas, en el orden del config. Si el CSV trae otra (vacía o mal
# escrita, como "neoplassias"), B4 no la encontraría al cruzar y perdería sangre.
CAUSAS = (
    "cirugia_procedimientos",
    "neoplasias",
    "sangre_no_neoplasica",
    "digestivo",
    "circulatorio",
    "infecciosa_respiratoria",
    "renal_genitourinaria",
    "trauma",
    "obstetricia",
    "residual",
)
NUMERO_CAUSAS = len(CAUSAS)
# Total de unidades de hematíes de Taula 12 (Cataluña 2019), para comprobar.
TOTAL_TAULA12 = 16614


def leer_composicion(ruta_csv=RUTA_COMPOSICION):
    """Lee los pesos y calcula la fracción exacta de cada causa.

    Recibe: la ruta del CSV de configuración.
    Devuelve: la tabla con una columna nueva, fraccion = unidades / total.
    Usamos las unidades y no los porcentajes redondeados (27,96 %...) para
    que las fracciones sumen exactamente 1.
    """
    composicion = pd.read_csv(ruta_csv)
    composicion["fraccion"] = composicion["unidades_2019"] / composicion["unidades_2019"].sum()
    return composicion


def comprobar_composicion(composicion):
    """Comprueba que la composición tiene sentido.

    Devuelve: True si todo está bien. Si algo falla, lanza un ValueError.
    Comprueba: que están exactamente las 10 causas previstas (CAUSAS), sin
    repetir, unidades enteras y no negativas, que suman las 16.614 de
    Taula 12, y fracciones que suman 1.
    """
    if composicion["causa"].duplicated().any():
        raise ValueError("Hay causas repetidas en la composición.")
    if len(composicion) != NUMERO_CAUSAS:
        raise ValueError(f"Hay {len(composicion)} causas y debería haber {NUMERO_CAUSAS}.")
    causas_raras = set(composicion["causa"]) - set(CAUSAS)
    if causas_raras:
        raise ValueError(
            f"Causas que no están en la lista prevista: {sorted(causas_raras, key=str)}"
        )

    unidades = composicion["unidades_2019"]
    if not pd.api.types.is_integer_dtype(unidades):
        raise ValueError("Las unidades de la composición deben ser números enteros.")
    if (unidades < 0).any():
        raise ValueError("Hay unidades negativas en la composición.")

    # Cada unidad de Taula 12 debe estar en una sola causa: ni falta ni sobra ninguna.
    if unidades.sum() != TOTAL_TAULA12:
        raise ValueError(
            f"Las unidades suman {unidades.sum()} y deberían sumar {TOTAL_TAULA12} (Taula 12)."
        )

    # Con números decimales la suma puede dar 0,9999999: damos un margen mínimo.
    if abs(composicion["fraccion"].sum() - 1) > 1e-9:
        raise ValueError("Las fracciones no suman 1.")
    return True


def repartir_con_restos_mayores(total, pesos):
    """Reparte un total entero entre causas sin perder ni inventar unidades.

    Recibe: el total (por ejemplo 24448) y los pesos de cada causa como
    números ENTEROS (las unidades de Taula 12: 4645, 4376...).
    Devuelve: una lista de enteros que suma exactamente el total.

    Cómo funciona (método de los restos mayores):
    1. Cada causa recibe total x peso / suma de pesos:
       24448 x 4645 / 16614 = 6835,257...
    2. Nos quedamos con la parte entera de cada causa (6835).
    3. Lo que falta para llegar al total se da, de una en una, a las causas
       con la parte decimal más grande (0,6 antes que 0,2).
    Si redondeáramos cada causa por separado, la suma podría salir 24447 o
    24449, y el total ya no sería el de F01.

    Se calcula con enteros (divmod) y no con decimales: así dos restos que son
    matemáticamente iguales no se desempatan por un error de coma flotante.
    Los empates se resuelven por el orden de las causas en el config.
    """
    pesos = [int(peso) for peso in pesos]
    suma_pesos = sum(pesos)
    if suma_pesos <= 0 or any(peso < 0 for peso in pesos):
        raise ValueError("Los pesos deben ser enteros no negativos con suma mayor que 0.")

    # divmod da la parte entera y el resto exacto de total x peso / suma_pesos.
    partes = [divmod(total * peso, suma_pesos) for peso in pesos]
    enteros = [cociente for cociente, _ in partes]
    restos = [resto for _, resto in partes]
    faltan = total - sum(enteros)

    # De mayor a menor resto; sorted es estable, así que en un empate va
    # primero la causa que aparece antes en el config.
    orden = sorted(range(len(restos)), key=lambda i: restos[i], reverse=True)
    for posicion in orden[:faltan]:
        enteros[posicion] += 1
    return enteros


def repartir_por_causas(hematies, composicion):
    """Reparte el total de cada año y provincia entre las causas.

    Recibe: la tabla de B1 (anio, provincia, unidades) y la composición.
    Devuelve: una tabla con anio, provincia, causa y unidades (una fila por
    año, provincia y causa: 8 x 9 x 10 = 720 filas para 2018-2025).
    """
    filas = []
    for _, fila in hematies.iterrows():
        total = int(fila["unidades"])
        reparto = repartir_con_restos_mayores(total, composicion["unidades_2019"].tolist())
        for causa, unidades in zip(composicion["causa"], reparto):
            filas.append({
                "anio": int(fila["anio"]),
                "provincia": fila["provincia"],
                "causa": causa,
                "unidades": unidades,
            })
    return pd.DataFrame(filas)


def comprobar_reparto(reparto, hematies):
    """Comprueba que el reparto conserva el total de F01.

    Devuelve: True si todo está bien. Si algo falla, lanza un ValueError.
    Comprueba: que solo aparecen las 10 causas previstas, que hay una sola
    fila por año, provincia y causa, que cada año y provincia tiene las 10,
    que no hay unidades negativas y que, para cada año y provincia, la suma
    de las causas es exactamente el total de B1.
    """
    causas_raras = set(reparto["causa"]) - set(CAUSAS)
    if causas_raras:
        raise ValueError(
            f"Causas que no están en la lista prevista: {sorted(causas_raras, key=str)}"
        )
    if reparto.duplicated(subset=["anio", "provincia", "causa"]).any():
        raise ValueError("Hay filas repetidas de año, provincia y causa en el reparto.")
    causas_por_grupo = reparto.groupby(["anio", "provincia"])["causa"].nunique()
    if (causas_por_grupo != NUMERO_CAUSAS).any():
        raise ValueError(f"Algún año y provincia no tiene las {NUMERO_CAUSAS} causas.")

    if (reparto["unidades"] < 0).any():
        raise ValueError("Hay unidades negativas en el reparto.")

    sumas = reparto.groupby(["anio", "provincia"])["unidades"].sum()
    totales = hematies.set_index(["anio", "provincia"])["unidades"]
    diferencias = (sumas - totales).abs()
    if diferencias.isna().any() or (diferencias > 0).any():
        raise ValueError("La suma de las causas no coincide con el total de F01.")
    return True


def generar_composicion(ruta_f01=RUTA_F01, ruta_composicion=RUTA_COMPOSICION, anios=ANIOS_F01):
    """Hace todo el bloque B3: lee B1 y la composición, reparte y comprueba."""
    hematies = preparar_hematies(pd.read_csv(ruta_f01))
    comprobar_hematies(hematies, anios_esperados=anios)

    composicion = leer_composicion(ruta_composicion)
    comprobar_composicion(composicion)

    reparto = repartir_por_causas(hematies, composicion)
    comprobar_reparto(reparto, hematies)
    return reparto


if __name__ == "__main__":
    # Desde la raíz del repo: python -m synthetic_dataset.src.b3_composicion
    reparto = generar_composicion()
    reparto.to_csv(RUTA_SALIDA, index=False, encoding="utf-8")
    print(f"Reparto guardado en {RUTA_SALIDA} ({len(reparto)} filas).")

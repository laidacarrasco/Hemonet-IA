"""Exporta hojas del Excel maestro a CSV y apunta de dónde salen.

Para qué sirve:
- Los bloques del generador pueden leer un CSV pequeño en vez del Excel entero.
- En data/processed/manifest.csv queda apuntado qué Excel se usó, con su
  huella SHA-256. Si alguien cambia el Excel, la huella cambia y se nota.

Cómo se usa (desde la carpeta raíz del repo, con el entorno activado):
    python -m synthetic_dataset.src.exportar_maestro
"""

import hashlib
from datetime import datetime
from pathlib import Path

import pandas as pd

# La raíz del repo está dos carpetas por encima de este archivo (src/ y
# synthetic_dataset/). Así las rutas funcionan en cualquier ordenador.
CARPETA_RAIZ = Path(__file__).resolve().parents[2]
RUTA_EXCEL = CARPETA_RAIZ / "data" / "raw" / "HemoNet_comprobacion_fuentes.xlsx"
CARPETA_SALIDA = CARPETA_RAIZ / "data" / "processed"

# Hojas que usa el generador. Se irán añadiendo al empezar cada bloque.
HOJAS_A_EXPORTAR = ["F01_Ancla", "F11_Datos", "F03_CyL_anual"]

COLUMNAS_MANIFEST = ["fecha", "excel_origen", "sha256_excel", "hoja", "csv_generado", "filas"]


def calcular_sha256(ruta):
    """Calcula la huella SHA-256 de un archivo.

    Recibe: la ruta del archivo.
    Devuelve: la huella como texto de 64 caracteres. Dos archivos con la
    misma huella son idénticos; si cambia un solo byte, la huella cambia.
    """
    huella = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        # Leemos a trozos de 1 MB para no cargar el archivo entero en memoria.
        for trozo in iter(lambda: archivo.read(1024 * 1024), b""):
            huella.update(trozo)
    return huella.hexdigest()


def exportar_hojas(ruta_excel, hojas, carpeta_salida):
    """Guarda cada hoja como CSV y añade una línea por hoja al manifest.

    Recibe: la ruta del Excel, la lista de hojas y la carpeta de salida.
    Devuelve: la ruta del manifest.csv.
    Comprueba: nada del contenido. Eso lo hace cada bloque (por ejemplo B1).
    """
    ruta_excel = Path(ruta_excel)
    carpeta_salida = Path(carpeta_salida)
    carpeta_salida.mkdir(parents=True, exist_ok=True)

    huella = calcular_sha256(ruta_excel)
    fecha = datetime.now().isoformat(timespec="seconds")

    lineas_nuevas = []
    for hoja in hojas:
        tabla = pd.read_excel(ruta_excel, sheet_name=hoja)
        ruta_csv = carpeta_salida / f"{hoja}.csv"
        tabla.to_csv(ruta_csv, index=False, encoding="utf-8")
        lineas_nuevas.append({
            "fecha": fecha,
            "excel_origen": ruta_excel.name,
            "sha256_excel": huella,
            "hoja": hoja,
            "csv_generado": ruta_csv.name,
            "filas": len(tabla),
        })

    # El manifest es un historial: cada exportación añade líneas, no borra.
    ruta_manifest = carpeta_salida / "manifest.csv"
    manifest = pd.DataFrame(lineas_nuevas, columns=COLUMNAS_MANIFEST)
    if ruta_manifest.exists():
        anterior = pd.read_csv(ruta_manifest)
        manifest = pd.concat([anterior, manifest], ignore_index=True)
    manifest.to_csv(ruta_manifest, index=False, encoding="utf-8")

    return ruta_manifest


if __name__ == "__main__":
    ruta = exportar_hojas(RUTA_EXCEL, HOJAS_A_EXPORTAR, CARPETA_SALIDA)
    print(f"Exportación hecha. Registro en: {ruta}")

"""Tests de la exportación del Excel maestro a CSV."""

import hashlib
from pathlib import Path

import pandas as pd

from synthetic_dataset.src.exportar_maestro import exportar_hojas

RUTA_FICTICIO = Path(__file__).parent / "fixtures" / "consumo_anual_ficticio.csv"


def test_exportar_crea_el_csv_y_apunta_la_huella(tmp_path):
    # Un Excel ficticio en una carpeta temporal, con la hoja F01_Ancla.
    ruta_excel = tmp_path / "maestro_ficticio.xlsx"
    pd.read_csv(RUTA_FICTICIO).to_excel(ruta_excel, sheet_name="F01_Ancla", index=False)
    carpeta = tmp_path / "salida"

    ruta_manifest = exportar_hojas(ruta_excel, ["F01_Ancla"], carpeta)

    ruta_csv = carpeta / "F01_Ancla.csv"
    assert ruta_csv.exists()

    manifest = pd.read_csv(ruta_manifest)
    assert len(manifest) == 1
    # La huella apuntada debe ser la del Excel que hemos usado.
    huella_real = hashlib.sha256(ruta_excel.read_bytes()).hexdigest()
    assert manifest.loc[0, "sha256_excel"] == huella_real
    assert manifest.loc[0, "filas"] == len(pd.read_csv(ruta_csv))

    # Una segunda exportación añade una línea y no borra la anterior.
    exportar_hojas(ruta_excel, ["F01_Ancla"], carpeta)
    assert len(pd.read_csv(ruta_manifest)) == 2

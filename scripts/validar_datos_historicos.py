"""Verifica en local el lote histórico y devuelve los archivos aptos para la carga inicial."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))
from drive_fuente import ARCHIVOS_ESPERADOS, validar_csv


def validar_lote(directorio_datos):
    manifiesto = (directorio_datos / "SHA256SUMS").read_text(encoding="ascii")
    huellas = {nombre: sha256 for sha256, nombre in
               (linea.split(maxsplit=1) for linea in manifiesto.splitlines())}
    if huellas.keys() != set(ARCHIVOS_ESPERADOS):
        raise ValueError("SHA256SUMS debe incluir los siete créditos y el maestro UBIGEO.")

    archivos = []
    for nombre in ARCHIVOS_ESPERADOS:
        contenido = (directorio_datos / "raw" / nombre).read_bytes()
        evidencia = validar_csv(nombre, contenido)
        if evidencia["sha256"] != huellas[nombre]:
            raise ValueError(f"{nombre}: el SHA-256 no coincide con el lote histórico.")
        archivos.append(evidencia)
    return archivos


if __name__ == "__main__":
    try:
        archivos = validar_lote(ROOT / "data")
    except (OSError, ValueError) as error:
        sys.exit(f"No se pudo validar el lote histórico: {error}")
    print(json.dumps(archivos, ensure_ascii=False, indent=2))

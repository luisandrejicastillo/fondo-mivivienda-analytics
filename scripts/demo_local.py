"""Recorrido local de los contratos CSV, la firma Bronze y el planificador."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "notebooks"), str(ROOT / "scripts")]
from drive_fuente import ARCHIVOS_ESPERADOS, validar_csv
from planificar_sincronizacion_drive import planificar
from retiros_snapshot import CARPETAS, firma_creditos


def recorrer(fixtures):
    archivos = [validar_csv(nombre, (fixtures / nombre).read_bytes()) for nombre in ARCHIVOS_ESPERADOS]
    huellas = {a["ruta_canonica_relativa"]: a["sha256"] for a in archivos}
    creditos = []
    for archivo in archivos:
        carpeta, _, nombre = archivo["ruta_canonica_relativa"].partition("/")
        if carpeta in CARPETAS:
            creditos.append({
                "nombre_archivo": nombre,
                "clasificacion": CARPETAS[carpeta],
                "sha256_lab": archivo["sha256"],
            })
    primera = planificar(huellas, {}, {}, (), listado_completo=True)
    repeticion = planificar(huellas, huellas, huellas, (), listado_completo=True)
    return {
        "modo": "DEMO_LOCAL",
        "csv_validados": archivos,
        "firma_bronze": firma_creditos(creditos),
        "plan_primera_observacion": {d.ruta_canonica: d.accion for d in primera},
        "plan_con_evidencia_simulada": {d.ruta_canonica: d.accion for d in repeticion},
    }


if __name__ == "__main__":
    print(json.dumps(recorrer(ROOT / "tests" / "fixtures" / "drive_sintetico"), ensure_ascii=False, indent=2))

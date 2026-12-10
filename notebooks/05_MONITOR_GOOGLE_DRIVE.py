# Databricks notebook source
import json
import sys
from pathlib import Path

from databricks.sdk import WorkspaceClient

for clave, valor in (
    ("modo_drive", "simular"), ("google_drive_folder_url", ""),
    ("creditos_historicos_folder_url", ""), ("catalogos_folder_url", ""),
    ("directorio_codigo", ""), ("medallion_job_id", ""), ("id_ejecucion_job", ""),
):
    dbutils.widgets.text(clave, valor)

modo = dbutils.widgets.get("modo_drive")
if modo not in {"simular", "sincronizar"}:
    raise ValueError("modo_drive debe ser simular o sincronizar.")
codigo = Path(dbutils.widgets.get("directorio_codigo"))
sys.path[:0] = [str(codigo), str(codigo.parent / "scripts")]

import sincronizar_drive

run_id = dbutils.widgets.get("id_ejecucion_job")
sincronizar_drive.retiros.validar_identidad_job(run_id)
cliente = WorkspaceClient() if modo == "sincronizar" else None
resultado = sincronizar_drive.monitorizar(
    spark, cliente, int(dbutils.widgets.get("medallion_job_id")), run_id,
    {"FONDO_MIVIVIENDA_DATA": dbutils.widgets.get("google_drive_folder_url").strip(),
     "CREDITOS_HISTORICOS": dbutils.widgets.get("creditos_historicos_folder_url").strip(),
     "CATALOGOS": dbutils.widgets.get("catalogos_folder_url").strip()},
    simular=modo == "simular",
)
resumen = {clave: valor for clave, valor in resultado.items() if clave not in {"observados", "archivos", "carpetas"}}
salida = json.dumps(resumen, ensure_ascii=False)
print(salida)
dbutils.notebook.exit(salida)

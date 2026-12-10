"""Evidencia histórica de ingesta atribuida por el identificador de los commits Delta."""

import json

from crear_solicitud_eliminacion import CATALOGO, ESQUEMA


BITACORA = f"{ESQUEMA}.ejecuciones_etl"
INVENTARIO = f"{ESQUEMA}.inventario_archivos_fuente"
TABLAS = {
    "bronze": (f"{CATALOGO}.bronze.creditos_hipotecarios_raw", "silver"),
    "silver": (f"{CATALOGO}.silver.creditos_hipotecarios_delta", "silver"),
    "gold": (f"{CATALOGO}.gold.fact_creditos", "gold"),
}
COLUMNAS_EVENTOS = "id_ejecucion, notebook, capa, operacion, estado, filas, version_delta, ts_fin, detalle"
ETAPAS_AUDITORIA = {
    ("SETUP_INGESTA", "setup"): "setup",
    ("INGESTA_SILVER", "bronze"): "silver",
    ("INGESTA_SILVER", "silver"): "silver",
    ("INGESTA_GOLD", "gold"): "gold",
}
HISTORIAL_LIMITE = 200
ESCRITURAS_DATOS = {
    "WRITE", "CREATE TABLE AS SELECT", "CREATE OR REPLACE TABLE AS SELECT",
    "REPLACE TABLE AS SELECT", "DELETE", "UPDATE", "MERGE",
}


def objeto_json(valor):
    if isinstance(valor, dict):
        return valor
    try:
        datos = json.loads(valor)
    except (TypeError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def commits_run(sql, warehouse, tabla, run, ids_tarea):
    if not ids_tarea:
        return []
    columnas, filas = sql(
        warehouse, f"DESCRIBE HISTORY {tabla} LIMIT {HISTORIAL_LIMITE}",
        usar_archivo=False, con_columnas=True,
    )
    requeridas = {"job", "version", "operation", "operationMetrics"}
    if not requeridas <= set(columnas):
        raise RuntimeError(f"El historial de {tabla} no devolvió metadatos de Job y commit.")
    commits = []
    for fila in filas:
        commit = dict(zip(columnas, fila))
        job = objeto_json(commit["job"])
        if (str(job.get("jobRunId")) == str(run["run_id"])
                and str(job.get("runId")) in ids_tarea
                and (not run.get("job_id") or str(job.get("jobId")) == str(run["job_id"]))):
            commits.append({**commit, "version": int(commit["version"]), "id_tarea": str(job["runId"])})
    return sorted(commits, key=lambda c: c["version"])


def filas_agregadas(sql, warehouse, tabla, columnas, version):
    despues = f"SELECT {columnas} FROM {tabla} VERSION AS OF {version}"
    if version > 0:
        despues += f"\nEXCEPT ALL\nSELECT {columnas} FROM {tabla} VERSION AS OF {version - 1}"
    return sql(warehouse, despues, usar_archivo=False)


def recuperar_historial(sql, warehouse, run, tareas, faltantes):
    """Devuelve eventos reales recuperados, evidencias de etapa y avisos de lecturas parciales."""
    faltantes = set(faltantes)
    tareas_por_id = {str(t["run_id"]): t["task_key"] for t in tareas if t.get("run_id")}
    ultimas = {}
    for tarea in sorted(tareas, key=lambda t: (t.get("start_time") or 0, t.get("attempt_number") or 0)):
        ultimas[tarea["task_key"]] = tarea
    eventos = []
    evidencias = {}
    avisos = []

    def consultar(descripcion, consulta):
        try:
            return consulta()
        except (RuntimeError, ValueError, KeyError, TypeError) as error:
            avisos.append(f"{descripcion}: {error}")
            return []

    # En la bitácora se conservan todos los intentos atribuibles, incluido un bloqueo.
    commits = consultar("Historial de auditoría", lambda: commits_run(sql, warehouse, BITACORA, run, tareas_por_id))
    for commit in commits:
        if commit["operation"] != "WRITE":
            continue
        version = commit["version"]
        filas = consultar(f"Auditoría Delta {version}", lambda: filas_agregadas(
            sql, warehouse, BITACORA, COLUMNAS_EVENTOS, version,
        ))
        for fila in filas:
            detalle = objeto_json(fila[8])
            job_explicito = detalle.get("id_ejecucion_job")
            tarea = tareas_por_id[commit["id_tarea"]]
            tarea_esperada = ETAPAS_AUDITORIA.get((fila[1], fila[2]))
            es_bloqueo = (fila[1], fila[3]) == ("RETIRO_SNAPSHOT", "REINGESTA_BLOQUEADA")
            if es_bloqueo:
                tarea_esperada = "setup"
            if (tarea_esperada == tarea
                    and (job_explicito is None or str(job_explicito) == str(run["run_id"]))):
                ultimo_intento = commit["id_tarea"] == str(ultimas[tarea].get("run_id"))
                eventos.append((fila, f"Historial Delta de auditoría v{version}", ultimo_intento))
                if ultimo_intento and not es_bloqueo:
                    faltantes.discard(fila[2])

    def historial_etapa(tabla, tarea):
        identificador = ultimas.get(tarea, {}).get("run_id")
        return consultar(f"Historial de {tabla}", lambda: commits_run(
            sql, warehouse, tabla, run, {str(identificador)} if identificador else set(),
        ))

    if "setup" in faltantes:
        commits = [c for c in historial_etapa(INVENTARIO, "setup") if c["operation"] == "WRITE"]
        if commits:
            version = commits[-1]["version"]
            filas = consultar(f"Inventario Delta {version}", lambda: filas_agregadas(
                sql, warehouse, INVENTARIO,
                "id_ejecucion, nombre_archivo, ruta_origen, clasificacion, estado_detectado, accion", version,
            ))
            lotes = {f[0] for f in filas}
            if len(lotes) == 1 and None not in lotes:
                datos = {
                    "id_inventario": lotes.pop(),
                    "archivos_detectados": sorted({f[1] for f in filas if f[2]}),
                    "archivos_clasificados": [
                        {"nombre": f[1], "clasificacion": f[3], "estado": f[4], "accion": f[5]}
                        for f in sorted(filas, key=lambda f: f[1])
                    ],
                }
                evidencias["setup"] = ("INVENTARIO_REGISTRADO", "COMMIT_VERIFICADO", len(filas),
                                       version, datos, f"Historial Delta del inventario v{version}")
            elif filas:
                avisos.append(f"Inventario Delta {version}: el commit contiene lotes ambiguos.")

    for capa, (tabla, tarea) in TABLAS.items():
        if capa not in faltantes:
            continue
        commits = [c for c in historial_etapa(tabla, tarea) if c["operation"] in ESCRITURAS_DATOS]
        if commits:
            commit = commits[-1]
            version = commit["version"]
            metricas = objeto_json(commit["operationMetrics"])
            filas = metricas.get("numOutputRows")
            evidencias[capa] = (commit["operation"], "COMMIT_VERIFICADO", filas, version,
                                {"metrica_escritura": True}, f"Historial Delta de {capa.title()} v{version}")
    return eventos, evidencias, avisos

"""Consulta ingestas de Medallion y ejecuta o consulta retiros con su resumen auditado."""

import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from crear_solicitud_eliminacion import (
    ESQUEMA, PERFIL, TABLA, WAREHOUSE_ADMINISTRACION,
    ErrorCLI, ejecutar_cli, ejecutar_sql,
)
from historial_ingesta import BITACORA, COLUMNAS_EVENTOS, ETAPAS_AUDITORIA, objeto_json, recuperar_historial


TARGET = "publicacion"
TAREAS = ("preparar", "continuar", "setup", "silver", "gold", "cerrar")
TERMINALES = {"TERMINATED", "SKIPPED", "INTERNAL_ERROR"}
CAPAS = ("BRONZE", "SILVER", "GOLD")
CONSULTA_INGESTA = f"""
SELECT {COLUMNAS_EVENTOS}
FROM {BITACORA}
WHERE get_json_object(detalle, '$.id_ejecucion_job') = :run
ORDER BY ts_fin, id_ejecucion
"""
CONSULTA = f"""
WITH solicitud AS (
    SELECT estado, detalle FROM {TABLA} WHERE id_solicitud = :id
), control AS (
    SELECT id_ejecucion_job, exclusion_activa, version_bronze, version_silver,
           version_gold, version_silver_consumida
    FROM {ESQUEMA}.control_retiros_snapshot WHERE id_solicitud = :id
), eventos AS (
    SELECT operacion, estado, filas, version_delta, detalle FROM {ESQUEMA}.ejecuciones_etl
    WHERE notebook = 'RETIRO_SNAPSHOT'
      AND get_json_object(detalle, '$.id_solicitud') = :id
      AND get_json_object(detalle, '$.id_ejecucion_job') = :run
      AND operacion IN ('SETUP', 'EXCLUSION_ACTIVA', 'BRONZE', 'SILVER', 'GOLD',
                        'PREPARACION', 'CIERRE', 'CIERRE_VERIFICADO', 'COMPLETADA')
)
SELECT (SELECT to_json(collect_list(struct(solicitud.*))) FROM solicitud),
       (SELECT to_json(collect_list(struct(control.*))) FROM control),
       (SELECT to_json(collect_list(struct(eventos.*))) FROM eventos)
"""


def id_job_medallion():
    bundle = ejecutar_cli("bundle", "summary", "-t", TARGET)
    return int(bundle["resources"]["jobs"]["medallion"]["id"])


def parametros_run(run):
    return {p["name"]: p.get("value", p.get("default")) for p in run.get("job_parameters", [])}


def ultima_ingesta():
    filtros = {"job_id": id_job_medallion(), "run_type": "JOB_RUN", "limit": 25}
    paginas = set()
    while True:
        pagina = ejecutar_cli("api", "get", f"/api/2.2/jobs/runs/list?{urlencode(filtros)}")
        # La API devuelve las ejecuciones de más reciente a más antigua.
        for run in pagina.get("runs", []):
            run_id = int(run["run_id"])
            accion = parametros_run(run).get("accion")
            if not accion:
                detalle = ejecutar_cli("jobs", "get-run", str(run_id), "--include-resolved-values")
                accion = parametros_run(detalle).get("accion")
                if not accion:
                    raise RuntimeError(f"No se pudo identificar la acción de la ejecución {run_id}.")
            if accion == "ingesta":
                return run_id
        token = pagina.get("next_page_token")
        if not token:
            return None
        if token in paginas:
            raise RuntimeError("La API devolvió una página repetida al consultar el historial.")
        paginas.add(token)
        filtros["page_token"] = token


def iniciar(solicitud, accion):
    if accion not in {"procesar", "reanudar"} or not solicitud:
        raise ValueError("Solo se envían ejecuciones de retiro con UUID explícito.")
    job_id = id_job_medallion()
    with TemporaryDirectory(prefix="mivivienda-job-") as directorio:
        carga = Path(directorio) / "run.json"
        carga.write_text(json.dumps({
            "job_id": job_id, "job_parameters": {"accion": accion, "id_solicitud": solicitud},
        }), encoding="utf-8")
        try:
            respuesta = ejecutar_cli("jobs", "run-now", "--no-wait", "--json", f"@{carga}")
            return int(respuesta["run_id"])
        except (ErrorCLI, KeyError, TypeError, ValueError, KeyboardInterrupt) as error:
            raise RuntimeError(
                f"Envío sin confirmar ({error}). Busca el Run ID en Workflows antes de volver a enviar."
            ) from None


def esperar(run_id, segundos):
    limite = time.monotonic() + segundos
    estado_anterior = None
    while True:
        run = ejecutar_cli("jobs", "get-run", str(run_id))
        estado = run["state"]["life_cycle_state"]
        if estado != estado_anterior:
            print(f"Job {run_id} · {estado}", flush=True)
            estado_anterior = estado
        if estado in TERMINALES:
            break
        restante = limite - time.monotonic()
        if restante <= 0:
            raise RuntimeError("La espera local terminó. El Job puede seguir ejecutándose.")
        time.sleep(min(5, restante))
    tareas = list(run.get("tasks", []))
    siguiente = run.get("next_page_token")
    while siguiente:
        pagina = ejecutar_cli("jobs", "get-run", str(run_id), "--page-token", siguiente)
        tareas.extend(pagina.get("tasks", []))
        siguiente = pagina.get("next_page_token")
    return run, tareas


def mostrar_tareas(tareas):
    print("\nTareas del Job")
    adicionales = sorted({t["task_key"] for t in tareas} - set(TAREAS))
    for clave in (*TAREAS, *adicionales):
        intentos = sorted(
            (t for t in tareas if t["task_key"] == clave), key=lambda t: t.get("start_time") or 0
        )
        if not intentos:
            print(f"- {clave} · sin tarea en la ejecución.")
        for tarea in intentos:
            identificador = tarea.get("run_id")
            estado = tarea["state"]
            resultado = estado.get("result_state") or estado.get("life_cycle_state")
            print(f"- {clave} · {resultado} · Run ID {identificador or 'no disponible'}")
            if estado.get("state_message"):
                print(f"  {estado['state_message']}")
            if not identificador:
                print("  Sin salida de notebook disponible.")
                continue
            try:
                salida = ejecutar_cli("jobs", "get-run-output", str(identificador))
            except ErrorCLI as error:
                print(f"  No se pudo recuperar la salida. {error}")
                continue
            notebook = salida.get("notebook_output") or {}
            if notebook.get("result"):
                print(f"  {notebook['result']}")
                if notebook.get("truncated"):
                    print("  La API truncó la salida.")
            else:
                print("  Sin resultado devuelto por el notebook.")
            if salida.get("error") or salida.get("error_trace"):
                print(f"  Error: {salida.get('error') or salida['error_trace']}")


def mostrar_ingesta(run, tareas, warehouse):
    run_id = run["run_id"]
    resultados = {}
    for tarea in sorted(tareas, key=lambda t: (t.get("start_time") or 0, t.get("attempt_number") or 0)):
        resultados[tarea["task_key"]] = tarea["state"].get("result_state")
    exito_tecnico = (run["state"].get("result_state") == "SUCCESS"
                     and all(resultados.get(t) == "SUCCESS" for t in ("setup", "silver", "gold")))
    try:
        filas = ejecutar_sql(warehouse, CONSULTA_INGESTA, {"run": str(run_id)}, usar_archivo=False)
    except RuntimeError:
        print(f"\nPipeline · {'SIN CONFIRMAR' if exito_tecnico else 'FALLIDA'} · auditoría no disponible.")
        raise
    etapas = {}
    bloqueos = []
    auditoria = {}

    def incorporar(fila, origen, incluir_etapa):
        id_evento, notebook, capa, operacion, estado, cantidad, version, fecha, detalle = fila
        if id_evento in auditoria:
            return
        datos = objeto_json(detalle)
        auditoria[id_evento] = (fecha, notebook, operacion, estado, origen)
        if (notebook, operacion, estado) == ("RETIRO_SNAPSHOT", "REINGESTA_BLOQUEADA", "BLOQUEADA"):
            if all(datos.get(campo) for campo in ("nombre_archivo", "ruta_canonica", "sha256", "motivo")):
                bloqueos.append((datos, origen))
        elif incluir_etapa and (notebook, capa) in ETAPAS_AUDITORIA:
            etapas[capa] = (operacion, estado, cantidad, version, datos, origen)

    for fila in filas:
        incorporar(fila, "Auditoría directa", True)
    etapas_directas = set(etapas)
    faltantes = {"setup", "bronze", "silver", "gold"} - etapas_directas
    avisos = []
    if faltantes:
        eventos, evidencias, avisos = recuperar_historial(ejecutar_sql, warehouse, run, tareas, faltantes)
        for fila, origen, ultimo_intento in eventos:
            incorporar(fila, origen, ultimo_intento and fila[2] not in etapas_directas)
        etapas.update({capa: evidencia for capa, evidencia in evidencias.items() if capa not in etapas})

    print(f"\nResumen de ingesta · Run ID {run_id}")
    setup = etapas.get("setup")
    if setup:
        _, estado, _, _, datos, origen = setup
        detectados = datos.get("archivos_detectados", [])
        clasificados = datos.get("archivos_clasificados", [])
        resumen_archivos = (f"{len(detectados)} detectados · {len(clasificados)} clasificados"
                            if estado != "COMMIT_VERIFICADO" else
                            f"{len(detectados)} entradas con origen · {len(clasificados)} registros de inventario")
        print(f"- SETUP · {estado} · {resumen_archivos} · inventario {datos.get('id_inventario', 'no verificable')}"
              f" · {origen}")
        if detectados:
            etiqueta = "Entradas con origen en el inventario" if estado == "COMMIT_VERIFICADO" else "Detectados en incoming"
            print(f"  {etiqueta}: {', '.join(detectados)}")
        for archivo in clasificados:
            print(f"  {archivo['nombre']} · {archivo['clasificacion']} · {archivo['estado']} / {archivo['accion']}")
        for validacion in datos.get("pendientes_validacion", []):
            print(f"  Error de validación: {validacion}")
    else:
        print("- SETUP · no verificable · sin auditoría ni commit atribuible.")

    if "setup" in etapas_directas and setup[1] == "OK":
        print(f"- Reingestas bloqueadas · {len(bloqueos)}")
    elif bloqueos:
        print(f"- Reingestas bloqueadas · {len(bloqueos)} confirmadas · total sin confirmar")
    else:
        print("- Reingestas bloqueadas · sin evidencia para determinar el total.")
    for bloqueo, origen in bloqueos:
        print(f"  {bloqueo['nombre_archivo']} · {bloqueo['ruta_canonica']} · SHA-256 {bloqueo['sha256']}")
        print(f"  Motivo: {bloqueo['motivo']} · {origen}")

    for capa, etiqueta in (("bronze", "filas totales"), ("silver", "filas de staging"), ("gold", "hechos totales")):
        if capa not in etapas:
            print(f"- {capa.title()} · no verificable · sin auditoría ni commit atribuible.")
            continue
        operacion, estado, cantidad, version, datos, origen = etapas[capa]
        version_silver_consumida = None
        if datos.get("metrica_escritura"):
            etiqueta = "filas de salida del commit"
        elif capa == "gold":
            version_silver_consumida = version
            cantidad, version = datos.get("filas_gold"), datos.get("version_gold")
        cantidad = cantidad if cantidad is not None else "no verificable"
        version = version if version is not None else "no verificable"
        print(f"- {capa.title()} · {estado} · {operacion} · {etiqueta} {cantidad} · Delta {version} · {origen}")
        if version_silver_consumida is not None:
            print(f"  Versión Silver consumida: {version_silver_consumida}")
        if datos.get("snapshots_afectados"):
            print(f"  Snapshots: {', '.join(datos['snapshots_afectados'])}")

    print(f"\nAuditoría · {len(auditoria)} eventos")
    for id_evento, (fecha, notebook, operacion, estado, origen) in sorted(
        auditoria.items(), key=lambda item: (item[1][0] or "", item[0])
    ):
        print(f"- {fecha} · {notebook} / {operacion} · {estado} · {id_evento} · {origen}")
    for aviso in avisos:
        print(f"- Evidencia histórica no disponible · {aviso}")

    evidencia = all(etapas.get(capa, (None, None))[1] in {"OK", "COMMIT_VERIFICADO"}
                    for capa in ("setup", "bronze", "silver", "gold"))
    if not exito_tecnico:
        estado_final = "FALLIDA"
    elif evidencia:
        estado_final = "COMPLETADA · auditoría recuperada"
    elif not auditoria and not etapas:
        estado_final = "SIN CONFIRMAR · ejecución exitosa, auditoría no encontrada"
    else:
        estado_final = "SIN CONFIRMAR · ejecución exitosa, auditoría parcial"
    print(f"\nPipeline · {estado_final}")
    return exito_tecnico and evidencia


def mostrar_resumen(run_id, solicitud, warehouse):
    respuesta = ejecutar_sql(warehouse, CONSULTA, {"id": solicitud, "run": str(run_id)})
    if len(respuesta) != 1 or len(respuesta[0]) != 3:
        raise RuntimeError("La consulta de auditoría no devolvió un resultado completo.")
    solicitudes, controles, eventos = (json.loads(celda) for celda in respuesta[0])
    if len(solicitudes) != 1 or len(controles) > 1:
        raise RuntimeError("No se encontró una solicitud única con un registro de control inequívoco.")
    estado = solicitudes[0]["estado"]
    control = controles[0] if controles and controles[0].get("id_ejecucion_job") == str(run_id) else {}
    fases = {}
    for evento in eventos:
        nombre = evento["operacion"]
        if nombre in fases:
            raise RuntimeError(f"La bitácora contiene varias filas para la fase {nombre} de este Run ID.")
        fases[nombre] = evento

    def confirmada(fase):
        return fases.get(fase, {}).get("estado") == "OK"

    print(f"\nResumen del retiro {solicitud}")
    print(f"- SETUP · exclusión {'activada' if confirmada('EXCLUSION_ACTIVA') else 'sin confirmar'}"
          f" · validación SETUP {'confirmada' if confirmada('SETUP') else 'sin evidencia'}")
    for capa in CAPAS:
        if confirmada(capa):
            evento = fases[capa]
            filas = evento.get("filas")
            unidad = "hechos" if capa == "GOLD" else "registros"
            version = evento.get("version_delta")
            print(f"- {capa.title()} · {filas if filas is not None else 'cantidad sin confirmar'} {unidad} retirados"
                  f" · versión Delta {version if version is not None else 'sin confirmar'}")
        else:
            print(f"- {capa.title()} · sin evidencia de retiro para esta ejecución.")
    print(f"- Cierre · {estado}")
    if solicitudes[0].get("detalle"):
        print(f"  {solicitudes[0]['detalle']}")

    versiones = {capa.lower(): control.get(f"version_{capa.lower()}") for capa in CAPAS}
    conciliado = (
        estado == "COMPLETADA" and control.get("exclusion_activa") is True
        and confirmada("EXCLUSION_ACTIVA") and confirmada("SETUP")
        and confirmada("CIERRE_VERIFICADO") and confirmada("COMPLETADA")
        and all(confirmada(capa) and fases[capa].get("filas") is not None
                and versiones[capa.lower()] is not None
                and fases[capa].get("version_delta") == versiones[capa.lower()] for capa in CAPAS)
        and control.get("version_silver_consumida") == versiones["silver"]
        and all(json.loads(fases[fase]["detalle"]).get("versiones") == versiones
                for fase in ("CIERRE_VERIFICADO", "COMPLETADA"))
    )
    print(f"- Auditoría · {'conciliación de las tres capas confirmada' if conciliado else 'conciliación sin confirmar para este Run ID'}.")
    for fase, evento in fases.items():
        if evento["estado"] == "ERROR":
            print(f"  {fase} · {json.loads(evento['detalle']).get('motivo') or 'Error registrado en auditoría.'}")
    return conciliado


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--id-solicitud", type=uuid.UUID, help="UUID aprobado. Envía una ejecución.")
    modo.add_argument("--ingesta", action="store_true", help="Consulta la ingesta existente más reciente.")
    modo.add_argument("--run-id", type=int, help="Consulta una ejecución existente sin reenviarla.")
    parser.add_argument("--reanudar", action="store_true", help="Envía la acción reanudar con --id-solicitud.")
    parser.add_argument("--warehouse-id", default=WAREHOUSE_ADMINISTRACION)
    parser.add_argument("--espera", type=int, default=3600, help="Segundos máximos de espera local.")
    args = parser.parse_args(argv)
    if args.espera <= 0 or (args.run_id is not None and args.run_id <= 0):
        parser.error("--espera y --run-id deben ser positivos.")
    if args.reanudar and args.id_solicitud is None:
        parser.error("--reanudar requiere --id-solicitud.")

    run_id = args.run_id
    try:
        if args.ingesta:
            run_id = ultima_ingesta()
            if run_id is None:
                print("Pipeline · SIN EJECUCIONES ANTERIORES DE INGESTA")
                return 1
        elif args.id_solicitud:
            run_id = iniciar(str(args.id_solicitud), "reanudar" if args.reanudar else "procesar")
        print(f"Run ID {run_id} · perfil {PERFIL}", flush=True)
        run, tareas = esperar(run_id, args.espera)
        params = parametros_run(run)
        if params.get("accion") == "ingesta" and args.id_solicitud is None:
            print(f"Estado técnico del Job · {run['state'].get('result_state') or run['state']['life_cycle_state']}")
            mostrar_tareas(tareas)
            return 0 if mostrar_ingesta(run, tareas, args.warehouse_id) else 1
        if params.get("accion") not in {"procesar", "reanudar"}:
            raise RuntimeError("El Run ID no corresponde a una ingesta ni a un retiro.")
        if args.ingesta:
            raise RuntimeError("El Run ID no corresponde a la ingesta solicitada.")
        solicitud = str(uuid.UUID(params.get("id_solicitud") or ""))
        if args.id_solicitud and solicitud != str(args.id_solicitud):
            raise RuntimeError("El UUID de la ejecución difiere del solicitado.")
        print(f"Estado técnico del Job · {run['state'].get('result_state') or run['state']['life_cycle_state']}")
        mostrar_tareas(tareas)
        return 0 if mostrar_resumen(run_id, solicitud, args.warehouse_id) else 1
    except (RuntimeError, ValueError, KeyError, TypeError, KeyboardInterrupt) as error:
        print(f"Resumen incompleto. {str(error) or 'Consulta interrumpida.'}", file=sys.stderr)
        if run_id is not None:
            print(f"Vuelve a consultar con --run-id {run_id}.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

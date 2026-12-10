"""Sondeo y entrega recuperable de lotes al Job Medallion."""

import hashlib
import io
import json
import re
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import drive_fuente as drive
import retiros_snapshot as retiros
from planificar_sincronizacion_drive import permite_reusar_sha256, planificar
from publicacion_volume import publicar, verificar


VOLUME = Path(retiros.VOLUME)
CONTROL = "_sincronizacion_drive"
UBIGEO = f"{retiros.CATALOGO}.silver.catalogo_ubigeo"
RUTA_INEI = f"ubigeo/{drive.MAESTRO_INEI}"
LIMITE_LOTE = 64 * 1024 * 1024


def registrar(spark, run_id, operacion, detalle):
    retiros.auditar_ingesta(
        spark, retiros.AUDITORIA, run_id=run_id, id_etapa=str(uuid4()),
        notebook="SINCRONIZACION_DRIVE", capa="auditoria", tabla="inventario_archivos_fuente",
        operacion=operacion, estado="ERROR" if detalle.get("decision") == "BLOQUEAR" else "OK",
        filas=None, version=None,
        inicio=datetime.now(timezone.utc), detalle=detalle,
    )


def ultimo(spark, operaciones, lote=None):
    # Los valores se enlazan como parámetros. Solo hay un emisor por Job.
    fila = spark.sql(f"""
        SELECT operacion, detalle FROM {retiros.AUDITORIA}
        WHERE notebook = 'SINCRONIZACION_DRIVE'
          AND array_contains(split(:operaciones, ','), operacion)
          AND (:lote = '' OR get_json_object(detalle, '$.lote') = :lote)
        ORDER BY ts_fin DESC, id_ejecucion DESC LIMIT 1
    """, args={"operaciones": ",".join(operaciones), "lote": lote or ""}).first()
    return (fila["operacion"], json.loads(fila["detalle"])) if fila else (None, {})


def rutas_historicas(spark, creditos):
    pendientes = {nombre: item["sha256"] for nombre, item in creditos.items()
                  if not item.get("ruta_canonica")}
    if not pendientes:
        return {}

    filas = spark.sql(f"""
        WITH ultimo AS (
            SELECT id_ejecucion FROM {retiros.INVENTARIO}
            GROUP BY id_ejecucion ORDER BY max(ts_evento) DESC, id_ejecucion DESC LIMIT 1
        )
        SELECT i.nombre_archivo, i.clasificacion, i.ruta_lab, i.sha256_lab
        FROM {retiros.INVENTARIO} i JOIN ultimo u USING (id_ejecucion)
        WHERE i.clasificacion IN ('CREDITOS_COMMA', 'CREDITOS_SEMICOLON')
          AND i.estado_detectado IN ('NUEVO', 'MODIFICADO', 'SIN_CAMBIOS')
          AND i.sha256_origen = i.sha256_lab
    """).collect()
    candidatas = {nombre: set() for nombre in pendientes}
    for fila in filas:
        nombre = fila["nombre_archivo"]
        if nombre not in pendientes or fila["sha256_lab"] != pendientes[nombre]:
            continue
        ruta = retiros.ruta_relativa_csv(fila["ruta_lab"])
        if retiros.validar_ruta(nombre, ruta) != fila["clasificacion"]:
            raise RuntimeError(f"La clasificación del inventario no coincide con la ruta de {nombre}.")
        candidatas[nombre].add(ruta)

    recuperadas = {}
    for nombre, rutas in candidatas.items():
        if len(rutas) != 1:
            raise RuntimeError(f"El inventario de SETUP no acredita una ruta única para {nombre} y su SHA-256 de Silver.")
        recuperadas[nombre] = next(iter(rutas))
    return recuperadas


def publicados(spark, exclusiones):
    """Acredita la huella vigente con Bronze, el commit Silver y el consumo Gold."""
    version_silver = retiros.version_actual(spark, retiros.SILVER)
    if retiros.marca_gold(spark) != version_silver:
        raise RuntimeError("Gold todavía no acredita la versión actual de Silver.")
    evidencia = retiros.evidencia_del_historial(
        retiros.historial(spark, retiros.SILVER).orderBy("version", ascending=False).collect(),
        retiros.bajas_con_evidencia(exclusiones),
    )
    if not evidencia or not evidencia.get("evidencia_snapshots"):
        raise RuntimeError("Inicializa o reconcilia la publicación Medallion antes de activar Drive.")
    creditos = evidencia["evidencia_snapshots"]
    for nombre, item in creditos.items():
        if not isinstance(item, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))):
            raise RuntimeError(f"Falta una huella válida de Silver para {nombre}.")
    recuperadas = rutas_historicas(spark, creditos)
    materiales = []
    vigentes = {}
    for nombre, item in creditos.items():
        ruta = item.get("ruta_canonica") or recuperadas[nombre]
        clasificacion = retiros.validar_ruta(nombre, ruta)
        huella = item["sha256"]
        if retiros.exclusion_para(exclusiones, ruta, huella):
            raise RuntimeError(f"Silver presenta como vigente una versión retirada de {nombre}.")
        materiales.append({"nombre_archivo": nombre, "clasificacion": clasificacion, "sha256_lab": huella})
        vigentes[ruta] = huella
    firma = retiros.firma_publicada_bronze(retiros.ultimo_commit_bronze(spark), exclusiones)
    if firma != retiros.firma_creditos(materiales):
        raise RuntimeError("La firma de Bronze difiere de la evidencia vigente de Silver.")
    commit_inei = (retiros.historial(spark, UBIGEO)
                   .where("operation NOT IN ('OPTIMIZE', 'VACUUM START', 'VACUUM END')")
                   .orderBy("version", ascending=False).first())
    huella_inei = json.loads(commit_inei["userMetadata"] or "{}").get("sha256_maestro_inei") if commit_inei else None
    if not huella_inei or huella_inei != evidencia.get("sha256_maestro_inei"):
        raise RuntimeError("El maestro INEI vigente no concilia con los créditos de Silver.")
    return {**vigentes, RUTA_INEI: huella_inei}


def listar(spark, urls):
    ids = {nombre: drive.id_carpeta_drive(url) for nombre, url in urls.items()}
    if len(set(ids.values())) != 3:
        raise ValueError("La raíz y las dos subcarpetas deben tener URLs de Drive distintas.")
    resultado = {}
    for carpeta in ("CREDITOS_HISTORICOS", "CATALOGOS"):
        for meta in drive.listar_csv(spark, urls[carpeta], carpeta):
            if not meta.id_padre:
                raise RuntimeError(f"Drive no permite comprobar la carpeta de {meta.nombre}.")
            if meta.id_padre != ids[carpeta]:
                continue
            nombre = meta.nombre
            if carpeta == "CATALOGOS":
                if nombre != drive.MAESTRO_INEI:
                    continue
            elif nombre.casefold() == drive.MAESTRO_INEI.casefold():
                raise ValueError("El maestro INEI debe estar en CATALOGOS.")
            if (not nombre.lower().endswith(".csv") or not nombre.isprintable()
                    or nombre.startswith((".", "_", "~")) or any(c in nombre for c in "/\\:")):
                raise ValueError("Drive contiene un nombre CSV incompatible con SETUP.")
            if nombre.casefold() in resultado:
                raise ValueError(f"Nombre CSV duplicado en Drive: {nombre}.")
            resultado[nombre.casefold()] = (f"{carpeta}/{nombre}", meta)
    return ids, dict(resultado.values())


def sondear(spark, metadatos, previos, vigentes, exclusiones):
    observados = {}
    descargas = {}
    total = 0
    for ruta_drive, meta in metadatos.items():
        revision = {"id_drive": meta.id_drive, "version": meta.version, "bytes": meta.bytes}
        anterior = previos.get(ruta_drive)
        if permite_reusar_sha256(revision, anterior):
            observados[ruta_drive] = anterior
            continue
        if not meta.bytes or total + meta.bytes > LIMITE_LOTE:
            raise ValueError("Se excedió el límite de bytes por sondeo o faltan metadatos.")
        contenido = drive.descargar_csv(spark, meta)
        validado = drive.validar_csv(meta.nombre, contenido)
        total += len(contenido)
        observados[ruta_drive] = {**revision, **validado}
        descargas[ruta_drive] = contenido

    def huellas(registros):
        return {item["ruta_canonica_relativa"]: item["sha256"] for item in registros.values()}

    decisiones = planificar(huellas(observados), huellas(previos), vigentes, exclusiones, listado_completo=True)
    for decision in decisiones:
        if decision.accion == "REVISAR_RUTA":
            raise ValueError(f"El nombre tiene más de una ruta canónica: {decision.ruta_canonica}.")
    return observados, decisiones, descargas


def identidad(ruta):
    try:
        datos = retiros.metadatos_archivo(ruta)
        return {"sha256": datos["sha256"], "bytes": datos["size_bytes"]}
    except FileNotFoundError:
        return None


def escribir(files, destino, contenido, *, auditar, anterior=None):
    esperado = len(contenido), hashlib.sha256(contenido).hexdigest()
    predecesor = (anterior["bytes"], anterior["sha256"]) if anterior is not None else None

    def cargar():
        with io.BytesIO(contenido) as flujo:
            files.upload(destino.as_posix(), flujo, overwrite=predecesor is not None)

    publicar(files, destino, esperado, cargar=cargar, anterior=predecesor, auditar=auditar)


def objeto(sha):
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("SHA-256 inválido en el lote.")
    return VOLUME / CONTROL / "objetos" / sha


def leer_objeto(item):
    ruta = objeto(item["sha256"])
    if not 0 < item["bytes"] <= drive.MAX_BYTES or ruta.stat().st_size != item["bytes"]:
        raise RuntimeError("El tamaño del objeto difiere del manifiesto.")
    contenido = ruta.read_bytes()
    validado = drive.validar_csv(item["archivo"], contenido)
    if any(validado[campo] != item[campo] for campo in ("sha256", "bytes", "ruta_canonica_relativa", "filas")):
        raise RuntimeError("El objeto del lote difiere de su manifiesto.")
    return contenido


def preparar_lote(spark, files, lote, run_id):
    """Único punto de escritura de incoming, llamado por el Job Medallion."""
    if not lote and not spark.catalog.tableExists(retiros.AUDITORIA):
        return True
    fase, promocion = ultimo(spark, ("PROMOCION_INICIADA", "PROMOCION_COMPLETA"))
    if fase == "PROMOCION_INICIADA" and promocion["lote"] != lote:
        raise RuntimeError(f"Primero recupera la promoción Drive {promocion['lote']}.")
    if not lote:
        return True
    if not re.fullmatch(r"[0-9a-f]{32}", lote):
        raise ValueError("Identificador de lote Drive inválido.")
    _, manifiesto = ultimo(spark, ("SONDEO",), lote)
    estado, _ = ultimo(spark, ("CONCILIADO", "CANCELADO"), lote)
    if not manifiesto.get("archivos") or estado:
        raise RuntimeError("El lote Drive no existe o ya terminó.")

    def auditar(detalle):
        registrar(spark, run_id, "VERIFICACION_VOLUMEN", {"lote": lote, **detalle})

    exclusiones, _ = retiros.cargar_exclusiones(spark, retiros.CATALOGO)
    archivos = manifiesto["archivos"]
    bloqueados = []
    for archivo in archivos:
        retiro = exclusiones.get((archivo["ruta_canonica_relativa"], archivo["sha256"]))
        if retiro:
            bloqueados.append({**archivo, "id_solicitud": retiro["id_solicitud"]})
    fase_lote, plan = ultimo(spark, ("PROMOCION_INICIADA", "PROMOCION_COMPLETA"), lote)
    if bloqueados:
        if fase_lote:
            raise RuntimeError("Una exclusión cambió después de iniciar la promoción.")
        registrar(spark, run_id, "CANCELADO", {"lote": lote, "bloqueados": bloqueados})
        return False
    if not fase_lote:
        actual = publicados(spark, exclusiones)
        if any(actual.get(a["ruta_canonica_relativa"]) != manifiesto["base"][a["ruta_canonica_relativa"]]
               for a in archivos):
            registrar(spark, run_id, "CANCELADO", {
                "lote": lote, "motivo": "Cambió la publicación Medallion desde el sondeo.",
            })
            return False

    contenidos = {item["archivo"]: leer_objeto(item) for item in archivos}
    if not fase_lote:
        anteriores = {}
        for item in archivos:
            nombre = item["archivo"]
            previo = identidad(VOLUME / "incoming" / nombre)
            nuevo = {"sha256": item["sha256"], "bytes": item["bytes"]}
            if previo and previo != nuevo:
                if previo["bytes"] > LIMITE_LOTE:
                    raise RuntimeError(f"El respaldo de {nombre} excede el máximo admitido.")
                if previo != identidad(VOLUME / item["ruta_canonica_relativa"]):
                    raise RuntimeError(f"incoming contiene una versión no acreditada de {nombre}.")
                respaldo = (VOLUME / "incoming" / nombre).read_bytes()
                if hashlib.sha256(respaldo).hexdigest() != previo["sha256"] or len(respaldo) != previo["bytes"]:
                    raise RuntimeError(f"El archivo {nombre} cambió al preparar su respaldo.")
                escribir(files, objeto(previo["sha256"]), respaldo, auditar=auditar)
            anteriores[nombre] = previo
        plan = {"lote": lote, "anteriores": anteriores}
        registrar(spark, run_id, "PROMOCION_INICIADA", plan)

    for nombre, contenido in contenidos.items():
        destino = VOLUME / "incoming" / nombre
        if fase_lote == "PROMOCION_COMPLETA":
            esperado = len(contenido), hashlib.sha256(contenido).hexdigest()
            verificar(files, destino, esperado, auditar=auditar, fase="RECUPERACION", confirmar_api=True)
        else:
            escribir(files, destino, contenido, anterior=plan["anteriores"][nombre], auditar=auditar)
    if fase_lote != "PROMOCION_COMPLETA":
        registrar(spark, run_id, "PROMOCION_COMPLETA", plan)
    return True


def procesar_pendiente(spark, jobs, job_id, monitor_id, manifiesto):
    lote = manifiesto["lote"]
    if manifiesto["medallion_job_id"] != job_id:
        raise RuntimeError("El Job Medallion cambió mientras existía un lote pendiente.")
    _, envio = ultimo(spark, ("ENVIO",), lote)
    if not envio:
        # Si se perdió la respuesta o el recibo, el mismo UUID recupera el mismo Run ID.
        espera = jobs.run_now(
            job_id, idempotency_token=lote,
            job_parameters={"accion": "ingesta", "id_solicitud": "", "lote_drive": lote},
        )
        registrar(spark, monitor_id, "ENVIO", {"lote": lote, "medallion_run_id": espera.run_id})
        return {"estado": "ENVIADO", "run_id": espera.run_id, "lote": lote}
    run_id = envio["medallion_run_id"]
    estado = jobs.get_run(run_id).state
    resultado = getattr(estado.result_state, "value", None)
    ciclo = getattr(estado.life_cycle_state, "value", None)
    if ciclo not in {"TERMINATED", "SKIPPED", "INTERNAL_ERROR"}:
        return {"estado": "EN_CURSO", "run_id": run_id, "lote": lote}
    if resultado != "SUCCESS":
        raise RuntimeError(f"Medallion {run_id} terminó en {resultado or ciclo}. Repara ese Run ID.")

    fases = spark.sql(f"""
        SELECT DISTINCT capa FROM {retiros.AUDITORIA}
        WHERE estado = 'OK' AND notebook IN ('SETUP_INGESTA', 'INGESTA_SILVER', 'INGESTA_GOLD')
          AND get_json_object(detalle, '$.id_ejecucion_job') = :run_id
    """, args={"run_id": str(run_id)}).collect()
    if not {"setup", "bronze", "silver", "gold"} <= {fila["capa"] for fila in fases}:
        raise RuntimeError(f"Falta auditoría del Run ID {run_id}. No se da por publicado el lote.")
    exclusiones, _ = retiros.cargar_exclusiones(spark, retiros.CATALOGO)
    vigentes = publicados(spark, exclusiones)
    if any(vigentes.get(a["ruta_canonica_relativa"]) != a["sha256"] for a in manifiesto["archivos"]):
        raise RuntimeError(f"Medallion {run_id} terminó sin conciliar todas las huellas del lote {lote}.")
    registrar(spark, monitor_id, "CONCILIADO", {"lote": lote, "medallion_run_id": run_id})
    return {"estado": "CONCILIADO", "run_id": run_id, "lote": lote}


def monitorizar(spark, cliente, job_id, monitor_id, urls, *, simular):
    _, anterior = ultimo(spark, ("SONDEO",))
    ids = {nombre: drive.id_carpeta_drive(url) for nombre, url in urls.items()}
    if anterior and anterior["carpetas"] != ids:
        raise RuntimeError("Cambió el alcance de Drive. Concilia el inventario anterior antes de continuar.")
    pendiente = anterior.get("lote")
    conciliacion_anterior = None
    if pendiente and not ultimo(spark, ("CONCILIADO", "CANCELADO"), pendiente)[0]:
        if simular:
            return {"estado": "PENDIENTE", "lote": pendiente}
        conciliacion_anterior = procesar_pendiente(spark, cliente.jobs, job_id, monitor_id, anterior)
        if conciliacion_anterior["estado"] != "CONCILIADO":
            return conciliacion_anterior

    exclusiones, _ = retiros.cargar_exclusiones(spark, retiros.CATALOGO)
    vigentes = publicados(spark, exclusiones)
    ids, metadatos = listar(spark, urls)
    observados, decisiones, descargas = sondear(spark, metadatos, anterior.get("observados", {}), vigentes, exclusiones)
    candidatas = {d.ruta_canonica for d in decisiones if d.accion == "PREPARAR"}
    archivos = [a for a in observados.values() if a["ruta_canonica_relativa"] in candidatas]
    eventos = []
    for decision in decisiones:
        evento = asdict(decision)
        retiro = exclusiones.get((decision.ruta_canonica, decision.sha256))
        if retiro:
            evento.update(id_solicitud=retiro["id_solicitud"], motivo="Coincide con una exclusión activa.")
        eventos.append(evento)
    informe = {
        "estado": "PREPARABLE" if archivos else "SIN_CAMBIOS_VALIDOS",
        "carpetas": ids, "observados": observados, "decisiones": eventos, "archivos": archivos,
        "lote": None, "medallion_job_id": job_id, "base": {ruta: vigentes.get(ruta) for ruta in candidatas},
    }
    if simular:
        return informe

    if archivos:
        informe["lote"] = uuid4().hex
        cliente.files.create_directory((VOLUME / CONTROL / "objetos").as_posix())

        def auditar(detalle):
            registrar(spark, monitor_id, "VERIFICACION_VOLUMEN", {"lote": informe["lote"], **detalle})

        total_preparado = 0
        for ruta, archivo in observados.items():
            if archivo["ruta_canonica_relativa"] not in candidatas:
                continue
            total_preparado += archivo["bytes"]
            if total_preparado > LIMITE_LOTE:
                raise ValueError("El contenido preparado excede el máximo del lote.")
            destino = objeto(archivo["sha256"])
            if identidad(destino) == {"sha256": archivo["sha256"], "bytes": archivo["bytes"]}:
                continue
            contenido = descargas.get(ruta)
            if contenido is None:
                contenido = drive.descargar_csv(spark, metadatos[ruta])
            if hashlib.sha256(contenido).hexdigest() != archivo["sha256"]:
                raise RuntimeError("El archivo cambió antes de preparar el lote.")
            escribir(cliente.files, destino, contenido, auditar=auditar)
    registrar(spark, monitor_id, "SONDEO", informe)
    resultado = informe
    if archivos:
        envio = procesar_pendiente(spark, cliente.jobs, job_id, monitor_id, informe)
        resultado = {**envio, "decisiones": eventos}
    if conciliacion_anterior:
        return {**resultado, "conciliacion_anterior": conciliacion_anterior}
    return resultado

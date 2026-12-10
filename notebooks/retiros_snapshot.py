"""Control durable para retiros lógicos. Se ejecuta en el driver de Databricks."""

import hashlib
import json
import re
import uuid
from pathlib import Path


CATALOGO = "creditos_uc_ejemplo"
SOLICITUDES = f"{CATALOGO}.auditoria.solicitudes_eliminacion"
CONTROL = f"{CATALOGO}.auditoria.control_retiros_snapshot"
AUDITORIA = f"{CATALOGO}.auditoria.ejecuciones_etl"
INVENTARIO = f"{CATALOGO}.auditoria.inventario_archivos_fuente"
BRONZE = f"{CATALOGO}.bronze.creditos_hipotecarios_raw"
SILVER = f"{CATALOGO}.silver.creditos_hipotecarios_delta"
GOLD = f"{CATALOGO}.gold.fact_creditos"
VOLUME = f"/Volumes/{CATALOGO}/bronze/data_input"
CARPETAS = {"creditos_comma": "CREDITOS_COMMA", "creditos_semicolon": "CREDITOS_SEMICOLON"}
NOMBRE_SNAPSHOT = "substring_index(_archivo_origen, '/', -1)"


def inicializar_control(spark, ddl):
    spark.sql(ddl).collect()
    detalle = spark.sql(f"DESCRIBE DETAIL {CONTROL}").first()
    propiedades = {k.lower(): v.lower() for k, v in detalle["properties"].items()}
    campos = {f.name: f.dataType.simpleString() for f in spark.table(CONTROL).schema}
    esperados = {
        "id_solicitud": "string", "nombre_archivo": "string", "ruta_canonica": "string",
        "sha256": "string", "size_bytes": "bigint", "id_inventario": "string",
        "aprobador": "string", "fecha_aprobacion": "timestamp", "intento": "string",
        "id_ejecucion_job": "string", "exclusion_activa": "boolean", "plan": "string",
        "version_bronze": "bigint", "version_silver": "bigint", "version_gold": "bigint",
        "version_silver_consumida": "bigint",
    }
    if (detalle["format"] != "delta" or campos != esperados
            or propiedades.get("delta.isolationlevel") != "serializable"
            or propiedades.get("delta.enabledeletionvectors") != "false"):
        raise RuntimeError("El control de retiros existente no coincide con el contrato.")


def validar_ruta(nombre, ruta):
    carpeta, _, archivo = ruta.partition("/")
    if (carpeta not in CARPETAS or not nombre or archivo != nombre
            or not archivo.lower().endswith(".csv") or archivo.startswith((".", "_", "~"))
            or any(c in archivo for c in "/\\:") or not archivo.isprintable()):
        raise ValueError("Se requiere la ruta canónica de un snapshot de créditos.")
    return CARPETAS[carpeta]


def uuid_solicitud(valor):
    if str(uuid.UUID(valor)) != valor:
        raise ValueError("El identificador de solicitud debe ser un UUID canónico.")
    return valor


def validar_identidad_job(run_id):
    if not run_id or not run_id.isascii() or not run_id.isdecimal():
        raise RuntimeError("El retiro debe ejecutarse dentro del Job Medallion.")


def fila_unica(filas, mensaje, opcional=False):
    if not filas and opcional:
        return None
    if len(filas) != 1:
        raise RuntimeError(mensaje)
    return filas[0].asDict()


def consultar(spark, tabla, solicitud, opcional=False):
    return fila_unica(
        spark.sql(f"SELECT * FROM {tabla} WHERE id_solicitud = :id", args={"id": solicitud}).take(2),
        f"No se encontró una fila única en {tabla} para la solicitud.",
        opcional,
    )


def pendientes(spark):
    return spark.sql(f"""
        SELECT s.id_solicitud, s.nombre_archivo, s.ruta_canonica, s.fecha_solicitud,
               s.sha256_solicitado, c.sha256 AS sha256_aprobado, c.aprobador
        FROM {SOLICITUDES} s LEFT JOIN {CONTROL} c USING (id_solicitud)
        WHERE s.estado = 'PENDIENTE'
        ORDER BY s.fecha_solicitud, s.id_solicitud
    """)


def ruta_relativa_csv(ruta, volumen=VOLUME):
    texto = ruta.as_posix() if isinstance(ruta, Path) else str(ruta or "")
    return texto.removeprefix("dbfs:").removeprefix(f"{Path(volumen).as_posix()}/")


def identidad_retiro(registro):
    return registro["ruta_canonica"], registro["sha256"]


def exclusion_para(exclusiones, ruta, sha256, volumen=VOLUME):
    return exclusiones.get((ruta_relativa_csv(ruta, volumen), sha256))


def nombres_con_retiros(exclusiones):
    return {r["nombre_archivo"] for r in exclusiones.values()}


def cargar_exclusiones(spark, catalogo, solicitud="", run_id=""):
    # La ingesta histórica puede aprovisionarse antes del sistema de retiros.
    if catalogo != CATALOGO:
        if solicitud:
            raise RuntimeError("Inicializa el control de retiros en creditos_uc_ejemplo.")
        return {}, None
    if not spark.catalog.tableExists(CONTROL):
        if solicitud or (spark.catalog.tableExists(AUDITORIA) and spark.sql(f"""
            SELECT 1 FROM {AUDITORIA}
            WHERE notebook = 'RETIRO_SNAPSHOT' AND operacion = 'EXCLUSION_ACTIVA'
            LIMIT 1
        """).take(1)):
            raise RuntimeError("Falta el control de retiros. Recupera sus exclusiones antes de ejecutar el pipeline.")
        return {}, None
    filas = spark.sql(f"""
        SELECT c.*, s.estado
        FROM {CONTROL} c LEFT JOIN {SOLICITUDES} s USING (id_solicitud)
        WHERE c.exclusion_activa OR s.estado = 'EN_PROCESO'
    """).collect()
    excluidos = {}
    abiertos = []
    for fila in filas:
        r = fila.asDict()
        if r["estado"] not in {"EN_PROCESO", "ERROR", "COMPLETADA"}:
            raise RuntimeError("La exclusión carece de un estado de solicitud válido.")
        validar_ruta(r["nombre_archivo"], r["ruta_canonica"])
        if r["estado"] != "COMPLETADA":
            abiertos.append(r)
        if r["exclusion_activa"]:
            clave = identidad_retiro(r)
            if not re.fullmatch(r"[0-9a-f]{64}", clave[1] or "") or clave in excluidos:
                raise RuntimeError("Hay una exclusión inválida o duplicada por ruta canónica y SHA-256.")
            excluidos[clave] = r
    if not solicitud:
        if abiertos:
            raise RuntimeError("Hay un retiro sin conciliar. Reanúdalo antes de publicar nuevas versiones.")
        return excluidos, None
    validar_identidad_job(run_id)
    if (len(abiertos) != 1 or abiertos[0]["id_solicitud"] != solicitud
            or abiertos[0]["id_ejecucion_job"] != run_id or abiertos[0]["estado"] != "EN_PROCESO"
            or not abiertos[0]["exclusion_activa"]):
        raise RuntimeError("La solicitud no tiene un retiro reclamado para este Job.")
    return excluidos, abiertos[0]


def metadatos_archivo(ruta):
    datos = ruta.stat()
    digest = hashlib.sha256()
    tamaño = 0
    with ruta.open("rb") as flujo:
        for bloque in iter(lambda: flujo.read(1024 * 1024), b""):
            tamaño += len(bloque)
            digest.update(bloque)
    despues = ruta.stat()
    if (tamaño != datos.st_size or tamaño != despues.st_size
            or datos.st_mtime_ns != despues.st_mtime_ns):
        raise RuntimeError("El CSV canónico cambió durante la verificación.")
    return {"sha256": digest.hexdigest(), "size_bytes": tamaño}


def evidencia_tras_ausencia(spark, nombre, archivo, clase, ausencia, datos):
    filas = spark.sql(f"""
        SELECT id_ejecucion, ts_evento, ruta_lab, clasificacion, estado_detectado, accion,
               size_origen_bytes, size_lab_bytes, sha256_origen, sha256_lab
        FROM {INVENTARIO}
        WHERE nombre_archivo = :nombre AND id_ejecucion <> :lote_actual
        ORDER BY ts_evento DESC, id_ejecucion DESC
    """, args={"nombre": nombre, "lote_actual": ausencia["id_ejecucion"]}).collect()

    # Revisar los eventos por nombre, incluso los de otra ruta. Filtrar antes por
    # ruta o por estado ocultaría incidencias posteriores a la última validación.
    ts_anterior = ausencia["ts_evento"]
    for indice, evento in enumerate(filas):
        lote = evento["id_ejecucion"]
        ts = evento["ts_evento"]
        if (ts is None or ts >= ts_anterior
                or (indice + 1 < len(filas) and filas[indice + 1]["ts_evento"] == ts)):
            raise RuntimeError(f"No se puede determinar el orden del historial de SETUP en el lote {lote}.")
        ts_anterior = ts
        if (evento["ruta_lab"] or "").removeprefix("dbfs:") != archivo:
            raise RuntimeError(f"El historial de SETUP contiene una ruta canónica distinta en el lote {lote}.")
        estado = evento["estado_detectado"]
        if estado == "ELIMINADO_ORIGEN" and evento["accion"] == "REPORTAR":
            continue
        if estado not in {"NUEVO", "MODIFICADO", "SIN_CAMBIOS"}:
            raise RuntimeError(f"La incidencia {estado} del lote {lote} invalida la evidencia anterior de SETUP.")
        if evento["clasificacion"] != clase:
            raise RuntimeError(f"La clasificación del lote {lote} no corresponde a la ruta canónica.")
        if evento["size_lab_bytes"] != datos["size_bytes"] or evento["size_origen_bytes"] != datos["size_bytes"]:
            raise RuntimeError(f"El tamaño actual no coincide con la evidencia de SETUP del lote {lote}.")
        if evento["sha256_lab"] != datos["sha256"] or evento["sha256_origen"] != datos["sha256"]:
            raise RuntimeError(f"El SHA-256 actual no coincide con la evidencia de SETUP del lote {lote}.")
        return lote
    raise RuntimeError("No hay evidencia previa de SETUP para validar el CSV canónico ausente en incoming.")


def observar_archivo(spark, solicitud):
    nombre, ruta = solicitud["nombre_archivo"], solicitud["ruta_canonica"]
    clase = validar_ruta(nombre, ruta)
    archivo = Path(VOLUME) / ruta
    copias = [
        otra for carpeta in (*CARPETAS, "ubigeo", "no_clasificados")
        if (otra := Path(VOLUME) / carpeta / nombre).is_file()
    ]
    if copias != [archivo]:
        raise RuntimeError("La copia canónica falta o el nombre está duplicado.")
    for carpeta in (Path(VOLUME) / "_actualizaciones_setup").iterdir():
        if ((carpeta / "preparado").is_file() and not (carpeta / "revertido").is_file()
                and not (carpeta / "inventariado").is_file()):
            intencion = json.loads((carpeta / "intencion.json").read_bytes())
            if intencion["nombre"] == nombre:
                raise RuntimeError("SETUP tiene una publicación pendiente para ese archivo.")
    filas = spark.sql(f"""
        WITH ultimo AS (SELECT id_ejecucion FROM {INVENTARIO}
          GROUP BY id_ejecucion ORDER BY max(ts_evento) DESC, id_ejecucion DESC LIMIT 1)
        SELECT i.* FROM {INVENTARIO} i JOIN ultimo u USING (id_ejecucion)
        WHERE i.nombre_archivo = :nombre
    """, args={"nombre": nombre}).take(2)
    lote = fila_unica(filas, "Se requiere un evento único en el último inventario de SETUP.")
    datos = metadatos_archivo(archivo)
    if lote["estado_detectado"] == "ELIMINADO_ORIGEN":
        if (lote["ruta_lab"] or "").removeprefix("dbfs:") != str(archivo) or lote["accion"] != "REPORTAR":
            raise RuntimeError("El evento ELIMINADO_ORIGEN no acredita la ausencia para esta ruta canónica.")
        validado = evidencia_tras_ausencia(spark, nombre, str(archivo), clase, lote, datos)
        return {**datos, "id_inventario": validado, "id_inventario_ausencia": lote["id_ejecucion"]}
    if ((lote["ruta_lab"] or "").removeprefix("dbfs:") != str(archivo)
            or lote["clasificacion"] != clase
            or lote["estado_detectado"] not in {"NUEVO", "MODIFICADO", "SIN_CAMBIOS"}
            or lote["sha256_lab"] != datos["sha256"] or lote["sha256_origen"] != datos["sha256"]
            or lote["size_lab_bytes"] != datos["size_bytes"]):
        raise RuntimeError("La versión canónica no coincide con el inventario validado de SETUP.")
    return {**datos, "id_inventario": lote["id_ejecucion"]}


def validar_linaje_crudo(spark, nombre, ruta):
    # La consolidada pierde la ruta completa. Contrastar los staging antes de borrar por nombre.
    for carpeta, tabla in (("creditos_comma", "creditos_hipotecarios_raw_comma"),
                           ("creditos_semicolon", "creditos_hipotecarios_raw_semicolon")):
        otra_ruta = spark.sql(f"""
            SELECT 1 FROM {CATALOGO}.bronze.{tabla}
            WHERE {NOMBRE_SNAPSHOT} = :nombre
              AND (NOT :staging_correcto OR regexp_replace(_archivo_origen, '^dbfs:', '') <> :ruta)
            LIMIT 1
        """, args={"nombre": nombre, "ruta": f"{VOLUME}/{ruta}",
                   "staging_correcto": ruta.startswith(f"{carpeta}/")}).take(1)
        if otra_ruta:
            raise RuntimeError("El nombre tiene linaje histórico en otro staging o ruta.")


def auditar(spark, r, fase, estado="OK", tabla=None, version=None, filas=None, clave_evento=None, **detalle):
    intento = r.get("intento") or "aprobacion"
    evento = str(uuid.uuid5(uuid.NAMESPACE_URL, f'{r["id_solicitud"]}/{clave_evento or intento}/{fase}/{estado}'))
    payload = json.dumps({
        "id_solicitud": r["id_solicitud"], "intento": r.get("intento"),
        "id_ejecucion_job": r.get("id_ejecucion_job"), "ruta_canonica": r["ruta_canonica"],
        "sha256": r.get("sha256"), "id_inventario": r.get("id_inventario"),
        "usuario_ejecucion": spark.sql("SELECT current_user() AS actor").first()["actor"],
        "estado": estado, "fase": fase, **detalle,
    }, ensure_ascii=False)
    spark.sql(f"""
        INSERT INTO {AUDITORIA}
        (id_ejecucion, notebook, capa, tabla, operacion, estado, filas, version_delta, ts_inicio, ts_fin, detalle)
        SELECT :evento, 'RETIRO_SNAPSHOT', :capa, :tabla, :fase, :estado,
               CAST(:filas AS BIGINT), CAST(:version AS BIGINT), current_timestamp(), current_timestamp(), :detalle
        WHERE NOT EXISTS (SELECT 1 FROM {AUDITORIA} WHERE id_ejecucion = :evento)
    """, args={"evento": evento, "capa": tabla.split(".")[-2] if tabla else "auditoria",
               "tabla": tabla.split(".")[-1] if tabla else "solicitudes_eliminacion",
               "fase": fase, "estado": estado, "filas": filas, "version": version, "detalle": payload}).collect()


def auditar_reingesta(spark, retiro, lote, run_id, origen, fecha):
    auditar(spark, retiro, "REINGESTA_BLOQUEADA", estado="BLOQUEADA",
            tabla=INVENTARIO, clave_evento=lote, id_lote_setup=lote,
            id_ejecucion_job=run_id or None, nombre_archivo=retiro["nombre_archivo"],
            ruta_origen=str(origen), fecha_deteccion=fecha.isoformat(),
            motivo="La ruta canónica y el SHA-256 coinciden con una exclusión activa.")


def auditar_ingesta(spark, tabla_auditoria, *, run_id, id_etapa, notebook, capa,
                    tabla, operacion, estado, filas, version, inicio, detalle):
    detalle = json.dumps({**detalle, "id_ejecucion_job": run_id}, ensure_ascii=False)
    spark.sql(f"""
        INSERT INTO {tabla_auditoria}
        (id_ejecucion, notebook, capa, tabla, operacion, estado, filas, version_delta, ts_inicio, ts_fin, detalle)
        SELECT :id, :notebook, :capa, :tabla, :operacion, :estado, CAST(:filas AS BIGINT),
               CAST(:version AS BIGINT), :inicio, current_timestamp(), :detalle
    """, args={"id": id_etapa, "notebook": notebook, "capa": capa, "tabla": tabla,
               "operacion": operacion, "estado": estado, "filas": filas, "version": version,
               "inicio": inicio, "detalle": detalle}).collect()


def aprobar(spark, solicitud):
    r = consultar(spark, SOLICITUDES, uuid_solicitud(solicitud))
    if r["estado"] != "PENDIENTE" or not r["motivo"].strip():
        raise RuntimeError("Solo se pueden aprobar solicitudes pendientes con motivo.")
    datos = observar_archivo(spark, r)
    if r.get("sha256_solicitado") not in (None, datos["sha256"]):
        raise RuntimeError("El CSV canónico cambió desde el registro de esta solicitud.")
    validar_linaje_crudo(spark, r["nombre_archivo"], r["ruta_canonica"])
    actor = spark.sql("SELECT current_user() AS actor").first()["actor"]
    spark.sql(f"""
        INSERT INTO {CONTROL}
        (id_solicitud, nombre_archivo, ruta_canonica, sha256, size_bytes, id_inventario,
         aprobador, fecha_aprobacion, exclusion_activa)
        SELECT s.id_solicitud, s.nombre_archivo, s.ruta_canonica, :sha, :size, :lote,
               current_user(), current_timestamp(), false
        FROM {SOLICITUDES} s
        WHERE s.id_solicitud = :id AND s.estado = 'PENDIENTE'
          AND s.nombre_archivo = :nombre AND s.ruta_canonica = :ruta
          AND (s.sha256_solicitado IS NULL OR s.sha256_solicitado = :sha)
          AND NOT EXISTS (
              SELECT 1 FROM {CONTROL} c LEFT JOIN {SOLICITUDES} previa ON previa.id_solicitud = c.id_solicitud
              WHERE c.id_solicitud = s.id_solicitud OR (
                  c.ruta_canonica = s.ruta_canonica AND c.sha256 = :sha
                  AND (c.exclusion_activa OR previa.estado IN ('PENDIENTE', 'EN_PROCESO'))
              )
          )
    """, args={"id": solicitud, "nombre": r["nombre_archivo"], "ruta": r["ruta_canonica"],
               "sha": datos["sha256"], "size": datos["size_bytes"], "lote": datos["id_inventario"]}).collect()
    aprobada = consultar(spark, CONTROL, solicitud, opcional=True)
    if aprobada is None:
        raise RuntimeError("No se pudo aprobar: revisa el estado de la solicitud o si la misma versión ya tiene un retiro.")
    if (aprobada["sha256"], aprobada["ruta_canonica"]) != (datos["sha256"], r["ruta_canonica"]):
        raise RuntimeError("La versión aprobada difiere. Cancela y registra una nueva solicitud.")
    evidencia_ausencia = {}
    if "id_inventario_ausencia" in datos and aprobada["id_inventario"] == datos["id_inventario"]:
        evidencia_ausencia["id_inventario_ausencia"] = datos["id_inventario_ausencia"]
    auditar(spark, aprobada, "APROBADA", aprobador=aprobada["aprobador"], actor=actor, **evidencia_ausencia)


def historial(spark, tabla):
    return spark.sql(f"DESCRIBE HISTORY {tabla}").select("version", "operation", "userMetadata")


def version_actual(spark, tabla):
    return historial(spark, tabla).selectExpr("max(version) AS v").first()["v"]


def firma_creditos(archivos):
    material = sorted((f["nombre_archivo"], f["clasificacion"], f["sha256_lab"]) for f in archivos)
    return hashlib.sha256(
        json.dumps(material, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def firma_publicada_bronze(commit, exclusiones):
    if commit is None:
        return None
    if commit["operation"] == "DELETE":
        for r in exclusiones.values():
            if r["version_bronze"] == commit["version"]:
                plan = json.loads(r["plan"])["bronze"]
                if plan["filas"].get(r["nombre_archivo"], 0):
                    return plan.get("firma_restante")
        return None
    try:
        metadata = json.loads(commit["userMetadata"] or "{}")
    except (TypeError, json.JSONDecodeError):
        return None
    return metadata.get("firma_inventario_creditos") if isinstance(metadata, dict) else None


def ultimo_commit_bronze(spark):
    return (historial(spark, BRONZE)
            .where("operation NOT IN ('OPTIMIZE', 'VACUUM START', 'VACUUM END')")
            .orderBy("version", ascending=False).first())


def evidencia_del_historial(commits, bajas=None):
    solo_metadatos = {
        "OPTIMIZE", "VACUUM START", "VACUUM END", "SET TBLPROPERTIES",
        "UNSET TBLPROPERTIES", "ADD COLUMNS", "CHANGE COLUMN",
    }
    for commit in commits:
        operacion = commit["operation"]
        if operacion in solo_metadatos:
            continue
        if operacion == "DELETE":
            return (bajas or {}).get(commit["version"])
        if operacion == "CREATE TABLE" and commit["version"] == 0:
            return {}
        try:
            datos = json.loads(commit["userMetadata"] or "{}")
        except (TypeError, json.JSONDecodeError):
            return None
        if (operacion == "WRITE" and isinstance(datos, dict)
                and datos.get("notebook") == "INGESTA_SILVER"
                and datos.get("version_evidencia_snapshots") == 1
                and isinstance(datos.get("evidencia_snapshots"), dict)):
            return datos
        return None
    return None


def bajas_con_evidencia(exclusiones):
    return {
        r["version_silver"]: plan["evidencia_silver"]
        for r in exclusiones.values() if r["version_silver"] is not None
        and (plan := json.loads(r["plan"]))["silver"]["filas"].get(r["nombre_archivo"], 0)
    }


def identidades_publicadas(exclusiones, evidencia, conteos):
    versiones = {}
    for nombre in nombres_con_retiros(exclusiones) & conteos.keys():
        registro = evidencia.get(nombre, {})
        ruta = registro.get("ruta_canonica")
        sha = registro.get("sha256")
        if (not ruta or not re.fullmatch(r"[0-9a-f]{64}", sha or "")
                or registro.get("filas") != conteos[nombre]):
            raise RuntimeError(f"No se puede acreditar la versión publicada de {nombre}.")
        validar_ruta(nombre, ruta)
        if exclusion_para(exclusiones, ruta, sha):
            raise RuntimeError(f"Una capa contiene la versión retirada de {nombre}.")
        versiones[nombre] = {"ruta_canonica": ruta, "sha256": sha}
    return versiones


def conteos(spark, tabla, version=None):
    df = spark.table(tabla) if version is None else spark.read.option("versionAsOf", version).table(tabla)
    filas = df.selectExpr(f"{NOMBRE_SNAPSHOT} AS archivo").groupBy("archivo").count().collect()
    if any(not row["archivo"] or not row["archivo"].strip() for row in filas):
        raise RuntimeError(f"{tabla} contiene filas sin linaje válido.")
    return {row["archivo"]: row["count"] for row in filas}


def marca_gold(spark):
    return spark.sql(f"""
        SELECT max(version_delta) AS v FROM {AUDITORIA}
        WHERE notebook = 'INGESTA_GOLD' AND tabla = 'fact_creditos' AND estado = 'OK'
    """).first()["v"]


def exigir_version_gold(spark, r, plan, version_reintento=None):
    filas = spark.sql(f"""
        SELECT detalle FROM {AUDITORIA}
        WHERE notebook = 'INGESTA_GOLD' AND tabla = 'fact_creditos' AND estado = 'OK'
          AND version_delta = :silver
    """, args={"silver": plan["silver"]["version"]}).collect()
    nombre = r["nombre_archivo"]
    identidad = {"ruta_canonica": r["ruta_canonica"], "sha256": r["sha256"]}
    for fila in filas:
        try:
            detalle = json.loads(fila["detalle"] or "{}")
        except (TypeError, json.JSONDecodeError):
            continue
        if (isinstance(detalle, dict) and detalle.get("version_gold") == plan["gold"]["version"]
                and detalle.get("versiones_snapshots", {}).get(nombre) == identidad):
            return
    # Un commit de Gold puede sobrevivir a un fallo antes de registrar el consumo CDF.
    # Solo se acepta para reintentar la misma publicación, nunca como recibo de un retiro.
    if version_reintento is not None:
        version_gold = plan["gold"]["version"]
        commit = historial(spark, GOLD).where(f"version = {version_gold}").first()
        if commit and commit["operation"] == "WRITE":
            try:
                metadata = json.loads(commit["userMetadata"] or "{}")
            except (TypeError, json.JSONDecodeError):
                metadata = {}
            if (isinstance(metadata, dict) and metadata.get("notebook") == "INGESTA_GOLD"
                    and metadata.get("version_silver") == version_reintento
                    and metadata.get("versiones_snapshots", {}).get(nombre) == identidad):
                return
    raise RuntimeError(f"Gold no acredita la identidad de la versión que se quiere retirar de {nombre}.")


def exigir_cdf(spark, tabla):
    propiedades = spark.sql(f"SHOW TBLPROPERTIES {tabla}").collect()
    if not any(f["key"].lower() == "delta.enablechangedatafeed" and f["value"].lower() == "true"
               for f in propiedades):
        raise RuntimeError(f"CDF debe estar habilitado en {tabla} antes del retiro.")


def crear_plan(spark, r, excluidos):
    exigir_cdf(spark, SILVER)
    plan = {}
    for capa, tabla in (("bronze", BRONZE), ("silver", SILVER), ("gold", GOLD)):
        version = version_actual(spark, tabla)
        plan[capa] = {"version": version, "filas": conteos(spark, tabla, version)}
    if marca_gold(spark) != plan["silver"]["version"]:
        raise RuntimeError("Gold debe estar al día con Silver antes de activar el retiro.")
    nombre = r["nombre_archivo"]
    if plan["gold"]["filas"].get(nombre, 0) != plan["silver"]["filas"].get(nombre, 0):
        raise RuntimeError("Gold y Silver presentan una discrepancia en el snapshot. Reconcilia antes del retiro.")
    evidencia = evidencia_del_historial(
        historial(spark, SILVER).orderBy("version", ascending=False).collect(), bajas_con_evidencia(excluidos)
    )
    if evidencia is None:
        raise RuntimeError("Silver no tiene evidencia de publicación confiable.")
    snapshots = dict(evidencia.get("evidencia_snapshots", {}))
    versiones_publicadas = identidades_publicadas(excluidos, snapshots, plan["silver"]["filas"])
    if plan["silver"]["filas"].get(nombre):
        version_publicada = snapshots.get(nombre, {})
        if (version_publicada.get("sha256") != r["sha256"]
                or version_publicada.get("ruta_canonica", r["ruta_canonica"]) != r["ruta_canonica"]
                or version_publicada.get("filas") != plan["silver"]["filas"][nombre]):
            raise RuntimeError("El snapshot Silver no corresponde a la versión aprobada.")
        if nombre in versiones_publicadas:
            exigir_version_gold(spark, r, plan)
    plan["identidad"] = {"ruta_canonica": r["ruta_canonica"], "sha256": r["sha256"]}
    snapshots.pop(nombre, None)
    plan["evidencia_silver"] = {**evidencia, "evidencia_snapshots": snapshots}
    archivos = spark.sql(f"""
        WITH ultimo AS (SELECT id_ejecucion FROM {INVENTARIO}
          GROUP BY id_ejecucion ORDER BY max(ts_evento) DESC, id_ejecucion DESC LIMIT 1)
        SELECT i.nombre_archivo, i.clasificacion, i.ruta_lab, i.sha256_lab
        FROM {INVENTARIO} i JOIN ultimo u USING (id_ejecucion)
        WHERE i.clasificacion IN ('CREDITOS_COMMA', 'CREDITOS_SEMICOLON')
          AND i.estado_detectado IN ('NUEVO', 'MODIFICADO', 'SIN_CAMBIOS')
    """).collect()
    activos = [f for f in archivos if not exclusion_para(excluidos, f["ruta_lab"], f["sha256_lab"])]
    firma_publicada = firma_publicada_bronze(ultimo_commit_bronze(spark), excluidos)
    if firma_creditos(activos) == firma_publicada:
        plan["bronze"]["firma_restante"] = firma_creditos(f for f in activos if f["nombre_archivo"] != nombre)
    elif plan["bronze"]["filas"].get(nombre):
        raise RuntimeError("La firma de Bronze no acredita la versión aprobada. Concilia el inventario antes del retiro.")
    return json.dumps(plan, ensure_ascii=False)


def transicion(spark, r, esperado, estado, detalle):
    spark.sql(f"""
        UPDATE {SOLICITUDES}
        SET estado = :estado, detalle = :detalle, fecha_actualizacion = current_timestamp()
        WHERE id_solicitud = :id AND estado = :esperado
    """, args={"estado": estado, "detalle": detalle,
               "id": r["id_solicitud"], "esperado": esperado}).collect()
    if consultar(spark, SOLICITUDES, r["id_solicitud"])["estado"] != estado:
        raise RuntimeError("No se confirmó la transición de estado esperada.")


def preparar(spark, solicitud, run_id, reanudar=False):
    validar_identidad_job(run_id)
    s = consultar(spark, SOLICITUDES, uuid_solicitud(solicitud))
    if s["estado"] == "COMPLETADA":
        r = consultar(spark, CONTROL, solicitud)
        auditar(spark, r, "COMPLETADA", versiones={k: r[f"version_{k}"] for k in ("bronze", "silver", "gold")})
        return False
    r = consultar(spark, CONTROL, solicitud)
    if (r["nombre_archivo"], r["ruta_canonica"]) != (s["nombre_archivo"], s["ruta_canonica"]):
        raise RuntimeError("La solicitud ya no coincide con su aprobación.")
    if s["estado"] not in ({"ERROR", "EN_PROCESO"} if reanudar else {"PENDIENTE"}):
        raise RuntimeError("La solicitud no admite esta acción. Usa reanudar para recuperar un intento.")
    otras = spark.sql(f"""
        SELECT s.id_solicitud FROM {SOLICITUDES} s LEFT JOIN {CONTROL} c USING (id_solicitud)
        WHERE s.id_solicitud <> :id AND (s.estado = 'EN_PROCESO'
            OR (c.exclusion_activa AND (s.estado <> 'COMPLETADA'
                OR (c.ruta_canonica = :ruta AND c.sha256 = :sha))))
        LIMIT 1
    """, args={"id": solicitud, "ruta": r["ruta_canonica"], "sha": r["sha256"]}).take(1)
    if otras:
        raise RuntimeError("Hay un retiro incompatible o sin conciliar.")
    intento = str(uuid.uuid4())
    spark.sql(f"""
        UPDATE {CONTROL} SET intento = :intento, id_ejecucion_job = :job
        WHERE id_solicitud = :id
    """, args={"intento": intento, "job": run_id, "id": solicitud}).collect()
    r = consultar(spark, CONTROL, solicitud)
    if r["intento"] != intento:
        raise RuntimeError("No se pudo acreditar el intento.")
    if s["estado"] != "EN_PROCESO":
        transicion(spark, r, s["estado"], "EN_PROCESO", f"Intento {intento}")
    auditar(spark, r, "SOLICITUD_RECLAMADA", estado_anterior=s["estado"])
    if not r["exclusion_activa"]:
        try:
            datos = observar_archivo(spark, r)
            if (datos["sha256"], datos["size_bytes"]) != (r["sha256"], r["size_bytes"]):
                raise RuntimeError("Cambió la versión aprobada del archivo.")
            validar_linaje_crudo(spark, r["nombre_archivo"], r["ruta_canonica"])
            previas = {}
            for fila in spark.sql(f"SELECT * FROM {CONTROL} WHERE exclusion_activa").collect():
                previa = fila.asDict()
                previas[identidad_retiro(previa)] = previa
            plan = crear_plan(spark, r, previas)
        except Exception as error:
            auditar(spark, r, "PREPARACION", estado="ERROR", tipo_error=type(error).__name__,
                    motivo="Fallo antes de activar la exclusión. Revisar salida del Job.")
            transicion(spark, r, "EN_PROCESO", "ERROR", "Falló la preparación antes de publicar datos.")
            raise
        spark.sql(f"""
            UPDATE {CONTROL} SET plan = :plan, exclusion_activa = true
            WHERE id_solicitud = :id AND intento = :intento AND NOT exclusion_activa
        """, args={"plan": plan, "id": solicitud, "intento": intento}).collect()
    _, r = cargar_exclusiones(spark, CATALOGO, solicitud, run_id)
    plan = json.loads(r["plan"])
    auditar(spark, r, "EXCLUSION_ACTIVA", versiones_iniciales={
        capa: plan[capa]["version"] for capa in ("bronze", "silver", "gold")
    })
    return True


def comprobar_recuento(antes, despues, nombre):
    esperados = {archivo: filas for archivo, filas in antes.items() if archivo != nombre}
    if despues != esperados:
        raise RuntimeError("El recuento por snapshot difiere del plan de retiro.")


def confirmar_baja(spark, r, capa, tabla):
    nombre = r["nombre_archivo"]
    plan_completo = json.loads(r["plan"])
    identidad = plan_completo.get("identidad")
    if identidad is not None and (identidad["ruta_canonica"], identidad["sha256"]) != identidad_retiro(r):
        raise RuntimeError("El plan y la solicitud ya no acreditan la misma versión del snapshot.")
    plan = plan_completo[capa]
    inicial, antes = plan["version"], plan["filas"]
    filas_objetivo = antes.get(nombre, 0)
    esperada = inicial + bool(filas_objetivo)
    actual = version_actual(spark, tabla)
    if actual == inicial and filas_objetivo:
        spark.sql(f"DELETE FROM {tabla} WHERE {NOMBRE_SNAPSHOT} = :nombre", args={"nombre": nombre}).collect()
        actual = version_actual(spark, tabla)
    if actual != esperada:
        raise RuntimeError(f"{tabla} presenta una versión externa al plan de retiro.")
    comprobar_recuento(antes, conteos(spark, tabla, actual), nombre)
    if filas_objetivo:
        commit = historial(spark, tabla).where(f"version = {actual}").first()
        if not commit or commit["operation"] != "DELETE":
            raise RuntimeError(f"No se pudo acreditar el commit de baja de {tabla}.")
        if capa == "silver":
            cambios = (spark.read.option("readChangeFeed", "true")
                       .option("startingVersion", actual).option("endingVersion", actual).table(tabla)
                       .selectExpr(f"{NOMBRE_SNAPSHOT} AS archivo", "_change_type")
                       .groupBy("archivo", "_change_type").count().collect())
            if [(f["archivo"], f["_change_type"], f["count"]) for f in cambios] != [(nombre, "delete", filas_objetivo)]:
                raise RuntimeError("CDF no acredita una baja exclusiva del snapshot aprobado.")
    return actual, inicial, filas_objetivo


def aplicar_baja(spark, r, capa, tabla):
    actual, inicial, filas_objetivo = confirmar_baja(spark, r, capa, tabla)
    auditar(spark, r, capa.upper(), tabla=tabla, version=actual, filas=filas_objetivo,
            version_anterior=inicial, conteo_objetivo_final=0)
    campo = {"bronze": "version_bronze", "silver": "version_silver"}[capa]
    spark.sql(f"""
        UPDATE {CONTROL} SET {campo} = :v
        WHERE id_solicitud = :id AND intento = :intento AND ({campo} IS NULL OR {campo} = :v)
    """, args={"v": actual, "id": r["id_solicitud"], "intento": r["intento"]}).collect()
    recibido = consultar(spark, CONTROL, r["id_solicitud"])
    if recibido[campo] != actual or recibido["intento"] != r["intento"]:
        raise RuntimeError(f"No se pudo confirmar la evidencia de {capa}.")
    return recibido


def aplicar_bronze_silver(spark, r):
    exigir_cdf(spark, SILVER)
    r = aplicar_baja(spark, r, "bronze", BRONZE)
    aplicar_baja(spark, r, "silver", SILVER)


def verificar_gold(spark, r, version_silver):
    if r["version_silver"] != version_silver or version_actual(spark, SILVER) != version_silver:
        raise RuntimeError("Gold requiere la versión Silver exacta acreditada por el retiro.")
    plan = json.loads(r["plan"])["gold"]
    esperada = plan["version"] + bool(plan["filas"].get(r["nombre_archivo"]))
    if version_actual(spark, GOLD) != esperada:
        raise RuntimeError("Gold presenta una versión externa al plan de retiro.")
    comprobar_recuento(plan["filas"], conteos(spark, GOLD), r["nombre_archivo"])


def acreditar_gold(spark, r, version_silver, id_gold):
    verificar_gold(spark, r, version_silver)
    if marca_gold(spark) != version_silver:
        raise RuntimeError("La bitácora de Gold no confirma el consumo de la versión Silver.")
    version = version_actual(spark, GOLD)
    plan = json.loads(r["plan"])["gold"]
    auditar(spark, r, "GOLD", tabla=GOLD, version=version,
            filas=plan["filas"].get(r["nombre_archivo"], 0), version_anterior=plan["version"],
            version_silver_consumida=version_silver, id_ejecucion_gold=id_gold)
    spark.sql(f"""
        UPDATE {CONTROL} SET version_gold = :v, version_silver_consumida = :silver
        WHERE id_solicitud = :id AND intento = :intento
    """, args={"v": version, "silver": version_silver, "id": r["id_solicitud"], "intento": r["intento"]}).collect()


def cerrar(spark, solicitud, run_id):
    r = consultar(spark, CONTROL, uuid_solicitud(solicitud), opcional=True) if spark.catalog.tableExists(CONTROL) else None
    if r is None or r["id_ejecucion_job"] != run_id:
        return  # La preparación no reclamó esta solicitud para este Job.
    s = consultar(spark, SOLICITUDES, solicitud)
    if s["estado"] != "EN_PROCESO":
        return
    if (not r["exclusion_activa"] or r["version_bronze"] is None or r["version_silver"] is None
            or r["version_gold"] is None or r["version_silver_consumida"] != r["version_silver"]):
        auditar(spark, r, "CIERRE", estado="ERROR", motivo="Resultado sin conciliar. Reanudar la misma solicitud.")
        raise RuntimeError("Retiro sin conciliar. Conserva la exclusión y reanuda la solicitud.")
    try:
        verificar_gold(spark, r, r["version_silver"])
        if (version_actual(spark, BRONZE) != r["version_bronze"]
                or version_actual(spark, GOLD) != r["version_gold"] or marca_gold(spark) != r["version_silver"]):
            raise RuntimeError("Las versiones actuales no coinciden con la evidencia del retiro.")
        for capa, tabla in (("bronze", BRONZE), ("silver", SILVER)):
            comprobar_recuento(json.loads(r["plan"])[capa]["filas"], conteos(spark, tabla), r["nombre_archivo"])
    except RuntimeError as error:
        auditar(spark, r, "CIERRE", estado="ERROR", motivo=str(error))
        raise
    versiones = {k: r[f"version_{k}"] for k in ("bronze", "silver", "gold")}
    auditar(spark, r, "CIERRE_VERIFICADO", versiones=versiones)
    transicion(spark, r, "EN_PROCESO", "COMPLETADA", "Retiro lógico conciliado en Bronze, Silver y Gold.")
    auditar(spark, r, "COMPLETADA", versiones=versiones)


def cancelar(spark, solicitud):
    s = consultar(spark, SOLICITUDES, uuid_solicitud(solicitud))
    r = consultar(spark, CONTROL, solicitud, opcional=True)
    if s["estado"] == "CANCELADA":
        return
    if s["estado"] not in {"PENDIENTE", "ERROR"} or (r and (r["exclusion_activa"] or r["plan"])):
        raise RuntimeError("Solo se pueden cancelar solicitudes sin efectos aplicados.")
    auditar(spark, r or s, "CANCELADA", actor=spark.sql("SELECT current_user() AS actor").first()["actor"])
    transicion(spark, s, s["estado"], "CANCELADA", "Solicitud cancelada antes de aplicar el retiro.")

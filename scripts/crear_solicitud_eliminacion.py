"""Registra solicitudes de eliminación de archivos canónicos mediante Databricks CLI."""

import argparse
import hashlib
import json
import re
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory


PERFIL = "workspace-ejemplo"
WAREHOUSE_ADMINISTRACION = None
VOLUMEN = "/Volumes/creditos_uc_ejemplo/bronze/data_input"
CARPETAS = ("creditos_comma", "creditos_semicolon")
CATALOGO = "creditos_uc_ejemplo"
ESQUEMA = f"{CATALOGO}.auditoria"
TABLA = f"{ESQUEMA}.solicitudes_eliminacion"
TABLA_CONTROL = f"{ESQUEMA}.control_retiros_snapshot"
DDL = Path(__file__).resolve().parents[1] / "sql" / "crear_tabla_solicitudes_eliminacion.sql"
ESTADOS = ("PENDIENTE", "EN_PROCESO", "COMPLETADA", "ERROR", "CANCELADA")
COLUMNAS = {
    "id_solicitud": "string", "nombre_archivo": "string", "ruta_canonica": "string",
    "sha256_solicitado": "string",
    "motivo": "string", "solicitante": "string", "fecha_solicitud": "timestamp_ltz",
    "estado": "string", "fecha_actualizacion": "timestamp_ltz", "detalle": "string",
}
COLUMNAS_NULABLES = {"detalle", "sha256_solicitado"}
MIGRAR_IDENTIDAD = f"ALTER TABLE {TABLA} ADD COLUMNS (sha256_solicitado STRING)"
ENDPOINT_SQL = "/api/2.0/sql/statements"
TIMEOUT = 30
ESPERA_SQL = 120
INTENTOS_INSERCION = 3
CONFLICTOS = {"DELTA_CONCURRENT_APPEND", "DELTA_CONCURRENT_DELETE_READ"}
# La condición lee la misma tabla dentro de la escritura. No es un append ciego.
FILTRO_SOLICITUD = """
s.id_solicitud = :id_solicitud
OR (s.ruta_canonica = :ruta_canonica AND COALESCE(s.sha256_solicitado, c.sha256) = :sha256_solicitado
    AND s.estado IN ('PENDIENTE', 'EN_PROCESO'))
"""
INSERCION = f"""
INSERT INTO {TABLA} ({", ".join(COLUMNAS)})
SELECT :id_solicitud, :nombre_archivo, :ruta_canonica, :sha256_solicitado, :motivo, :solicitante,
       CAST(:fecha_solicitud AS TIMESTAMP), 'PENDIENTE',
       CAST(:fecha_solicitud AS TIMESTAMP), CAST(NULL AS STRING)
WHERE NOT EXISTS (
    SELECT 1 FROM {TABLA} s LEFT JOIN {TABLA_CONTROL} c ON c.id_solicitud = s.id_solicitud
    WHERE {FILTRO_SOLICITUD}
)
"""
CONFIRMACION = f"""
SELECT s.id_solicitud, s.ruta_canonica, s.estado, COALESCE(s.sha256_solicitado, c.sha256)
FROM {TABLA} s LEFT JOIN {TABLA_CONTROL} c ON c.id_solicitud = s.id_solicitud
WHERE {FILTRO_SOLICITUD}
LIMIT 2
"""


class ErrorCLI(RuntimeError):
    """La CLI no completó una llamada o devolvió una respuesta inesperada."""


class ErrorSQL(RuntimeError):
    def __init__(self, codigo, referencia, *, reintentable=False):
        super().__init__(f"Databricks SQL terminó con {codigo}. Sentencia: {referencia or 'sin identificador'}.")
        self.reintentable = reintentable


class ResultadoIncierto(RuntimeError):
    """El cliente no puede determinar el resultado final de una sentencia."""


def ejecutar_cli(*argumentos, timeout=TIMEOUT, salida_json=True):
    comando = ["databricks", *argumentos, "--profile", PERFIL, "--output", "json"]
    operacion = " ".join(argumentos[:2])
    try:
        resultado = subprocess.run(
            comando, capture_output=True, stdin=subprocess.DEVNULL,
            timeout=timeout, check=False, shell=False,
        )
    except FileNotFoundError as error:
        raise ErrorCLI("No se encontró Databricks CLI en PATH.") from error
    except subprocess.TimeoutExpired as error:
        raise ErrorCLI(f"{operacion} excedió {timeout} segundos.") from error
    except OSError as error:
        raise ErrorCLI(f"No se pudo ejecutar {operacion}.") from error

    if resultado.returncode:
        # Los errores de autenticación pueden incluir configuración. No mostrar stderr crudo.
        mensaje = resultado.stderr.decode("utf-8", errors="replace").casefold()
        if re.search(r"unauthenticated|unauthorized|default auth|authentication|invalid.access.token|\b401\b", mensaje):
            detalle = f"Falló la autenticación del perfil {PERFIL}"
        elif re.search(r"permission.denied|forbidden|insufficient.privileges|does not have .*permission|\b403\b", mensaje):
            detalle = "La identidad autenticada carece de permisos"
        elif re.search(r"not.found|does.not.exist|no such file|\b404\b", mensaje):
            detalle = "No existe la ruta o el recurso solicitado"
        else:
            detalle = "Falló Databricks CLI"
        raise ErrorCLI(f"{detalle} en {operacion} (salida {resultado.returncode}).")
    if not salida_json:
        return None
    try:
        contenido = resultado.stdout.decode("utf-8")
    except UnicodeError as error:
        raise ErrorCLI(f"{operacion} no devolvió UTF-8 válido.") from error
    try:
        return json.loads(contenido)
    except json.JSONDecodeError as error:
        raise ErrorCLI(f"{operacion} no devolvió JSON válido.") from error


def nombre_directo(nombre):
    return (
        isinstance(nombre, str) and bool(nombre) and nombre == nombre.strip()
        and nombre not in {".", ".."} and nombre.isprintable()
        and not any(c in nombre for c in "/\\:")
    )


def es_csv_canonico(nombre):
    return (
        nombre_directo(nombre) and nombre.lower().endswith(".csv") and len(nombre) > 4
        and not nombre.startswith((".", "_", "~"))
        and not nombre[:-4].lower().endswith((".tmp", ".temp", ".partial", ".part"))
    )


def validar_ruta_canonica(ruta):
    componentes = ruta.split("/")
    if len(componentes) != 2 or componentes[0] not in CARPETAS or not es_csv_canonico(componentes[1]):
        raise ValueError("La ruta no corresponde a un CSV directo de una carpeta canónica autorizada.")
    return componentes[0], componentes[1]


def listar_directorio(ruta):
    datos = ejecutar_cli("fs", "ls", f"dbfs:{ruta}")
    if not isinstance(datos, list):
        raise ErrorCLI(f"Formato inesperado del listado de {ruta}.")
    entradas = {}
    for entrada in datos:
        if (not isinstance(entrada, dict) or not isinstance(entrada.get("name"), str)
                or not isinstance(entrada.get("is_directory"), bool)):
            raise ErrorCLI(f"Entrada incompleta en el listado de {ruta}.")
        nombre = entrada["name"]
        if nombre in entradas:
            raise ErrorCLI(f"El listado de {ruta} contiene nombres duplicados.")
        entradas[nombre] = entrada
    return entradas


def listar_canonicos(carpeta):
    if carpeta not in CARPETAS:
        raise ValueError("Carpeta canónica no autorizada.")
    return {
        f"{carpeta}/{nombre}" for nombre, entrada in listar_directorio(f"{VOLUMEN}/{carpeta}").items()
        if not entrada["is_directory"] and es_csv_canonico(nombre) and entrada.get("size") != 0
    }


def solicitante_autenticado():
    identidad = ejecutar_cli("current-user", "me")
    if isinstance(identidad, dict):
        for campo in ("userName", "applicationId"):
            valor = identidad.get(campo)
            if isinstance(valor, str) and valor.strip() and valor.isprintable():
                return valor.strip()
    raise ErrorCLI("La CLI no devolvió una identidad autenticada utilizable.")


def seleccionar_warehouse(warehouse_id):
    if warehouse_id:
        if not re.fullmatch(r"[0-9a-fA-F]{16}", warehouse_id):
            raise ValueError("El identificador de SQL Warehouse debe tener 16 caracteres hexadecimales.")
        return warehouse_id
    respuesta = ejecutar_cli("warehouses", "list")
    almacenes = respuesta.get("warehouses", []) if isinstance(respuesta, dict) else respuesta
    if not isinstance(almacenes, list):
        raise ErrorCLI("La CLI devolvió un listado de SQL Warehouses inesperado.")
    ids = [w["id"] for w in almacenes if isinstance(w, dict) and w.get("id")]
    if len(ids) != 1:
        raise ValueError("Se requiere un SQL Warehouse accesible. Si hay varios, indica --warehouse-id.")
    return seleccionar_warehouse(ids[0])


def ejecutar_sql(warehouse, sentencia, parametros=None, *, usar_archivo=True, con_columnas=False):
    carga = {
        "warehouse_id": seleccionar_warehouse(None) if warehouse is None else warehouse, "statement": sentencia, "wait_timeout": "0s",
        "disposition": "INLINE", "format": "JSON_ARRAY",
        "parameters": [
            {"name": nombre, "value": valor, "type": "STRING"}
            for nombre, valor in (parametros or {}).items()
        ],
    }
    referencia = None
    try:
        if usar_archivo:
            with TemporaryDirectory(prefix="mivivienda-sql-") as directorio:
                archivo = Path(directorio) / "peticion.json"
                archivo.write_text(json.dumps(carga, ensure_ascii=False), encoding="utf-8")
                respuesta = ejecutar_cli("api", "post", ENDPOINT_SQL, "--json", f"@{archivo}")
        else:
            respuesta = ejecutar_cli("api", "post", ENDPOINT_SQL, "--json", json.dumps(carga))
        limite = time.monotonic() + ESPERA_SQL
        while isinstance(respuesta, dict) and isinstance(respuesta.get("status"), dict):
            identificador = respuesta.get("statement_id")
            if isinstance(identificador, str) and re.fullmatch(r"[a-zA-Z0-9-]{1,100}", identificador):
                if referencia and referencia != identificador:
                    break
                referencia = identificador
            estado = respuesta["status"].get("state")
            if estado == "SUCCEEDED":
                resultado = respuesta.get("result") or {}
                manifiesto = respuesta.get("manifest") or {}
                if (isinstance(manifiesto, dict) and not manifiesto.get("truncated")
                        and isinstance(resultado, dict) and resultado.get("next_chunk_index") is None
                        and isinstance(resultado.get("data_array", []), list)):
                    filas = resultado.get("data_array", [])
                    if not con_columnas:
                        return filas
                    columnas = (manifiesto.get("schema") or {}).get("columns", [])
                    if columnas and all(isinstance(c, dict) and isinstance(c.get("name"), str) for c in columnas):
                        return [c["name"] for c in columnas], filas
                break
            if estado == "FAILED":
                error = respuesta["status"].get("error")
                if not isinstance(error, dict):
                    error = {}
                mensaje = str(error.get("message") or "")
                clase = re.match(
                    r"\s*(?:Error running query:\s*)?"
                    r"\[(DELTA_[A-Z_]+|TABLE_OR_VIEW_NOT_FOUND|INSUFFICIENT_PERMISSIONS)(?:\.[A-Z_]+)*\]",
                    mensaje,
                )
                codigo_api = error.get("error_code")
                if not isinstance(codigo_api, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,80}", codigo_api):
                    codigo_api = "FAILED"
                codigo = clase[1] if clase else codigo_api
                sqlstate = error.get("sql_state")
                reintentable = bool(referencia) and codigo in CONFLICTOS and sqlstate in (None, "2D521") and (
                    codigo_api == codigo or sqlstate == "2D521" or codigo_api == "ABORTED"
                )
                raise ErrorSQL(codigo, referencia, reintentable=reintentable)
            restante = limite - time.monotonic()
            if estado not in {"PENDING", "RUNNING"} or not referencia or restante <= 0:
                break
            time.sleep(min(1, restante))
            restante = limite - time.monotonic()
            if restante <= 0:
                break
            respuesta = ejecutar_cli("api", "get", f"{ENDPOINT_SQL}/{referencia}", timeout=min(TIMEOUT, restante))
    except (ErrorCLI, KeyboardInterrupt) as error:
        if isinstance(error, ErrorCLI):
            detalle = str(error)
        else:
            detalle = "La espera se interrumpió."
        raise ResultadoIncierto(f"{detalle} Sentencia: {referencia or 'sin identificador'}.") from None
    raise ResultadoIncierto(
        f"No se pudo confirmar el resultado de Databricks SQL. Sentencia: {referencia or 'sin identificador'}."
    )


def tipo_columna(definicion):
    nombre = definicion["name"].strip().lower()
    return "timestamp_ltz" if nombre == "timestamp" else nombre


def validar_tabla(warehouse, exigir_restriccion=True, migrar=False):
    filas = ejecutar_sql(warehouse, f"DESCRIBE TABLE EXTENDED {TABLA} AS JSON")
    error_esquema = f"El esquema o las propiedades de {TABLA} son incompatibles. Revisa el DDL."
    try:
        ((texto,),) = filas
        metadata = json.loads(texto)
        columnas = {
            item["name"]: (tipo_columna(item["type"]), item["nullable"])
            for item in metadata["columns"]
        }
        contrato = {nombre: (tipo, nombre in COLUMNAS_NULABLES) for nombre, tipo in COLUMNAS.items()}
        legado = migrar and columnas == {n: c for n, c in contrato.items() if n != "sha256_solicitado"}
        claves = {"id_solicitud", "ruta_canonica", "estado", "sha256_solicitado"}
        compatible = (
            metadata["provider"].strip().lower() == "delta" and metadata["type"].strip().upper() == "MANAGED"
            and len(metadata["columns"]) == len(columnas)
            and (columnas == contrato or legado)
            and all(isinstance(item["nullable"], bool) for item in metadata["columns"])
            and all(item["type"].get("collation", "UTF8_BINARY") == "UTF8_BINARY"
                    for item in metadata["columns"] if item["name"] in claves)
            and not metadata.get("row_filter")
            and not any(mascara.get("column_name") in claves
                        for mascara in (metadata.get("column_masks") or []))
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        compatible = False
    if not compatible:
        raise ValueError(error_esquema)

    filas_propiedades = ejecutar_sql(warehouse, f"SHOW TBLPROPERTIES {TABLA}")
    try:
        propiedades = {clave.strip().lower(): valor for clave, valor in filas_propiedades}
        if len(propiedades) != len(filas_propiedades):
            raise ValueError("Propiedades repetidas.")
        if (propiedades.get("delta.isolationlevel", "").strip().lower() != "serializable"
                or propiedades.get("delta.enabledeletionvectors", "").strip().lower() != "false"):
            raise ValueError("Propiedades Delta incompatibles.")
        clave_check = "delta.constraints.solicitud_estado_valido"
        tiene_check = clave_check in propiedades
        if tiene_check or exigir_restriccion:
            restriccion = propiedades[clave_check].strip()
            while restriccion.startswith("(") and restriccion.endswith(")"):
                restriccion = restriccion[1:-1].strip()
            expresion = re.fullmatch(r"(?i:(?:estado|`estado`)\s+IN)\s*\((.*)\)", restriccion, re.DOTALL)
            if expresion is None or {valor.strip() for valor in expresion[1].split(",")} != {
                f"'{estado}'" for estado in ESTADOS
            }:
                raise ValueError("Restricción incompatible.")
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise ValueError(error_esquema) from error
    if legado:
        ejecutar_sql(warehouse, MIGRAR_IDENTIDAD)
        return validar_tabla(warehouse, exigir_restriccion=exigir_restriccion)
    return tiene_check


def inicializar_tabla(warehouse):
    ejecutar_cli("catalogs", "get", CATALOGO)
    ejecutar_cli("schemas", "get", ESQUEMA)
    crear, agregar_restriccion = DDL.read_text(encoding="utf-8").strip().split(";\n", 1)
    ejecutar_sql(warehouse, crear)
    if not validar_tabla(warehouse, exigir_restriccion=False, migrar=True):
        ejecutar_sql(warehouse, agregar_restriccion)
        validar_tabla(warehouse)


def hash_canonico(ruta):
    validar_ruta_canonica(ruta)
    sha = hashlib.sha256()
    with TemporaryDirectory(prefix="mivivienda-huella-") as directorio:
        copia = Path(directorio) / "snapshot.csv"
        ejecutar_cli("fs", "cp", f"dbfs:{VOLUMEN}/{ruta}", str(copia), salida_json=False, timeout=300)
        with copia.open("rb") as archivo:
            for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
                sha.update(bloque)
    return sha.hexdigest()


def crear_solicitud(ruta, motivo, solicitante):
    _, nombre = validar_ruta_canonica(ruta)
    if not motivo.strip() or not solicitante.strip():
        raise ValueError("Se requieren motivo y solicitante.")
    return {
        "id_solicitud": str(uuid.uuid4()), "nombre_archivo": nombre, "ruta_canonica": ruta,
        "sha256_solicitado": hash_canonico(ruta),
        "motivo": motivo.strip(), "solicitante": solicitante.strip(),
        "fecha_solicitud": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "estado": "PENDIENTE",
    }


def registrar_solicitud(warehouse, solicitud):
    validar_tabla(warehouse)
    ruta = solicitud["ruta_canonica"]
    carpeta, _ = validar_ruta_canonica(ruta)
    id_solicitud = solicitud["id_solicitud"]
    sha = solicitud["sha256_solicitado"]
    if not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        raise ValueError("Se requiere una huella SHA-256 válida para registrar la solicitud.")
    parametros = {nombre: solicitud[nombre] for nombre in COLUMNAS if nombre not in {
        "estado", "fecha_actualizacion", "detalle"
    }}
    for intento in range(INTENTOS_INSERCION):
        if ruta not in listar_canonicos(carpeta):
            raise ValueError("El archivo seleccionado ya no figura en su carpeta canónica.")
        if hash_canonico(ruta) != sha:
            raise ValueError("El archivo cambió desde la selección. Revisa la nueva versión.")
        try:
            ejecutar_sql(warehouse, INSERCION, parametros)
            break
        except ErrorSQL as error:
            if not error.reintentable or intento == INTENTOS_INSERCION - 1:
                raise
            time.sleep(0.25 * (intento + 1))
            validar_tabla(warehouse)
        except ResultadoIncierto as error:
            raise ResultadoIncierto(f"{error} Consulta el UUID {id_solicitud} antes de volver a enviar.") from None

    try:
        filas = ejecutar_sql(warehouse, CONFIRMACION, {
            "id_solicitud": id_solicitud, "ruta_canonica": ruta, "sha256_solicitado": sha,
        })
    except (ErrorSQL, ResultadoIncierto, KeyboardInterrupt) as error:
        raise ResultadoIncierto(f"{error} Consulta el UUID {id_solicitud} antes de volver a enviar.") from None
    if len(filas) > 1:
        raise ResultadoIncierto(f"Se encontraron registros coincidentes múltiples. Revisa el UUID {id_solicitud}.")
    try:
        ((id_encontrado, ruta_encontrada, estado, sha_encontrado),) = filas
        uuid.UUID(id_encontrado)
        if (ruta_encontrada != ruta or sha_encontrado != sha or estado not in ESTADOS
                or (id_encontrado != id_solicitud and estado not in {"PENDIENTE", "EN_PROCESO"})):
            raise ValueError("Resultado inesperado.")
    except (TypeError, ValueError, AttributeError):
        raise ResultadoIncierto(
            f"La inserción terminó, pero no se pudo confirmar la fila. Consulta el UUID {id_solicitud}."
        ) from None
    if id_encontrado != id_solicitud:
        raise ValueError(f"La ruta y el SHA-256 ya tienen una solicitud {estado}.")
    return estado


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--warehouse-id",
        help=f"ID del SQL Warehouse. Predeterminado para inicializar y validar: {WAREHOUSE_ADMINISTRACION}.",
    )
    modos = parser.add_mutually_exclusive_group()
    modos.add_argument("--inicializar", action="store_true", help="Crea y valida únicamente la tabla de solicitudes.")
    modos.add_argument("--validar", action="store_true", help="Verifica la tabla con consultas de metadatos de solo lectura.")
    opciones = parser.parse_args(argv)
    try:
        if opciones.inicializar or opciones.validar:
            warehouse = seleccionar_warehouse(opciones.warehouse_id or WAREHOUSE_ADMINISTRACION)
            if opciones.inicializar:
                inicializar_tabla(warehouse)
                print(f"Tabla disponible y validada: {TABLA}")
            else:
                validar_tabla(warehouse)
                print(f"Tabla validada: {TABLA}. Proveedor Delta, esquema, propiedades y CHECK compatibles.")
            return 0
        print("Consultando Databricks Volume…")
        solicitante = solicitante_autenticado()
        archivos = sorted(set().union(*(listar_canonicos(carpeta) for carpeta in CARPETAS)))
        if not archivos:
            raise ValueError("No se encontraron CSV canónicos en el Volume.")
        print("\nArchivos canónicos disponibles")
        for numero, ruta in enumerate(archivos, 1):
            print(f"[{numero}] {ruta} ({VOLUMEN}/{ruta})")

        numero = input("\nSelecciona el archivo que deseas retirar: ").strip()
        if not numero.isascii() or not numero.isdecimal() or not 1 <= int(numero) <= len(archivos):
            raise ValueError("Selecciona un número de la lista.")
        ruta = archivos[int(numero) - 1]
        motivo = input("Motivo de eliminación: ").strip()
        solicitud = crear_solicitud(ruta, motivo, solicitante)
        print(f"\nArchivo seleccionado: {solicitud['nombre_archivo']}\nRuta: {VOLUMEN}/{ruta}")
        print(f"Solicitante autenticado: {solicitante}")
        print(f"SHA-256 solicitado: {solicitud['sha256_solicitado']}")
        if input("¿Confirmas generar la solicitud? (SI/NO): ").strip().casefold() not in {"si", "sí"}:
            print("Solicitud cancelada.")
            return 0

        warehouse = seleccionar_warehouse(opciones.warehouse_id)
        print(f"Registrando solicitud {solicitud['id_solicitud']}…")
        estado = registrar_solicitud(warehouse, solicitud)
        print(f"Solicitud registrada. ID: {solicitud['id_solicitud']} | Estado: {estado}")
        return 0
    except ResultadoIncierto as error:
        print(f"Resultado no confirmado. {error}")
        return 1
    except (ErrorCLI, ErrorSQL, OSError, ValueError) as error:
        print(f"No se completó la operación. {error}")
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nSolicitud cancelada.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

import hashlib
import io
import json
import re
import subprocess
import unittest
import uuid
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from scripts import crear_solicitud_eliminacion as generador


WAREHOUSE = "a0123456789bcdef"
ID_PREVIO = "40095ef3-4076-4180-b792-42eaf8fe8844"
MOTIVO = "Corrección, según 'acta'; -- texto del usuario"
CSV = b"PLAZOS\n240\n"
HUELLA = hashlib.sha256(CSV).hexdigest()
TIPOS_DESCRIBE = {
    "id_solicitud": "string", "nombre_archivo": "string", "ruta_canonica": "string",
    "sha256_solicitado": "string",
    "motivo": "string", "solicitante": "string", "fecha_solicitud": "timestamp_ltz",
    "estado": "string", "fecha_actualizacion": "timestamp_ltz", "detalle": "string",
}


def respuesta(datos=None, codigo=0, stderr=""):
    return subprocess.CompletedProcess([], codigo, json.dumps(datos).encode(), stderr.encode())


def sentencia(estado, filas=None, error=None):
    salida = {"statement_id": "sentencia-123", "status": {"state": estado}}
    if filas is not None:
        salida["result"] = {"data_array": filas}
    if error:
        salida["status"]["error"] = error
    return respuesta(salida)


class GeneradorDeltaTest(unittest.TestCase):
    def setUp(self):
        self.identidad = "operador@example.test"
        self.ruta = "creditos_semicolon/Prueba.csv"
        self.filas = []
        self.inserciones = []
        self.sentencias = []
        self.consultas = []
        self.fallos_insercion = []
        self.fallo_confirmacion = None
        self.fallo_lectura = None
        self.fallo_identidad = None
        self.fallo_get = None
        self.respuestas_get = []
        self.respuesta_create = None
        self.tabla_existe = True
        self.desaparece = False
        self.contenidos_csv = []
        self.aislamiento = "Serializable"
        self.vectores_borrado = "false"
        self.formato = "delta"
        self.restriccion = self.expresion_estados()
        self.tipos = TIPOS_DESCRIBE.copy()
        self.nulabilidad = {nombre: nombre in {"detalle", "sha256_solicitado"} for nombre in self.tipos}
        self.politicas = {}
        self.warehouse_esperado = WAREHOUSE
        self.warehouses = [{"id": WAREHOUSE}]

    def expresion_estados(self):
        return "estado IN (" + ", ".join(f"'{e}'" for e in generador.ESTADOS) + ")"

    def propiedades(self):
        propiedades = {"delta.isolationLevel": self.aislamiento, "delta.enableDeletionVectors": self.vectores_borrado}
        if self.restriccion is not None:
            propiedades["delta.constraints.solicitud_estado_valido"] = self.restriccion
        return list(propiedades.items())

    def metadatos(self):
        return {
            "provider": self.formato, "type": "MANAGED", **self.politicas,
            "columns": [
                {"name": nombre, "type": {"name": tipo, **({"collation": "UTF8_BINARY"} if tipo == "string" else {})},
                 "nullable": self.nulabilidad[nombre]}
                for nombre, tipo in self.tipos.items()
            ],
        }

    def cli(self, comando, **kwargs):
        argumentos = tuple(comando[1:-4])
        self.assertEqual(comando[-4:], ["--profile", generador.PERFIL, "--output", "json"])
        self.assertIs(kwargs["shell"], False)
        self.assertGreater(kwargs["timeout"], 0)
        self.consultas.append(argumentos)
        if argumentos == ("current-user", "me"):
            return self.fallo_identidad or respuesta({"userName": self.identidad})
        if argumentos[:2] == ("fs", "ls"):
            carpeta = argumentos[2].rsplit("/", 1)[1]
            if self.desaparece and carpeta == "creditos_semicolon" and self.consultas.count(argumentos) > 1:
                return respuesta([])
            return respuesta([
                {"name": "Prueba.csv", "is_directory": False, "size": 1},
                {"name": "_tmp.csv", "is_directory": False},
                {"name": "Directorio.csv", "is_directory": True},
                {"name": "reporte.txt", "is_directory": False},
            ])
        if argumentos[:2] == ("fs", "cp"):
            self.assertEqual(argumentos[2], f"dbfs:{generador.VOLUMEN}/{self.ruta}")
            Path(argumentos[3]).write_bytes(self.contenidos_csv.pop(0) if self.contenidos_csv else CSV)
            return respuesta()
        if argumentos == ("warehouses", "list"):
            return respuesta(self.warehouses)
        if argumentos[:2] in {("catalogs", "get"), ("schemas", "get")}:
            return respuesta({})
        if argumentos[:2] == ("api", "get"):
            if isinstance(self.fallo_get, Exception):
                raise self.fallo_get
            if self.respuestas_get:
                return self.respuestas_get.pop(0)
            return sentencia("SUCCEEDED")
        self.assertEqual(argumentos[:4], ("api", "post", generador.ENDPOINT_SQL, "--json"))
        carga = json.loads(Path(argumentos[4][1:]).read_text(encoding="utf-8"))
        self.assertEqual(carga["warehouse_id"], self.warehouse_esperado)
        self.assertEqual(carga["wait_timeout"], "0s")
        self.assertEqual(carga["format"], "JSON_ARRAY")
        self.assertTrue(all(param["type"] == "STRING" for param in carga["parameters"]))
        params = {p["name"]: p["value"] for p in carga["parameters"]}
        sql = carga["statement"]
        self.sentencias.append((sql, params))
        if sql.startswith("DESCRIBE TABLE EXTENDED"):
            if not self.tabla_existe:
                return sentencia("FAILED", error={"error_code": "NOT_FOUND", "message": "[TABLE_OR_VIEW_NOT_FOUND]"})
            return self.fallo_lectura or sentencia("SUCCEEDED", [[json.dumps(self.metadatos())]])
        if sql == f"SHOW TBLPROPERTIES {generador.TABLA}":
            return sentencia("SUCCEEDED", self.propiedades())
        if "CREATE TABLE IF NOT EXISTS" in sql:
            if self.respuesta_create is not None:
                return self.respuesta_create
            self.tabla_existe = True
            return sentencia("SUCCEEDED")
        if "ADD CONSTRAINT" in sql:
            self.restriccion = self.expresion_estados()
            return sentencia("SUCCEEDED")
        if sql == generador.MIGRAR_IDENTIDAD:
            self.tipos["sha256_solicitado"] = "string"
            self.nulabilidad["sha256_solicitado"] = True
            return sentencia("SUCCEEDED")
        if sql == generador.INSERCION:
            self.assertNotIn(MOTIVO, sql)
            self.assertIn("WHERE NOT EXISTS", sql)
            self.inserciones.append(params)
            if self.fallos_insercion:
                fallo = self.fallos_insercion.pop(0)
                if callable(fallo):
                    return fallo()
                if isinstance(fallo, Exception):
                    raise fallo
                return fallo
            if not any(f["id_solicitud"] == params["id_solicitud"] or (
                self.misma_version_activa(f, params)
            ) for f in self.filas):
                self.filas.append({**params, "estado": "PENDIENTE"})
            return sentencia("SUCCEEDED")
        self.assertEqual(sql, generador.CONFIRMACION)
        if self.fallo_confirmacion:
            return self.fallo_confirmacion
        coinciden = [fila for fila in self.filas if fila["id_solicitud"] == params["id_solicitud"]
                     or self.misma_version_activa(fila, params)]
        self.assertIn("LIMIT 2", sql)
        return sentencia("SUCCEEDED", [[f["id_solicitud"], f["ruta_canonica"], f["estado"],
                                        f.get("sha256_solicitado") or f.get("sha256_aprobado")]
                                       for f in coinciden[:2]])

    def misma_version_activa(self, fila, params):
        return (fila["ruta_canonica"] == params["ruta_canonica"]
                and (fila.get("sha256_solicitado") or fila.get("sha256_aprobado")) == params["sha256_solicitado"]
                and fila["estado"] in {"PENDIENTE", "EN_PROCESO"})

    def correr(self, entradas=("2", MOTIVO, "sí"), argumentos=()):
        salida = io.StringIO()
        with patch.object(subprocess, "run", side_effect=self.cli), patch("builtins.input", side_effect=entradas), \
                patch.object(generador.time, "sleep"), redirect_stdout(salida):
            codigo = generador.main(list(argumentos))
        return codigo, salida.getvalue()

    def test_consulta_canonicos_y_confirma_una_insercion_parametrizada(self):
        codigo, salida = self.correr()
        self.assertEqual(codigo, 0)
        listados = [cmd[2].rsplit("/", 1)[-1] for cmd in self.consultas if cmd[:2] == ("fs", "ls")]
        self.assertEqual(listados, ["creditos_comma", "creditos_semicolon", self.ruta.split("/")[0]])
        fila, = self.filas
        self.assertEqual(fila["ruta_canonica"], self.ruta)
        self.assertEqual(fila["solicitante"], self.identidad)
        self.assertEqual(fila["motivo"], MOTIVO)
        self.assertEqual(fila["estado"], "PENDIENTE")
        self.assertEqual(fila["sha256_solicitado"], HUELLA)
        self.assertEqual(uuid.UUID(fila["id_solicitud"]).version, 4)
        self.assertEqual(datetime.fromisoformat(fila["fecha_solicitud"]).utcoffset(), timedelta(0))
        self.assertIn(fila["id_solicitud"], salida)
        self.assertIn("Solicitud registrada", salida)
        self.assertNotIn("Directorio.csv", salida)
        self.assertNotIn("_tmp.csv", salida)

    def test_duplicados_activos(self):
        for estado in ("PENDIENTE", "EN_PROCESO"):
            with self.subTest(estado=estado):
                previa = {"id_solicitud": ID_PREVIO, "estado": estado, "ruta_canonica": self.ruta,
                          "sha256_solicitado": HUELLA}
                self.filas = [previa.copy()]
                codigo, salida = self.correr()
                self.assertEqual(codigo, 1)
                self.assertIn(f"solicitud {estado}", salida)
                self.assertEqual(self.filas, [previa])

    def test_misma_ruta_distinta_huella_admite_nueva_solicitud(self):
        previa = {"id_solicitud": ID_PREVIO, "estado": "PENDIENTE", "ruta_canonica": self.ruta,
                  "sha256_aprobado": "a" * 64}
        self.filas.append(previa)
        self.assertEqual(self.correr()[0], 0)
        self.assertEqual(self.filas[0], previa)
        self.assertEqual(self.filas[1]["sha256_solicitado"], HUELLA)

    def test_cambio_entre_confirmacion_e_insercion_bloquea(self):
        self.contenidos_csv = [CSV, b"PLAZOS\n180\n"]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("cambió desde la selección", salida)
        self.assertFalse(self.inserciones)

    def test_homonimo_no_impide_insercion_y_conserva_historial(self):
        previa = {"id_solicitud": ID_PREVIO, "estado": "EN_PROCESO", "ruta_canonica": "creditos_comma/Prueba.csv"}
        self.filas = [previa.copy()]
        self.assertEqual(self.correr()[0], 0)
        self.assertEqual(self.filas[0], previa)
        self.assertEqual(len(self.filas), 2)

    def test_completada_no_impide_insercion_y_conserva_historial(self):
        previa = {"id_solicitud": ID_PREVIO, "estado": "COMPLETADA", "ruta_canonica": self.ruta}
        self.filas = [previa.copy()]
        self.assertEqual(self.correr()[0], 0)
        self.assertEqual(self.filas[0], previa)

    def test_motivo_vacio_y_cancelacion_no_envian_sql(self):
        self.assertEqual(self.correr(("2", "  "))[0], 1)
        self.assertEqual(self.correr(("2", MOTIVO, "NO"))[0], 0)
        self.assertEqual(self.sentencias, [])

    def test_ruta_arbitraria_rechazada(self):
        self.assertEqual(self.correr(("../Prueba.csv",))[0], 1)
        with self.assertRaises(ValueError):
            generador.crear_solicitud("../Prueba.csv", MOTIVO, self.identidad)
        self.assertFalse(self.sentencias)

    def test_archivo_desaparecido_no_envia_insercion(self):
        self.desaparece = True
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("ya no figura", salida)
        self.assertFalse(self.inserciones)

    def test_identidad_ausente_y_autenticacion_fallida(self):
        self.identidad = " "
        self.assertIn("identidad autenticada utilizable", self.correr()[1])
        self.fallo_identidad = respuesta(codigo=1, stderr="401 authentication token=no mostrar")
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("autenticación", salida)
        self.assertNotIn("no mostrar", salida)
        self.assertFalse(self.inserciones)

    def test_error_conexion_sql_antes_de_insertar(self):
        self.fallo_lectura = respuesta(codigo=1, stderr="503")
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("Resultado no confirmado", salida)
        self.assertFalse(self.inserciones)

    def test_fallo_confirmado_de_insercion_no_se_reintenta(self):
        self.fallos_insercion = [sentencia("FAILED", error={"error_code": "BAD_REQUEST", "message": "detalle sensible"})]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("BAD_REQUEST", salida)
        self.assertNotIn("detalle sensible", salida)
        self.assertEqual(len(self.inserciones), 1)

    def test_timeout_al_enviar_no_reintenta_insercion(self):
        self.fallos_insercion = [subprocess.TimeoutExpired("databricks", 30)]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("excedió", salida)
        self.assertIn(self.inserciones[0]["id_solicitud"], salida)
        self.assertEqual(len(self.inserciones), 1)

    def test_fallo_de_polling_conserva_referencia_y_no_reintenta(self):
        self.fallos_insercion = [sentencia("RUNNING")]
        self.fallo_get = subprocess.TimeoutExpired("databricks", 30)
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("sentencia-123", salida)
        self.assertEqual(len(self.inserciones), 1)

    def test_timeout_total_de_consulta_sql_no_reintenta_insercion(self):
        self.fallos_insercion = [sentencia("RUNNING")]
        with patch.object(generador, "ESPERA_SQL", 0):
            codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("No se pudo confirmar", salida)
        self.assertEqual(len(self.inserciones), 1)

    def test_conflicto_confirmado_reintenta_con_mismo_uuid(self):
        self.fallos_insercion = [sentencia("FAILED", error={"error_code": "ABORTED", "message": "[DELTA_CONCURRENT_APPEND]"})]
        self.assertEqual(self.correr()[0], 0)
        self.assertEqual(len(self.inserciones), 2)
        self.assertEqual(self.inserciones[0], self.inserciones[1])
        self.assertEqual(len(self.filas), 1)

    def test_conflictos_persistentes_tienen_limite(self):
        self.fallos_insercion = [
            sentencia("FAILED", error={"error_code": "ABORTED", "message": "[DELTA_CONCURRENT_APPEND]"})
            for _ in range(4)
        ]
        self.assertEqual(self.correr()[0], 1)
        self.assertEqual(len(self.inserciones), generador.INTENTOS_INSERCION)

    def test_reintento_detecta_solicitud_confirmada_por_otro_escritor(self):
        previa = {"id_solicitud": ID_PREVIO, "estado": "PENDIENTE", "ruta_canonica": self.ruta,
                  "sha256_solicitado": HUELLA}

        def conflicto():
            self.filas.append(previa.copy())
            return sentencia("FAILED", error={"error_code": "ABORTED", "message": "[DELTA_CONCURRENT_APPEND]"})

        self.fallos_insercion = [conflicto]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("solicitud PENDIENTE", salida)
        self.assertEqual(self.filas, [previa])
        self.assertEqual(self.inserciones[0], self.inserciones[1])

    def test_confirmacion_fallida_nunca_reenvia_insercion(self):
        self.fallo_confirmacion = sentencia("FAILED", error={"error_code": "INTERNAL_ERROR"})
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn(self.inserciones[0]["id_solicitud"], salida)
        self.assertEqual(len(self.inserciones), 1)
        self.assertEqual(len(self.filas), 1)

    def test_workspace_con_varios_warehouses_requiere_elegir(self):
        self.warehouses.append({"id": "1234567890abcdef"})
        self.assertIn("indica --warehouse-id", self.correr()[1])
        self.assertEqual(self.correr(argumentos=("--warehouse-id", WAREHOUSE))[0], 0)

    def test_inicializacion_idempotente_revisa_catalogo_esquema_y_check(self):
        self.restriccion = None
        self.tabla_existe = False
        self.warehouses = []
        for _ in range(2):
            self.assertEqual(self.correr(entradas=(), argumentos=("--inicializar", "--warehouse-id", WAREHOUSE))[0], 0)
        self.assertTrue(self.tabla_existe)
        self.assertNotIn(("warehouses", "list"), self.consultas)
        self.assertEqual(self.consultas.count(("catalogs", "get", generador.CATALOGO)), 2)
        self.assertEqual(self.consultas.count(("schemas", "get", generador.ESQUEMA)), 2)
        self.assertEqual(sum("CREATE TABLE IF NOT EXISTS" in sql for sql, _ in self.sentencias), 2)
        self.assertEqual(sum("ADD CONSTRAINT" in sql for sql, _ in self.sentencias), 1)
        self.assertFalse(self.inserciones)

    def test_validar_usa_warehouse_predeterminado_y_solo_lee_metadatos(self):
        self.warehouses = []
        with patch.object(generador, "WAREHOUSE_ADMINISTRACION", WAREHOUSE):
            codigo, salida = self.correr(entradas=(), argumentos=("--validar",))
        self.assertEqual(codigo, 0)
        self.assertIn(f"Tabla validada: {generador.TABLA}", salida)
        self.assertEqual(self.sentencias, [
            (f"DESCRIBE TABLE EXTENDED {generador.TABLA} AS JSON", {}),
            (f"SHOW TBLPROPERTIES {generador.TABLA}", {}),
        ])
        self.assertEqual([cmd[:2] for cmd in self.consultas], [("api", "post"), ("api", "post")])

    def test_migracion_agrega_huella_sin_reescribir_filas_y_es_idempotente(self):
        del self.tipos["sha256_solicitado"]
        del self.nulabilidad["sha256_solicitado"]
        previa = {"id_solicitud": ID_PREVIO, "estado": "COMPLETADA", "ruta_canonica": self.ruta}
        self.filas.append(previa)
        for _ in range(2):
            self.assertEqual(self.correr(entradas=(), argumentos=("--inicializar",))[0], 0)
        self.assertEqual(sum(sql == generador.MIGRAR_IDENTIDAD for sql, _ in self.sentencias), 1)
        self.assertEqual(self.filas, [previa])

    def test_validar_acepta_warehouse_explicito(self):
        self.warehouse_esperado = "0123456789abcdef"
        self.assertEqual(self.correr(entradas=(), argumentos=("--validar", "--warehouse-id", self.warehouse_esperado))[0], 0)

    def test_validar_falla_si_tabla_no_existe(self):
        self.tabla_existe = False
        codigo, salida = self.correr(entradas=(), argumentos=("--validar",))
        self.assertEqual(codigo, 1)
        self.assertIn("TABLE_OR_VIEW_NOT_FOUND", salida)
        self.assertEqual(len(self.sentencias), 1)

    def test_validar_rechaza_proveedor_y_check_ausente(self):
        self.formato = "parquet"
        self.assertIn("incompatibles", self.correr(entradas=(), argumentos=("--validar",))[1])
        self.formato = "delta"
        self.restriccion = None
        codigo, salida = self.correr(entradas=(), argumentos=("--validar",))
        self.assertEqual(codigo, 1)
        self.assertIn("incompatibles", salida)
        self.assertTrue(all(sql.startswith(("DESCRIBE", "SHOW")) for sql, _ in self.sentencias))

    def test_validar_rechaza_vectores_de_borrado_habilitados(self):
        self.vectores_borrado = "true"
        codigo, salida = self.correr(entradas=(), argumentos=("--validar",))
        self.assertEqual(codigo, 1)
        self.assertIn("incompatibles", salida)
        self.assertFalse(self.inserciones)

    def test_inicializar_consulta_statement_hasta_que_termine(self):
        self.respuesta_create = sentencia("PENDING")
        self.respuestas_get = [sentencia("RUNNING"), sentencia("SUCCEEDED")]
        self.assertEqual(self.correr(entradas=(), argumentos=("--inicializar",))[0], 0)
        self.assertEqual(self.consultas.count(("api", "get", f"{generador.ENDPOINT_SQL}/sentencia-123")), 2)
        self.assertFalse(self.inserciones)

    def test_inicializar_timeout_no_reenvia_ddl(self):
        self.respuesta_create = sentencia("PENDING")
        self.fallo_get = subprocess.TimeoutExpired("databricks", 30)
        codigo, salida = self.correr(entradas=(), argumentos=("--inicializar",))
        self.assertEqual(codigo, 1)
        self.assertIn("Resultado no confirmado", salida)
        self.assertIn("sentencia-123", salida)
        self.assertEqual(len(self.sentencias), 1)

    def test_modos_administrativos_son_excluyentes(self):
        salida = io.StringIO()
        with redirect_stderr(salida), self.assertRaises(SystemExit) as error:
            self.correr(entradas=(), argumentos=("--inicializar", "--validar"))
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.consultas, [])

    def test_contrato_del_ddl_coincide_con_columnas_y_estados(self):
        ddl = generador.DDL.read_text(encoding="utf-8")
        campos = dict(re.findall(r"^\s{4}(\w+) (STRING|TIMESTAMP)\b", ddl, re.MULTILINE))
        esperados = {campo: "TIMESTAMP" if tipo == "timestamp_ltz" else "STRING"
                     for campo, tipo in generador.COLUMNAS.items()}
        self.assertEqual(campos, esperados)
        self.assertIn(self.expresion_estados(), ddl)
        self.assertEqual(ddl.count(" COMMENT "), len(campos))

    def test_propiedades_incompatibles_impiden_insertar(self):
        self.aislamiento = "WriteSerializable"
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("incompatibles", salida)
        self.assertFalse(self.inserciones)

    def test_normaliza_timestamp_ltz_y_el_alias_de_spark(self):
        self.tipos["fecha_solicitud"] = "TIMESTAMP_LTZ"
        self.tipos["fecha_actualizacion"] = "timestamp"
        self.assertEqual(self.correr()[0], 0)

    def test_rechaza_timestamp_ntz_y_nulabilidad_incorrecta(self):
        self.tipos["fecha_solicitud"] = "timestamp_ntz"
        self.assertIn("incompatibles", self.correr()[1])
        self.tipos["fecha_solicitud"] = "timestamp_ltz"
        self.nulabilidad["id_solicitud"] = 0
        self.assertIn("incompatibles", self.correr()[1])
        self.assertFalse(self.inserciones)

    def test_tabla_existente_incompatible_no_recibe_alter(self):
        self.restriccion = None
        self.nulabilidad["fecha_actualizacion"] = True
        self.assertEqual(self.correr(argumentos=("--inicializar",))[0], 1)
        self.assertFalse(any("ADD CONSTRAINT" in sql for sql, _ in self.sentencias))

    def test_check_distinto_no_se_reemplaza(self):
        self.restriccion = self.expresion_estados().replace("PENDIENTE", "PEN DIENTE")
        self.assertIn("incompatibles", self.correr(argumentos=("--inicializar",))[1])
        self.assertFalse(any("ADD CONSTRAINT" in sql for sql, _ in self.sentencias))

    def test_check_equivalente_con_parentesis_y_orden_distinto(self):
        self.restriccion = "( `estado` in (" + ", ".join(f"'{e}'" for e in reversed(generador.ESTADOS)) + ") )"
        self.assertEqual(self.correr()[0], 0)

    def test_politicas_que_ocultan_claves_impiden_insertar(self):
        for politica in ({"row_filter": {"name": "filtro"}}, {"column_masks": [{"column_name": "estado"}]}):
            self.politicas = politica
            self.assertIn("incompatibles", self.correr()[1])
        self.assertFalse(self.inserciones)

    def test_solo_reintenta_clases_confirmadas_y_sqlstate_coherente(self):
        for error in (
            {"error_code": "ABORTED", "sql_state": "2D521"},
            {"error_code": "ABORTED", "message": "Detalle: [DELTA_CONCURRENT_APPEND]"},
            {"error_code": "ABORTED", "sql_state": "08006", "message": "[DELTA_CONCURRENT_APPEND]"},
            {"error_code": "ABORTED", "sql_state": "2D521", "message": "[DELTA_CONCURRENT_DELETE_DELETE]"},
        ):
            with self.subTest(error=error):
                self.inserciones.clear()
                self.fallos_insercion = [sentencia("FAILED", error=error)]
                self.assertEqual(self.correr()[0], 1)
                self.assertEqual(len(self.inserciones), 1)

    def test_reintenta_conflicto_con_subclase_documentada(self):
        self.fallos_insercion = [sentencia("FAILED", error={
            "error_code": "ABORTED", "sql_state": "2D521",
            "message": "[DELTA_CONCURRENT_APPEND.PARTITIONED_TABLE_WITHOUT_MERGE_SOURCE] Conflicto.",
        })]
        self.assertEqual(self.correr()[0], 0)
        self.assertEqual(self.inserciones[0], self.inserciones[1])

    def test_confirmacion_multiple_no_oculta_inconsistencia(self):
        for mismo_uuid in (False, True):
            with self.subTest(mismo_uuid=mismo_uuid):
                self.filas.clear()
                def duplicar():
                    solicitud = self.inserciones[-1]
                    self.filas.append(dict(solicitud, estado="PENDIENTE"))
                    self.filas.append(dict(solicitud, estado="PENDIENTE", id_solicitud=(
                        solicitud["id_solicitud"] if mismo_uuid else ID_PREVIO
                    )))
                    return sentencia("SUCCEEDED")
                self.fallos_insercion = [duplicar]
                codigo, salida = self.correr()
                self.assertEqual(codigo, 1)
                self.assertIn("coincidentes múltiples", salida)
                self.assertNotIn("Solicitud registrada", salida)

    def test_confirmacion_truncada_no_se_presenta_como_exito(self):
        self.fallo_confirmacion = respuesta({
            "statement_id": "confirmacion-123", "status": {"state": "SUCCEEDED"},
            "manifest": {"truncated": True}, "result": {"data_array": [[ID_PREVIO, self.ruta, "PENDIENTE"]]},
        })
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("Resultado no confirmado", salida)
        self.assertEqual(len(self.inserciones), 1)

    def test_uuid_coincidente_con_otra_ruta_no_confirma(self):
        def colision():
            solicitud = self.inserciones[-1]
            self.filas.append(dict(solicitud, estado="PENDIENTE", ruta_canonica="ubigeo/Otro.csv"))
            return sentencia("SUCCEEDED")
        self.fallos_insercion = [colision]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("Resultado no confirmado", salida)
        self.assertNotIn("Solicitud registrada", salida)
        self.assertEqual(len(self.inserciones), 1)


if __name__ == "__main__":
    unittest.main()

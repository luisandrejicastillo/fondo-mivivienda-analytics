import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_retiro
import crear_solicitud_eliminacion as generador
import historial_ingesta as historial


SOLICITUD = "00000000-0000-4000-8000-000000000001"
RUN = 9001
VERSIONES = {"bronze": 5, "silver": 51, "gold": 103}


def respuesta_auditoria(estado="COMPLETADA", omitir=(), run=RUN):
    solicitud = {"estado": estado}
    control = {
        "id_ejecucion_job": str(run), "exclusion_activa": True, "version_silver_consumida": 51,
        **{f"version_{capa}": version for capa, version in VERSIONES.items()},
    }
    eventos = [
        {"operacion": operacion, "estado": "OK", "detalle": json.dumps({"versiones": VERSIONES})}
        for operacion in ("SETUP", "EXCLUSION_ACTIVA", "CIERRE_VERIFICADO", "COMPLETADA")
    ]
    eventos.extend(
        {"operacion": capa.upper(), "estado": "OK", "filas": filas, "version_delta": VERSIONES[capa]}
        for capa, filas in (("bronze", 2), ("silver", 0), ("gold", 3))
    )
    return [[json.dumps([solicitud]), json.dumps([control]),
             json.dumps([evento for evento in eventos if evento["operacion"] not in omitir])]]


class ResumenRetiroTests(unittest.TestCase):
    def test_confirma_auditoria_y_distingue_cero_de_un_dato_ausente(self):
        with (patch.object(run_retiro, "ejecutar_sql", return_value=respuesta_auditoria()) as sql,
              redirect_stdout(io.StringIO()) as consola):
            self.assertTrue(run_retiro.mostrar_resumen(RUN, SOLICITUD, "warehouse"))
        sql.assert_called_once_with("warehouse", run_retiro.CONSULTA, {"id": SOLICITUD, "run": str(RUN)})
        self.assertIn("Silver · 0 registros retirados · versión Delta 51", consola.getvalue())
        self.assertIn("Gold · 3 hechos retirados · versión Delta 103", consola.getvalue())
        self.assertIn("conciliación de las tres capas confirmada", consola.getvalue())

    def test_success_tecnico_no_confirma_retiro_sin_evidencia(self):
        run = {
            "state": {"life_cycle_state": "TERMINATED", "result_state": "SUCCESS"},
            "job_parameters": [{"name": "accion", "value": "procesar"},
                               {"name": "id_solicitud", "value": SOLICITUD}],
        }
        with (patch.object(run_retiro, "esperar", return_value=(run, [])),
              patch.object(run_retiro, "ejecutar_sql", return_value=respuesta_auditoria(omitir=("CIERRE_VERIFICADO",))),
              patch.object(run_retiro, "iniciar") as iniciar,
              redirect_stdout(io.StringIO()) as consola):
            self.assertEqual(run_retiro.main(["--run-id", str(RUN)]), 1)
        iniciar.assert_not_called()
        self.assertIn("Estado técnico del Job · SUCCESS", consola.getvalue())
        self.assertIn("conciliación sin confirmar", consola.getvalue())

    def test_cierre_de_otro_run_no_acredita_este_run(self):
        with (patch.object(run_retiro, "ejecutar_sql", return_value=respuesta_auditoria(run=RUN + 1)),
              redirect_stdout(io.StringIO())):
            self.assertFalse(run_retiro.mostrar_resumen(RUN, SOLICITUD, "warehouse"))

    def test_recupera_errores_y_salidas_por_id_de_tarea(self):
        tareas = [
            {"task_key": "gold", "start_time": 2, "run_id": 12, "state": {"result_state": "SUCCESS"}},
            {"task_key": "gold", "start_time": 1, "run_id": 11, "state": {"result_state": "FAILED"}},
            {"task_key": "cerrar", "run_id": 13, "state": {"result_state": "SUCCESS"}},
        ]
        salidas = [{"error": "Fallo de ejemplo"}, {"notebook_output": {"result": "Hechos verificados"}},
                   {"notebook_output": {}}]
        with (patch.object(run_retiro, "ejecutar_cli", side_effect=salidas) as cli,
              redirect_stdout(io.StringIO()) as consola):
            run_retiro.mostrar_tareas(tareas)
        self.assertEqual([c.args for c in cli.call_args_list], [
            ("jobs", "get-run-output", "11"), ("jobs", "get-run-output", "12"), ("jobs", "get-run-output", "13"),
        ])
        self.assertIn("Error: Fallo de ejemplo", consola.getvalue())
        self.assertIn("Hechos verificados", consola.getvalue())
        self.assertIn("Sin resultado devuelto por el notebook", consola.getvalue())

    def test_envio_usa_job_del_bundle_y_no_reintenta_una_respuesta_perdida(self):
        llamadas = []

        def cli(*args):
            llamadas.append(args)
            if args[0] == "bundle":
                return {"resources": {"jobs": {"medallion": {"id": "123"}}}}
            carga = json.loads(Path(args[-1][1:]).read_text(encoding="utf-8"))
            self.assertEqual(carga, {"job_id": 123, "job_parameters": {
                "accion": "procesar", "id_solicitud": SOLICITUD,
            }})
            raise run_retiro.ErrorCLI("Respuesta perdida")

        with patch.object(run_retiro, "ejecutar_cli", side_effect=cli):
            with self.assertRaisesRegex(RuntimeError, "Envío sin confirmar"):
                run_retiro.iniciar(SOLICITUD, "procesar")
        self.assertEqual([c[:2] for c in llamadas], [("bundle", "summary"), ("jobs", "run-now")])


def auditoria_ingesta(bloqueada=False):
    nombre = "VOLUMEN_CREDITOS_PRUEBA.csv"
    detalle_setup = {
        "id_inventario": "lote-actual", "archivos_detectados": [nombre],
        "archivos_clasificados": [{
            "nombre": nombre, "clasificacion": "CREDITOS_SEMICOLON",
            "estado": "RETIRO_LOGICO" if bloqueada else "MODIFICADO",
            "accion": "EXCLUIR" if bloqueada else "SOBRESCRIBIR",
        }],
    }
    operacion = "NO_OP" if bloqueada else "SNAPSHOT_REPLACE"
    filas = [
        ["setup-id", "SETUP_INGESTA", "setup", "INVENTARIO_ARCHIVOS", "OK", "1", None, "ts", detalle_setup],
        ["bronze-id", "INGESTA_SILVER", "bronze", "NO_OP" if bloqueada else "CONSOLIDACION",
         "OK", "76", "5", "ts", {}],
        ["silver-id", "INGESTA_SILVER", "silver", operacion, "OK", "0" if bloqueada else "3", "51", "ts",
         {"snapshots_afectados": [] if bloqueada else [nombre]}],
        ["gold-id", "INGESTA_GOLD", "gold", operacion, "OK", "0" if bloqueada else "3", "51", "ts",
         {"version_gold": 103, "filas_gold": 76, "snapshots_afectados": [] if bloqueada else [nombre]}],
    ]
    if bloqueada:
        filas.append(["bloqueo-id", "RETIRO_SNAPSHOT", "auditoria", "REINGESTA_BLOQUEADA", "BLOQUEADA",
                      None, None, "ts", {"nombre_archivo": nombre, "ruta_canonica": f"creditos_semicolon/{nombre}",
                                         "sha256": "a" * 64, "motivo": "La versión sigue retirada."}])
    return [[*fila[:-1], json.dumps(fila[-1])] for fila in filas]


class ResumenIngestaTests(unittest.TestCase):
    def setUp(self):
        self.run = {"run_id": RUN, "state": {"life_cycle_state": "TERMINATED", "result_state": "SUCCESS"},
                    "job_parameters": [{"name": "accion", "default": "ingesta"}]}
        self.tareas = [
            {"task_key": clave, "run_id": i, "state": {"result_state": "SUCCESS"}}
            for i, clave in enumerate(("setup", "silver", "gold"), 10)
        ]

    def test_a_bloqueada_y_b_publicada_son_ingestas_completas(self):
        for bloqueada in (True, False):
            with (self.subTest(bloqueada=bloqueada),
                  patch.object(run_retiro, "ejecutar_sql", return_value=auditoria_ingesta(bloqueada)) as sql,
                  redirect_stdout(io.StringIO()) as consola):
                self.assertTrue(run_retiro.mostrar_ingesta(self.run, self.tareas, "warehouse"))
                texto = consola.getvalue()
                self.assertIn("1 detectados · 1 clasificados", texto)
                self.assertIn("Pipeline · COMPLETADA", texto)
                self.assertIn("REINGESTA_BLOQUEADA" if bloqueada else "Gold · OK · SNAPSHOT_REPLACE", texto)
                self.assertIn("Delta 103", texto)
                if bloqueada:
                    self.assertIn("a" * 64, texto)
                    self.assertIn("creditos_semicolon/VOLUMEN_CREDITOS_PRUEBA.csv", texto)
                    self.assertIn("Motivo: La versión sigue retirada.", texto)
                sql.assert_called_once_with(
                    "warehouse", run_retiro.CONSULTA_INGESTA, {"run": str(RUN)}, usar_archivo=False,
                )
                self.assertIn("get_json_object(detalle, '$.id_ejecucion_job') = :run", sql.call_args.args[1])

    def test_fallo_de_gold_prevalece_sobre_success_y_muestra_resultado_parcial(self):
        self.tareas[-1]["state"]["result_state"] = "FAILED"
        with (patch.object(run_retiro, "ejecutar_sql", return_value=auditoria_ingesta()[:-1]),
              redirect_stdout(io.StringIO()) as consola):
            self.assertFalse(run_retiro.mostrar_ingesta(self.run, self.tareas, "warehouse"))
        self.assertIn("Bronze · OK · CONSOLIDACION", consola.getvalue())
        self.assertIn("Gold · no verificable", consola.getvalue())
        self.assertIn("Pipeline · FALLIDA", consola.getvalue())

    def test_success_sin_auditoria_se_marca_sin_confirmar(self):
        with (patch.object(run_retiro, "ejecutar_sql", return_value=[]), redirect_stdout(io.StringIO()) as consola):
            self.assertFalse(run_retiro.mostrar_ingesta(self.run, self.tareas, "warehouse"))
        self.assertIn("Auditoría · 0 eventos", consola.getvalue())
        self.assertIn("Reingestas bloqueadas · sin evidencia", consola.getvalue())
        self.assertIn("Pipeline · SIN CONFIRMAR · ejecución exitosa, auditoría no encontrada", consola.getvalue())

    def test_warehouse_indisponible_mantiene_la_salida_de_tareas(self):
        with (patch.object(run_retiro, "esperar", return_value=(self.run, self.tareas)),
              patch.object(run_retiro, "ejecutar_cli", return_value={}),
              patch.object(run_retiro, "ejecutar_sql", side_effect=RuntimeError("Warehouse indisponible")),
              redirect_stdout(io.StringIO()) as consola, redirect_stderr(io.StringIO()) as errores):
            self.assertEqual(run_retiro.main(["--run-id", str(RUN)]), 1)
        self.assertIn("Sin resultado devuelto por el notebook", consola.getvalue())
        self.assertIn("SIN CONFIRMAR", consola.getvalue())
        self.assertIn("Warehouse indisponible", errores.getvalue())

    def test_ingesta_solo_consulta_y_no_puede_lanzar_un_job(self):
        self.tareas = [
            {"task_key": clave, "run_id": i, "state": {"result_state": "SUCCESS"}}
            for i, clave in enumerate(run_retiro.TAREAS, 10)
        ]
        llamadas = []
        warehouse_prueba = "a0123456789bcdef"

        def cli(*args):
            llamadas.append(args)
            if args == ("bundle", "summary", "-t", run_retiro.TARGET):
                return {"resources": {"jobs": {"medallion": {"id": "123"}}}}
            if args[:2] == ("api", "get"):
                ruta = urlsplit(args[2])
                self.assertEqual(ruta.path, "/api/2.2/jobs/runs/list")
                filtros = parse_qs(ruta.query)
                self.assertEqual(filtros["job_id"], ["123"])
                if "page_token" not in filtros:
                    return {"runs": [{"run_id": RUN + 1, "job_parameters": [
                        {"name": "accion", "value": "procesar"},
                    ]}], "next_page_token": "siguiente/+"}
                self.assertEqual(filtros["page_token"], ["siguiente/+"])
                return {"runs": [{"run_id": RUN}]}
            if args == ("jobs", "get-run", str(RUN), "--include-resolved-values"):
                return self.run
            if args == ("jobs", "get-run", str(RUN)):
                return {**self.run, "tasks": self.tareas}
            if args[:2] == ("jobs", "get-run-output"):
                self.assertIn(int(args[2]), {t["run_id"] for t in self.tareas})
                return {"notebook_output": {}}
            if args[:4] == ("api", "post", generador.ENDPOINT_SQL, "--json"):
                carga = json.loads(args[4])
                self.assertEqual(carga["warehouse_id"], warehouse_prueba)
                self.assertTrue(carga["statement"].lstrip().startswith("SELECT "))
                self.assertEqual(carga["parameters"], [{"name": "run", "type": "STRING", "value": str(RUN)}])
                return {"status": {"state": "SUCCEEDED"}, "result": {"data_array": auditoria_ingesta()}}
            self.fail(f"Operación no autorizada en modo consulta: {args[:3]}")

        with (patch.object(run_retiro, "iniciar", side_effect=AssertionError("Envío inesperado")) as iniciar,
              patch.object(run_retiro, "ejecutar_cli", side_effect=cli),
              patch.object(generador, "ejecutar_cli", side_effect=cli),
              patch.object(generador, "TemporaryDirectory", side_effect=AssertionError("Archivo temporal inesperado")),
              redirect_stdout(io.StringIO()) as consola):
            self.assertEqual(run_retiro.main(["--ingesta", "--warehouse-id", warehouse_prueba]), 0)
        iniciar.assert_not_called()
        self.assertEqual([c for c in llamadas if c[:2] == ("jobs", "get-run-output")], [
            ("jobs", "get-run-output", str(i)) for i in range(10, 16)
        ])
        self.assertIn("Run ID 9001", consola.getvalue())
        self.assertIn("COMPLETADA · auditoría recuperada", consola.getvalue())

    def test_sin_ingestas_no_envia_ni_consulta_un_run(self):
        with (patch.object(run_retiro, "ejecutar_cli", side_effect=[
                  {"resources": {"jobs": {"medallion": {"id": "123"}}}}, {"runs": []},
              ]) as cli,
              patch.object(run_retiro, "iniciar") as iniciar,
              patch.object(run_retiro, "esperar") as esperar,
              redirect_stdout(io.StringIO()) as consola):
            self.assertEqual(run_retiro.main(["--ingesta"]), 1)
        self.assertEqual(cli.call_count, 2)
        iniciar.assert_not_called()
        esperar.assert_not_called()
        self.assertIn("SIN EJECUCIONES ANTERIORES DE INGESTA", consola.getvalue())

    def test_envio_interno_rechaza_ingesta_antes_de_llamar_cli(self):
        with patch.object(run_retiro, "ejecutar_cli") as cli:
            with self.assertRaisesRegex(ValueError, "Solo se envían ejecuciones de retiro"):
                run_retiro.iniciar(None, "ingesta")
        cli.assert_not_called()

    def historial_de_prueba(self, incluir_bronze=False, incluir_bloqueo=False):
        job_id = "123"
        columnas = ["job", "operation", "operationMetrics", "version"]

        def commit(version, tarea, operacion="WRITE", run=RUN, job=job_id, metricas=None):
            return [json.dumps({"jobRunId": str(run), "runId": str(tarea), "jobId": job}),
                    operacion, json.dumps(metricas or {}), str(version)]

        commits_audit = [commit(30, 11), commit(31, 12), commit(32, 11, run=RUN + 1),
                         commit(33, 99), commit(34, 12, job="otro")]
        if incluir_bloqueo:
            commits_audit.append(commit(29, 10))
        filas = {
            historial.BITACORA: commits_audit,
            historial.INVENTARIO: [commit(12, 10), commit(13, 99)],
            historial.TABLAS["bronze"][0]: [
                commit(6, 11, "CREATE OR REPLACE TABLE AS SELECT", run=RUN - 1),
                commit(7, 11, "SET TBLPROPERTIES"),
            ],
        }
        if incluir_bronze:
            filas[historial.TABLAS["bronze"][0]].append(commit(
                8, 11, "CREATE OR REPLACE TABLE AS SELECT", metricas={"numOutputRows": "83125"},
            ))
        antiguas = {
            (historial.INVENTARIO, 12): [["lote-antiguo", "prueba.csv", "/incoming/prueba.csv",
                                       "CREDITOS_SEMICOLON", "SIN_CAMBIOS", "NO_HACER_NADA"]],
            (historial.BITACORA, 29): [auditoria_ingesta(bloqueada=True)[-1]],
            (historial.BITACORA, 30): [["silver-antiguo", "INGESTA_SILVER", "silver", "NO_OP", "OK", "0", "71",
                                      "ts", "Snapshots afectados=0; filas staging=0."]],
            (historial.BITACORA, 31): [["gold-antiguo", "INGESTA_GOLD", "gold", "NO_OP", "OK", "0", "71", "ts",
                                      json.dumps({"filas_gold": 76939, "version_gold": 146})]],
        }
        return {**self.run, "job_id": job_id}, columnas, filas, antiguas

    def test_historial_recupera_setup_silver_gold_y_no_infiere_bronze_ni_bloqueos(self):
        run, columnas, filas, antiguas = self.historial_de_prueba()
        consultas = []

        def sql(warehouse, consulta, parametros=None, *, usar_archivo, con_columnas=False):
            self.assertFalse(usar_archivo)
            consultas.append(consulta)
            if consulta == run_retiro.CONSULTA_INGESTA:
                return []
            if consulta.startswith("DESCRIBE HISTORY"):
                tabla = consulta.split()[2]
                self.assertTrue(con_columnas)
                return columnas, filas[tabla]
            tabla = consulta.split(" FROM ")[1].split()[0]
            version = int(consulta.split("VERSION AS OF ")[1].split()[0])
            self.assertIn(f"EXCEPT ALL\nSELECT", consulta)
            self.assertTrue(consulta.endswith(f"VERSION AS OF {version - 1}"))
            return antiguas[tabla, version]

        with (patch.object(run_retiro, "ejecutar_sql", side_effect=sql),
              redirect_stdout(io.StringIO()) as consola):
            self.assertFalse(run_retiro.mostrar_ingesta(run, self.tareas, "warehouse"))
        texto = consola.getvalue()
        self.assertIn("lote-antiguo · Historial Delta del inventario v12", texto)
        self.assertIn("Silver · OK · NO_OP · filas de staging 0 · Delta 71 · Historial Delta de auditoría v30", texto)
        self.assertIn("Gold · OK · NO_OP · hechos totales 76939 · Delta 146 · Historial Delta de auditoría v31", texto)
        self.assertIn("Bronze · no verificable", texto)
        self.assertIn("Reingestas bloqueadas · sin evidencia", texto)
        self.assertIn("Auditoría · 2 eventos", texto)
        self.assertIn("SIN CONFIRMAR · ejecución exitosa, auditoría parcial", texto)
        self.assertFalse(any("VERSION AS OF 32" in q or "VERSION AS OF 13" in q for q in consultas))

    def test_historico_recupera_commit_bronze_y_no_duplica_bloqueo_explicito(self):
        run, columnas, filas, antiguas = self.historial_de_prueba(incluir_bronze=True, incluir_bloqueo=True)

        for directo in (False, True):
            def sql(_, consulta, parametros=None, **kwargs):
                if consulta == run_retiro.CONSULTA_INGESTA:
                    return antiguas[historial.BITACORA, 29] if directo else []
                if consulta.startswith("DESCRIBE HISTORY"):
                    return columnas, filas[consulta.split()[2]]
                tabla = consulta.split(" FROM ")[1].split()[0]
                version = int(consulta.split("VERSION AS OF ")[1].split()[0])
                return antiguas[tabla, version]

            with (self.subTest(directo=directo), patch.object(run_retiro, "ejecutar_sql", side_effect=sql),
                  redirect_stdout(io.StringIO()) as consola):
                self.assertTrue(run_retiro.mostrar_ingesta(run, self.tareas, "warehouse"))
            texto = consola.getvalue()
            self.assertIn("Bronze · COMMIT_VERIFICADO · CREATE OR REPLACE TABLE AS SELECT", texto)
            self.assertIn("83125 · Delta 8 · Historial Delta de Bronze v8", texto)
            self.assertIn("Reingestas bloqueadas · 1 confirmadas · total sin confirmar", texto)
            self.assertIn("Auditoría · 3 eventos", texto)
            origen = "Auditoría directa" if directo else "Historial Delta de auditoría v29"
            self.assertIn(f"bloqueo-id · {origen}", texto)

    def test_historial_con_lectura_no_disponible_conserva_evidencia_directa(self):
        directa = auditoria_ingesta()[:1]
        with (patch.object(run_retiro, "ejecutar_sql", side_effect=[
                  directa, RuntimeError("historial expirado"), RuntimeError("acceso denegado"),
                  RuntimeError("acceso denegado"), RuntimeError("acceso denegado"),
              ]), redirect_stdout(io.StringIO()) as consola):
            self.assertFalse(run_retiro.mostrar_ingesta(self.run, self.tareas, "warehouse"))
        self.assertIn("inventario lote-actual · Auditoría directa", consola.getvalue())
        self.assertIn("Evidencia histórica no disponible", consola.getvalue())
        self.assertIn("Bronze · no verificable", consola.getvalue())

    def test_ejecutar_sql_entrega_nombres_de_columnas_solo_si_se_solicitan(self):
        resultado = {"status": {"state": "SUCCEEDED"},
                     "manifest": {"schema": {"columns": [{"name": "version"}, {"name": "job"}]}},
                     "result": {"data_array": [["31", "{}"]]}}
        with patch.object(generador, "ejecutar_cli", return_value=resultado):
            self.assertEqual(generador.ejecutar_sql(
                "warehouse", "DESCRIBE HISTORY tabla", usar_archivo=False, con_columnas=True,
            ), (["version", "job"], [["31", "{}"]]))
            self.assertEqual(generador.ejecutar_sql(
                "warehouse", "DESCRIBE HISTORY tabla", usar_archivo=False,
            ), [["31", "{}"]])

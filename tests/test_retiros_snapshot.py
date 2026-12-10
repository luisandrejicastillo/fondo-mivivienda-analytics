import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))
import retiros_snapshot as retiros


class Fila(dict):
    def asDict(self):
        return dict(self)


class RetirosSnapshotTests(unittest.TestCase):
    solicitud = "df830c74-d922-48b6-b017-eaf5e3830351"
    nombre = "Créditos d'Oro.csv"
    ruta = f"creditos_comma/{nombre}"
    otro = "Otros.csv"

    def registro(self):
        return {
            "id_solicitud": self.solicitud, "nombre_archivo": self.nombre,
            "ruta_canonica": self.ruta, "sha256": "a" * 64, "id_ejecucion_job": "123",
            "exclusion_activa": True, "estado": "EN_PROCESO",
            "intento": "intento", "version_bronze": None,
            "version_silver": None, "version_gold": None,
            "version_silver_consumida": None,
            "plan": json.dumps({
                capa: {"version": 5, "filas": {self.nombre: 3, self.otro: 7}}
                for capa in ("bronze", "silver", "gold")
            }),
        }

    def test_ruta_exacta_de_creditos(self):
        self.assertEqual(retiros.validar_ruta(self.nombre, self.ruta), "CREDITOS_COMMA")
        for ruta in (f"ubigeo/{self.nombre}", "../Otro.csv", f"creditos_comma/extra/{self.nombre}",
                     f"/Volumes/{self.ruta}", "creditos_comma/Otro.csv"):
            with self.subTest(ruta=ruta), self.assertRaises(ValueError):
                retiros.validar_ruta(self.nombre, ruta)
        with self.assertRaises(ValueError):
            retiros.uuid_solicitud(self.solicitud.upper())

    def test_hash_de_bytes_originales(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / self.nombre
            datos = b"\xef\xbb\xbfPLAZOS\r\n240.0\r\n"
            ruta.write_bytes(datos)
            self.assertEqual(retiros.metadatos_archivo(ruta), {
                "sha256": hashlib.sha256(datos).hexdigest(), "size_bytes": len(datos),
            })
            self.assertEqual(ruta.read_bytes(), datos)

    def inventario_archivo(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        volumen = Path(temporal.name)
        (volumen / "_actualizaciones_setup").mkdir()
        canonico = volumen / self.ruta
        canonico.parent.mkdir()
        csv = b"PLAZOS\r\n240.0\r\n"
        canonico.write_bytes(csv)
        datos = {"sha256": hashlib.sha256(csv).hexdigest(), "size_bytes": len(csv)}
        evidencia = {
            "id_ejecucion": "validacion", "ts_evento": datetime(2026, 11, 24, 10),
            "ruta_lab": str(canonico), "clasificacion": "CREDITOS_COMMA",
            "estado_detectado": "SIN_CAMBIOS", "accion": "NO_HACER_NADA",
            "size_origen_bytes": len(csv), "size_lab_bytes": len(csv),
            "sha256_origen": datos["sha256"], "sha256_lab": datos["sha256"],
        }
        ausencia = {
            **evidencia, "id_ejecucion": "ausencia", "ts_evento": datetime(2026, 11, 25, 10),
            "clasificacion": "DESCONOCIDA", "estado_detectado": "ELIMINADO_ORIGEN", "accion": "REPORTAR",
            "size_origen_bytes": None, "size_lab_bytes": None, "sha256_origen": None, "sha256_lab": None,
        }
        spark = Mock()
        spark.sql.return_value.take.return_value = [Fila(ausencia)]
        parche_volumen = patch.object(retiros, "VOLUME", str(volumen))
        parche_volumen.start()
        self.addCleanup(parche_volumen.stop)
        return spark, canonico, datos, evidencia, ausencia

    def test_ausencia_usa_ultima_evidencia_de_la_misma_ruta(self):
        spark, _, datos, evidencia, ausencia = self.inventario_archivo()
        reporte_anterior = {
            **ausencia, "id_ejecucion": "ausencia_anterior", "ts_evento": datetime(2026, 11, 24, 12),
        }
        spark.sql.return_value.collect.return_value = [Fila(reporte_anterior), Fila(evidencia)]
        self.assertEqual(retiros.observar_archivo(spark, self.registro()), {
            **datos, "id_inventario": "validacion", "id_inventario_ausencia": "ausencia",
        })
        self.assertEqual(spark.sql.call_args.kwargs["args"], {
            "nombre": self.nombre, "lote_actual": "ausencia",
        })

    def test_ausencia_sin_evidencia_bloquea_antes_de_insertar_control(self):
        spark, _, _, _, _ = self.inventario_archivo()
        spark.sql.return_value.collect.return_value = []
        solicitud = {**self.registro(), "estado": "PENDIENTE", "motivo": "Prueba controlada"}
        with patch.object(retiros, "consultar", return_value=solicitud):
            with self.assertRaisesRegex(RuntimeError, "No hay evidencia previa"):
                retiros.aprobar(spark, self.solicitud)
        self.assertEqual(spark.sql.call_count, 2)
        self.assertTrue(all("INSERT" not in c.args[0] for c in spark.sql.call_args_list))

    def test_ausencia_no_salta_incidencia_ruta_distinta_ni_orden_ambiguo(self):
        spark, _, _, evidencia, ausencia = self.inventario_archivo()
        posterior = {**ausencia, "id_ejecucion": "posterior", "ts_evento": datetime(2026, 11, 24, 12)}
        casos = (
            ({**posterior, "estado_detectado": "ERROR_HASH"}, "ERROR_HASH.*posterior"),
            ({**posterior, "ruta_lab": "/otra/ruta.csv"}, "ruta canónica distinta"),
            ({**posterior, "ts_evento": evidencia["ts_evento"]}, "orden del historial"),
        )
        for evento, mensaje in casos:
            with self.subTest(mensaje=mensaje):
                spark.sql.return_value.collect.return_value = [Fila(evento), Fila(evidencia)]
                with self.assertRaisesRegex(RuntimeError, mensaje):
                    retiros.observar_archivo(spark, self.registro())

    def test_ausencia_bloquea_si_cambian_tamano_hash_o_clasificacion(self):
        spark, canonico, _, evidencia, _ = self.inventario_archivo()
        spark.sql.return_value.collect.return_value = [Fila(evidencia)]
        original = canonico.read_bytes()
        for contenido, mensaje in ((original + b" ", "tamaño actual"), (original.replace(b"240", b"180"), "SHA-256 actual")):
            with self.subTest(mensaje=mensaje):
                canonico.write_bytes(contenido)
                with self.assertRaisesRegex(RuntimeError, mensaje):
                    retiros.observar_archivo(spark, self.registro())
        canonico.write_bytes(original)
        spark.sql.return_value.collect.return_value = [Fila({**evidencia, "clasificacion": "CREDITOS_SEMICOLON"})]
        with self.assertRaisesRegex(RuntimeError, "clasificación"):
            retiros.observar_archivo(spark, self.registro())

    def test_otros_estados_conservan_la_regla_del_ultimo_lote(self):
        spark, _, datos, evidencia, _ = self.inventario_archivo()
        spark.sql.return_value.take.return_value = [Fila(evidencia)]
        self.assertEqual(retiros.observar_archivo(spark, self.registro()), {
            **datos, "id_inventario": "validacion",
        })
        spark.sql.return_value.take.return_value = [Fila({**evidencia, "estado_detectado": "ERROR_HASH"})]
        with self.assertRaisesRegex(RuntimeError, "inventario validado de SETUP"):
            retiros.observar_archivo(spark, self.registro())
        spark.sql.return_value.collect.assert_not_called()

    def test_aprobacion_por_ausencia_registra_ambos_lotes(self):
        spark, _, datos, evidencia, _ = self.inventario_archivo()
        spark.sql.return_value.collect.return_value = [Fila(evidencia)]
        spark.sql.return_value.first.return_value = {"actor": "operador"}
        solicitud = {**self.registro(), "estado": "PENDIENTE", "motivo": "Prueba controlada"}
        aprobacion = {**solicitud, **datos, "id_inventario": "validacion", "aprobador": "operador"}
        with (patch.object(retiros, "consultar", side_effect=[solicitud, aprobacion]),
              patch.object(retiros, "validar_linaje_crudo")):
            retiros.aprobar(spark, self.solicitud)
        control = next(c for c in spark.sql.call_args_list if f"INSERT INTO {retiros.CONTROL}" in c.args[0])
        self.assertEqual(control.kwargs["args"]["lote"], "validacion")
        auditoria = next(c for c in spark.sql.call_args_list if f"INSERT INTO {retiros.AUDITORIA}" in c.args[0])
        detalle = json.loads(auditoria.kwargs["args"]["detalle"])
        self.assertEqual(detalle["id_inventario"], "validacion")
        self.assertEqual(detalle["id_inventario_ausencia"], "ausencia")

    def test_exclusion_persistente_y_concurrencia(self):
        spark = Mock()
        r = self.registro()
        spark.sql.return_value.collect.return_value = [Fila(r)]
        with self.assertRaisesRegex(RuntimeError, "sin conciliar"):
            retiros.cargar_exclusiones(spark, retiros.CATALOGO)
        with self.assertRaisesRegex(RuntimeError, "reclamado"):
            retiros.cargar_exclusiones(spark, retiros.CATALOGO, self.solicitud, "999")
        excluidos, activo = retiros.cargar_exclusiones(spark, retiros.CATALOGO, self.solicitud, "123")
        self.assertEqual(activo, excluidos[retiros.identidad_retiro(r)])
        r["estado"] = "COMPLETADA"
        spark.sql.return_value.collect.return_value = [Fila(r)]
        excluidos, activo = retiros.cargar_exclusiones(spark, retiros.CATALOGO)
        self.assertIn(retiros.identidad_retiro(r), excluidos)
        self.assertIsNone(activo)

    def test_exclusion_duplicada_bloquea(self):
        spark = Mock()
        r = self.registro()
        spark.sql.return_value.collect.return_value = [Fila(r), Fila(r)]
        with self.assertRaisesRegex(RuntimeError, "duplicada"):
            retiros.cargar_exclusiones(spark, retiros.CATALOGO)

    def test_dos_versiones_retiradas_conservan_ambas_exclusiones(self):
        spark = Mock()
        a = {**self.registro(), "estado": "COMPLETADA"}
        b = {**a, "sha256": "b" * 64, "id_solicitud": self.otro}
        spark.sql.return_value.collect.return_value = [Fila(a), Fila(b)]
        excluidos, _ = retiros.cargar_exclusiones(spark, retiros.CATALOGO)
        self.assertEqual(len(excluidos), 2)
        self.assertEqual(retiros.exclusion_para(excluidos, a["ruta_canonica"], a["sha256"]), a)
        self.assertEqual(retiros.exclusion_para(excluidos, b["ruta_canonica"], b["sha256"]), b)
        self.assertIsNone(retiros.exclusion_para(excluidos, b["ruta_canonica"], "c" * 64))

    def test_silver_gold_exigen_identidad_y_admiten_b_con_a_retirada(self):
        a = self.registro()
        excluidos = {retiros.identidad_retiro(a): a}
        b = {"ruta_canonica": self.ruta, "sha256": "b" * 64, "filas": 3}
        self.assertEqual(retiros.identidades_publicadas(excluidos, {self.nombre: b}, {self.nombre: 3}), {
            self.nombre: {"ruta_canonica": self.ruta, "sha256": b["sha256"]},
        })
        with self.assertRaisesRegex(RuntimeError, "versión retirada"):
            retiros.identidades_publicadas(excluidos, {self.nombre: {**b, "sha256": a["sha256"]}}, {self.nombre: 3})
        with self.assertRaisesRegex(RuntimeError, "No se puede acreditar"):
            retiros.identidades_publicadas(excluidos, {self.nombre: b}, {self.nombre: 4})
        with self.assertRaisesRegex(RuntimeError, "No se puede acreditar"):
            retiros.identidades_publicadas(excluidos, {self.nombre: {"sha256": b["sha256"], "filas": 3}}, {self.nombre: 3})

    def test_plan_de_a_no_puede_ejecutarse_como_retiro_de_b(self):
        a = self.registro()
        plan = {**json.loads(a["plan"]), "identidad": {"ruta_canonica": self.ruta, "sha256": a["sha256"]}}
        b = {**a, "sha256": "b" * 64, "plan": json.dumps(plan)}
        spark = Mock()
        with self.assertRaisesRegex(RuntimeError, "misma versión"):
            retiros.confirmar_baja(spark, b, "gold", retiros.GOLD)
        spark.sql.assert_not_called()

    def test_evidencia_gold_vincula_huella_y_version_delta(self):
        spark = Mock()
        r = self.registro()
        plan = {"silver": {"version": 10}, "gold": {"version": 14}}
        detalle = {"version_gold": 14, "versiones_snapshots": {
            self.nombre: {"ruta_canonica": self.ruta, "sha256": r["sha256"]},
        }}
        spark.sql.return_value.collect.return_value = [{"detalle": json.dumps(detalle)}]
        retiros.exigir_version_gold(spark, r, plan)
        self.assertEqual(spark.sql.call_args.kwargs["args"], {"silver": 10})
        with self.assertRaisesRegex(RuntimeError, "Gold no acredita"):
            retiros.exigir_version_gold(spark, {**r, "sha256": "b" * 64}, plan)
        with self.assertRaisesRegex(RuntimeError, "Gold no acredita"):
            retiros.exigir_version_gold(spark, r, {**plan, "gold": {"version": 15}})

    def test_recuperacion_gold_acepta_commit_propio_solo_para_el_mismo_cdf(self):
        spark = Mock()
        spark.sql.return_value.collect.return_value = []
        r = self.registro()
        plan = {"silver": {"version": 10}, "gold": {"version": 14}}
        metadata = {"notebook": "INGESTA_GOLD", "version_silver": 11, "versiones_snapshots": {
            self.nombre: {"ruta_canonica": self.ruta, "sha256": r["sha256"]},
        }}
        with patch.object(retiros, "historial") as historial:
            historial.return_value.where.return_value.first.return_value = {
                "operation": "WRITE", "userMetadata": json.dumps(metadata),
            }
            retiros.exigir_version_gold(spark, r, plan, version_reintento=11)
            historial.return_value.where.assert_called_with("version = 14")
            with self.assertRaisesRegex(RuntimeError, "Gold no acredita"):
                retiros.exigir_version_gold(spark, r, plan, version_reintento=12)
            with self.assertRaisesRegex(RuntimeError, "Gold no acredita"):
                retiros.exigir_version_gold(spark, r, plan)

    def test_audita_cada_intento_con_ruta_huella_fecha_y_lote(self):
        spark = Mock()
        spark.sql.return_value.first.return_value = {"actor": "operador"}
        r = self.registro()
        fecha = datetime(2026, 11, 25, 10)
        retiros.auditar_reingesta(spark, r, "lote-1", "corrida-1", "/incoming/prueba.csv", fecha)
        primero = spark.sql.call_args.kwargs["args"]
        retiros.auditar_reingesta(spark, r, "lote-1", "corrida-1", "/incoming/prueba.csv", fecha)
        self.assertEqual(primero["evento"], spark.sql.call_args.kwargs["args"]["evento"])
        retiros.auditar_reingesta(spark, r, "lote-2", "corrida-2", "/incoming/prueba.csv", fecha)
        self.assertNotEqual(primero["evento"], spark.sql.call_args.kwargs["args"]["evento"])
        detalle = json.loads(primero["detalle"])
        self.assertEqual(primero["fase"], "REINGESTA_BLOQUEADA")
        self.assertEqual(detalle["nombre_archivo"], self.nombre)
        self.assertEqual(detalle["ruta_canonica"], self.ruta)
        self.assertEqual(detalle["sha256"], r["sha256"])
        self.assertEqual(detalle["fecha_deteccion"], fecha.isoformat())
        self.assertTrue(detalle["motivo"])

    def test_auditoria_ingesta_guarda_run_id_y_conserva_el_id_de_etapa(self):
        spark = Mock()
        inicio = datetime(2026, 11, 25, 10)
        retiros.auditar_ingesta(
            spark, retiros.AUDITORIA, run_id="123", id_etapa="etapa", notebook="INGESTA_SILVER",
            capa="bronze", tabla="creditos_hipotecarios_raw", operacion="NO_OP", estado="OK",
            filas=0, version=5, inicio=inicio, detalle={"id_inventario": "lote-previo"},
        )
        args = spark.sql.call_args.kwargs["args"]
        self.assertEqual(args["id"], "etapa")
        self.assertEqual(args["filas"], 0)
        self.assertEqual(args["version"], 5)
        self.assertEqual(args["inicio"], inicio)
        self.assertEqual(json.loads(args["detalle"]), {"id_ejecucion_job": "123", "id_inventario": "lote-previo"})

    def test_hash_cambiado_no_activa_exclusion(self):
        spark = Mock()
        r = {**self.registro(), "exclusion_activa": False, "sha256": "a" * 64, "size_bytes": 10}
        spark.sql.return_value.take.return_value = []
        with (patch.object(retiros, "consultar", side_effect=[{**r, "estado": "PENDIENTE"}, r, r]),
              patch.object(retiros.uuid, "uuid4", return_value="intento"),
              patch.object(retiros, "observar_archivo", return_value={"sha256": "b" * 64, "size_bytes": 10}),
              patch.object(retiros, "auditar") as auditoria,
              patch.object(retiros, "transicion") as transicion):
            with self.assertRaisesRegex(RuntimeError, "Cambió"):
                retiros.preparar(spark, self.solicitud, "123")
        self.assertEqual([c.args[3] for c in transicion.call_args_list], ["EN_PROCESO", "ERROR"])
        self.assertEqual(auditoria.call_args.kwargs["estado"], "ERROR")
        self.assertFalse(any("exclusion_activa = true" in c.args[0] for c in spark.sql.call_args_list))

    def test_baja_es_acotada_y_no_se_repite_si_ya_se_aplico(self):
        spark = Mock()
        r = self.registro()
        cambios = spark.read.option.return_value.option.return_value.option.return_value.table.return_value
        cambios.selectExpr.return_value.groupBy.return_value.count.return_value.collect.return_value = [
            {"archivo": self.nombre, "_change_type": "delete", "count": 3},
        ]
        with (patch.object(retiros, "version_actual", side_effect=[5, 6, 6]),
              patch.object(retiros, "conteos", return_value={self.otro: 7}),
              patch.object(retiros, "historial") as historial):
            historial.return_value.where.return_value.first.return_value = {"operation": "DELETE"}
            for _ in range(2):
                self.assertEqual(retiros.confirmar_baja(spark, r, "silver", retiros.SILVER), (6, 5, 3))
        spark.sql.assert_called_once_with(
            f"DELETE FROM {retiros.SILVER} WHERE {retiros.NOMBRE_SNAPSHOT} = :nombre",
            args={"nombre": self.nombre},
        )

    def test_no_acredita_cdf_ajeno(self):
        spark = Mock()
        cambios = spark.read.option.return_value.option.return_value.option.return_value.table.return_value
        cambios.selectExpr.return_value.groupBy.return_value.count.return_value.collect.return_value = [
            {"archivo": self.otro, "_change_type": "delete", "count": 3},
        ]
        with (patch.object(retiros, "version_actual", return_value=6),
              patch.object(retiros, "conteos", return_value={self.otro: 7}),
              patch.object(retiros, "historial") as historial,
              patch.object(retiros, "auditar") as auditoria):
            historial.return_value.where.return_value.first.return_value = {"operation": "DELETE"}
            with self.assertRaisesRegex(RuntimeError, "CDF"):
                retiros.aplicar_baja(spark, self.registro(), "silver", retiros.SILVER)
        auditoria.assert_not_called()
        spark.sql.assert_not_called()

    def test_detecta_snapshot_ajeno_o_version_externa(self):
        spark = Mock()
        r = self.registro()
        with patch.object(retiros, "version_actual", return_value=7):
            with self.assertRaisesRegex(RuntimeError, "versión externa"):
                retiros.confirmar_baja(spark, r, "bronze", retiros.BRONZE)
        with (patch.object(retiros, "version_actual", return_value=6),
              patch.object(retiros, "conteos", return_value={self.otro: 6})):
            with self.assertRaisesRegex(RuntimeError, "recuento"):
                retiros.confirmar_baja(spark, r, "bronze", retiros.BRONZE)
        spark.sql.assert_not_called()

    def test_gold_sin_marcador_confirmado_no_emite_recibo(self):
        spark = Mock()
        with (patch.object(retiros, "verificar_gold"),
              patch.object(retiros, "marca_gold", return_value=5),
              patch.object(retiros, "auditar") as auditoria):
            with self.assertRaisesRegex(RuntimeError, "consumo"):
                retiros.acreditar_gold(spark, self.registro(), 6, "gold")
        auditoria.assert_not_called()
        spark.sql.assert_not_called()

    def test_cierre_incompleto_conserva_estado_y_exclusion(self):
        spark = Mock()
        r = self.registro()
        with (patch.object(retiros, "consultar", return_value=r),
              patch.object(retiros, "auditar") as auditoria,
              patch.object(retiros, "transicion") as transicion):
            with self.assertRaisesRegex(RuntimeError, "sin conciliar"):
                retiros.cerrar(spark, self.solicitud, "123")
        self.assertEqual(auditoria.call_args.kwargs["estado"], "ERROR")
        transicion.assert_not_called()

    def test_retiro_confirmado_conserva_evidencia_y_firma_restantes(self):
        commit = {"version": 6, "operation": "DELETE", "userMetadata": None}
        evidencia = {"evidencia_snapshots": {self.otro: {"sha256": "a" * 64}}}
        plan = {"bronze": {"firma_restante": "firma", "filas": {self.nombre: 3}},
                "silver": {"filas": {self.nombre: 3}}, "evidencia_silver": evidencia}
        r = {**self.registro(), "version_bronze": 6, "version_silver": 6, "plan": json.dumps(plan)}
        exclusiones = {self.nombre: r}
        self.assertEqual(retiros.evidencia_del_historial([commit], retiros.bajas_con_evidencia(exclusiones)), evidencia)
        self.assertEqual(retiros.firma_publicada_bronze(commit, exclusiones), "firma")
        self.assertIsNone(retiros.evidencia_del_historial([{**commit, "version": 7}], retiros.bajas_con_evidencia(exclusiones)))

    def test_contrato_local_de_notebooks(self):
        for nombre in ("00_SETUP", "01_INGESTA_SILVER", "02_INGESTA_GOLD", "03_CONTROL_RETIROS"):
            with self.subTest(nombre=nombre):
                celdas = json.loads((ROOT / "notebooks" / f"{nombre}.ipynb").read_bytes())["cells"]
                for indice, celda in enumerate(celdas):
                    codigo = "".join(celda["source"])
                    if celda["cell_type"] == "code" and not codigo.startswith("%"):
                        compile(codigo, f"{nombre}:{indice}", "exec")

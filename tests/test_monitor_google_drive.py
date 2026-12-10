import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "notebooks"), str(ROOT / "scripts")]
import sincronizar_drive as monitor


NOMBRE = "Data_NCMV_2018.csv"
RUTA = f"creditos_comma/{NOMBRE}"
ORIGEN = f"CREDITOS_HISTORICOS/{NOMBRE}"
ORIGINAL = (ROOT / "tests" / "fixtures" / "drive_sintetico" / NOMBRE).read_bytes()
CAMBIO = ORIGINAL.replace(b"12345.67", b"12346.67", 1)
HASH_A = hashlib.sha256(ORIGINAL).hexdigest()
HASH_B = hashlib.sha256(CAMBIO).hexdigest()
URLS = {
    carpeta: f"https://drive.google.com/drive/folders/{carpeta}"
    for carpeta in ("FONDO_MIVIVIENDA_DATA", "CREDITOS_HISTORICOS", "CATALOGOS")
}
LOTE = "a" * 32


def meta(contenido, version="1"):
    return SimpleNamespace(id_drive="id", version=version, bytes=len(contenido), nombre=NOMBRE)


def evento(enum):
    return SimpleNamespace(value=enum)


class PublicacionDriveTests(unittest.TestCase):
    def setUp(self):
        self.spark = Mock()
        self.creditos = {NOMBRE: {"sha256": HASH_A, "filas": 3, "promociones": []}}
        self.registro = {
            "nombre_archivo": NOMBRE, "clasificacion": "CREDITOS_COMMA",
            "ruta_lab": f"dbfs:{monitor.retiros.VOLUME}/{RUTA}", "sha256_lab": HASH_A,
        }
        self.spark.sql.return_value.collect.return_value = [self.registro]
        self.bronze = {"operation": "WRITE", "userMetadata": json.dumps({
            "firma_inventario_creditos": monitor.retiros.firma_creditos([self.registro]),
        })}
        self.addCleanup(patch.stopall)
        patch.object(monitor.retiros, "version_actual", return_value=71).start()
        patch.object(monitor.retiros, "marca_gold", return_value=71).start()
        patch.object(monitor.retiros, "ultimo_commit_bronze", side_effect=lambda _: self.bronze).start()
        patch.object(monitor.retiros, "historial", side_effect=self.historial).start()

    def historial(self, spark, tabla):
        df = Mock()
        if tabla == monitor.retiros.SILVER:
            df.orderBy.return_value.collect.return_value = [{
                "operation": "WRITE", "userMetadata": json.dumps({
                    "notebook": "INGESTA_SILVER", "version_evidencia_snapshots": 1,
                    "evidencia_snapshots": self.creditos, "sha256_maestro_inei": HASH_B,
                }),
            }]
        elif tabla == monitor.UBIGEO:
            df.where.return_value.orderBy.return_value.first.return_value = {
                "userMetadata": json.dumps({"sha256_maestro_inei": HASH_B}),
            }
        else:
            self.fail(f"Tabla inesperada: {tabla}")
        return df

    def test_silver_historico_recupera_ruta_con_nombre_sha_y_firma(self):
        self.assertEqual(monitor.publicados(self.spark, {}), {RUTA: HASH_A, monitor.RUTA_INEI: HASH_B})
        self.spark.sql.assert_called_once()
        self.assertNotIn("ruta_canonica", self.creditos[NOMBRE])

    def test_silver_con_ruta_explicita_no_consulta_inventario(self):
        self.creditos[NOMBRE]["ruta_canonica"] = RUTA
        self.assertEqual(monitor.publicados(self.spark, {})[RUTA], HASH_A)
        self.spark.sql.assert_not_called()

    def test_silver_historico_no_acepta_otra_huella_ni_rutas_ambiguas(self):
        filas = self.spark.sql.return_value.collect
        filas.return_value = [dict(self.registro, sha256_lab=HASH_B)]
        with self.assertRaisesRegex(RuntimeError, "no acredita una ruta única"):
            monitor.publicados(self.spark, {})
        filas.return_value = [self.registro, dict(
            self.registro, clasificacion="CREDITOS_SEMICOLON",
            ruta_lab=self.registro["ruta_lab"].replace("creditos_comma", "creditos_semicolon"),
        )]
        with self.assertRaisesRegex(RuntimeError, "no acredita una ruta única"):
            monitor.publicados(self.spark, {})

    def test_ruta_recuperada_aun_exige_firma_bronze(self):
        self.bronze["userMetadata"] = json.dumps({"firma_inventario_creditos": HASH_B})
        with self.assertRaisesRegex(RuntimeError, "firma de Bronze"):
            monitor.publicados(self.spark, {})


class MonitorDriveTests(unittest.TestCase):
    def setUp(self):
        self.spark = Mock()
        self.cliente = Mock()
        self.memoria = []
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.volumen = Path(self.temporal.name)
        (self.volumen / "incoming").mkdir()
        (self.volumen / "creditos_comma").mkdir()
        self.cliente.files.create_directory.side_effect = lambda ruta: Path(ruta).mkdir(parents=True, exist_ok=True)
        self.cliente.files.upload.side_effect = self.subir
        self.cliente.files.download.side_effect = lambda ruta: SimpleNamespace(contents=Path(ruta).open("rb"))
        self.cliente.jobs.run_now.return_value.run_id = 44
        self.descargar = Mock(return_value=ORIGINAL)
        self.listar = Mock(return_value=({c: c for c in URLS}, {ORIGEN: meta(ORIGINAL)}))
        self.excluidos, self.vigentes = {}, {}
        self.addCleanup(patch.stopall)
        patch.object(monitor, "VOLUME", self.volumen).start()
        patch.object(monitor, "ultimo", self.ultimo).start()
        patch.object(monitor, "registrar", self.registrar).start()
        patch.object(monitor, "listar", self.listar).start()
        patch.object(monitor, "publicados", side_effect=lambda *_: self.vigentes).start()
        patch.object(monitor.retiros, "cargar_exclusiones", side_effect=lambda *_: (self.excluidos, None)).start()
        patch.object(monitor.drive, "descargar_csv", self.descargar).start()

    def subir(self, ruta, datos, *, overwrite):
        with Path(ruta).open("wb" if overwrite else "xb") as f:
            f.write(datos.read())

    def ultimo(self, spark, operaciones, lote=None):
        return next(((tipo, registro) for tipo, registro in reversed(self.memoria)
                     if tipo in operaciones and (not lote or registro.get("lote") == lote)), (None, {}))

    def registrar(self, spark, run_id, operacion, detalle):
        self.memoria.append((operacion, detalle))

    def sondeo(self, simular=False):
        return monitor.monitorizar(self.spark, self.cliente, 33, "20", URLS, simular=simular)

    def preparar(self, lote):
        return monitor.preparar_lote(self.spark, self.cliente.files, lote, "44")

    def test_nuevo_crea_lote_y_envia_una_sola_solicitud(self):
        resultado = self.sondeo()
        lote = resultado["lote"]
        self.assertEqual(resultado["estado"], "ENVIADO")
        self.assertEqual(monitor.objeto(HASH_A).read_bytes(), ORIGINAL)
        self.assertEqual(self.ultimo(None, ("SONDEO",))[1]["decisiones"][0]["estado"], "NUEVO")
        self.assertFalse((self.volumen / "incoming" / NOMBRE).exists())
        self.cliente.jobs.run_now.assert_called_once_with(
            33, idempotency_token=lote, job_parameters={"accion": "ingesta", "id_solicitud": "", "lote_drive": lote},
        )
        self.cliente.jobs.get_run.return_value.state = SimpleNamespace(
            life_cycle_state=evento("RUNNING"), result_state=None,
        )
        self.assertEqual(self.sondeo()["estado"], "EN_CURSO")
        self.cliente.jobs.run_now.assert_called_once()
        self.listar.assert_called_once()

    def test_simular_y_sondeo_estable_sin_descarga_ni_job(self):
        self.vigentes[RUTA] = HASH_A
        self.assertEqual(self.sondeo(simular=True)["decisiones"][0]["accion"], "NO_HACER_NADA")
        self.assertEqual(self.memoria, [])
        self.cliente.files.upload.assert_not_called()
        self.sondeo()
        self.descargar.reset_mock()
        self.assertEqual(self.sondeo()["decisiones"][0]["estado"], "SIN_CAMBIOS")
        self.descargar.assert_not_called()
        self.cliente.jobs.run_now.assert_not_called()

    def test_revision_distinta_con_misma_huella_no_reprocesa(self):
        self.vigentes[RUTA] = HASH_A
        self.sondeo()
        self.descargar.reset_mock()
        self.listar.return_value[1][ORIGEN] = meta(ORIGINAL, "2")
        self.assertEqual(self.sondeo()["decisiones"][0]["accion"], "NO_HACER_NADA")
        self.descargar.assert_called_once()
        self.cliente.jobs.run_now.assert_not_called()

    def test_ausencia_audita_sin_borrar(self):
        self.vigentes[RUTA] = HASH_A
        self.sondeo()
        incoming = self.volumen / "incoming" / NOMBRE
        incoming.write_bytes(ORIGINAL)
        self.listar.return_value[1].clear()
        self.assertEqual(self.sondeo()["decisiones"][0]["estado"], "AUSENTE_EN_DRIVE")
        self.assertEqual(incoming.read_bytes(), ORIGINAL)
        self.cliente.jobs.run_now.assert_not_called()

    def test_version_retirada_omitida_y_version_nueva_permitida(self):
        self.excluidos[RUTA, HASH_A] = {"id_solicitud": "solicitud-a"}
        bloqueada = self.sondeo()["decisiones"][0]
        self.assertEqual((bloqueada["accion"], bloqueada["id_solicitud"]), ("REINGESTA_BLOQUEADA", "solicitud-a"))
        self.cliente.jobs.run_now.assert_not_called()
        self.listar.return_value[1][ORIGEN] = meta(CAMBIO, "2")
        self.descargar.return_value = CAMBIO
        self.assertEqual(self.sondeo()["estado"], "ENVIADO")
        self.assertEqual(self.ultimo(None, ("SONDEO",))[1]["decisiones"][0]["estado"], "MODIFICADO")

    def test_respuesta_perdida_reusa_token_del_lote_persistido(self):
        self.cliente.jobs.run_now.side_effect = [TimeoutError(), SimpleNamespace(run_id=44)]
        with self.assertRaises(TimeoutError):
            self.sondeo()
        self.assertEqual(self.sondeo()["run_id"], 44)
        primera, segunda = self.cliente.jobs.run_now.call_args_list
        self.assertEqual(primera, segunda)
        self.listar.assert_called_once()

    def test_promocion_reemplaza_version_verificada_con_respaldo(self):
        self.vigentes[RUTA] = HASH_A
        self.descargar.return_value = CAMBIO
        self.listar.return_value[1][ORIGEN] = meta(CAMBIO, "2")
        lote = self.sondeo()["lote"]
        incoming = self.volumen / "incoming" / NOMBRE
        incoming.write_bytes(ORIGINAL)
        (self.volumen / RUTA).write_bytes(ORIGINAL)
        self.assertTrue(self.preparar(lote))
        self.assertEqual(incoming.read_bytes(), CAMBIO)
        self.assertEqual(monitor.objeto(HASH_A).read_bytes(), ORIGINAL)
        self.cliente.files.upload.reset_mock()
        self.assertTrue(self.preparar(lote))
        self.cliente.files.upload.assert_not_called()

    def test_promocion_no_sobrescribe_carga_manual_y_permanece_bloqueada_si_es_parcial(self):
        lote = self.sondeo()["lote"]
        incoming = self.volumen / "incoming" / NOMBRE
        incoming.write_bytes(b"carga manual")
        with self.assertRaisesRegex(RuntimeError, "no acreditada"):
            self.preparar(lote)
        self.assertEqual(incoming.read_bytes(), b"carga manual")
        self.registrar(None, "44", "PROMOCION_INICIADA", {"lote": lote, "anteriores": {NOMBRE: None}})
        with self.assertRaisesRegex(RuntimeError, "recupera"):
            self.preparar("")
        with self.assertRaisesRegex(ValueError, "No se confirmó la integridad"):
            self.preparar(lote)

    def test_revalida_exclusiones_y_cambios_en_medallion_antes_de_promover(self):
        lote = self.sondeo()["lote"]
        self.excluidos[RUTA, HASH_A] = {"id_solicitud": "solicitud-a"}
        self.assertFalse(self.preparar(lote))
        self.assertFalse((self.volumen / "incoming" / NOMBRE).exists())
        self.excluidos.clear()
        lote = self.sondeo()["lote"]
        self.vigentes[RUTA] = HASH_B
        self.assertFalse(self.preparar(lote))
        self.assertFalse((self.volumen / "incoming" / NOMBRE).exists())

    def test_success_exige_auditoria_y_huella_conciliada(self):
        lote = self.sondeo()["lote"]
        self.cliente.jobs.get_run.return_value.state = SimpleNamespace(
            life_cycle_state=evento("TERMINATED"), result_state=evento("SUCCESS"),
        )
        self.spark.sql.return_value.collect.return_value = [{"capa": "setup"}]
        with self.assertRaisesRegex(RuntimeError, "Falta auditoría"):
            self.sondeo()
        self.spark.sql.return_value.collect.return_value = [
            {"capa": capa} for capa in ("setup", "bronze", "silver", "gold")
        ]
        with self.assertRaisesRegex(RuntimeError, "sin conciliar"):
            self.sondeo()
        self.vigentes[RUTA] = HASH_A
        resultado = self.sondeo()
        self.assertEqual(resultado["estado"], "SIN_CAMBIOS_VALIDOS")
        self.assertEqual(resultado["conciliacion_anterior"], {"estado": "CONCILIADO", "run_id": 44, "lote": lote})
        self.assertEqual(resultado["decisiones"][0]["estado"], "SIN_CAMBIOS")
        self.assertEqual([tipo for tipo, _ in self.memoria if tipo != "VERIFICACION_VOLUMEN"],
                         ["SONDEO", "ENVIO", "CONCILIADO", "SONDEO"])
        self.cliente.jobs.run_now.assert_called_once()
        self.descargar.assert_called_once()

    def test_concilia_lote_anterior_y_envia_modificacion_en_el_mismo_sondeo(self):
        anterior = self.sondeo()["lote"]
        self.vigentes[RUTA] = HASH_A
        self.cliente.jobs.get_run.return_value.state = SimpleNamespace(
            life_cycle_state=evento("TERMINATED"), result_state=evento("SUCCESS"),
        )
        self.spark.sql.return_value.collect.return_value = [
            {"capa": capa} for capa in ("setup", "bronze", "silver", "gold")
        ]
        self.listar.return_value[1][ORIGEN] = meta(CAMBIO, "2")
        self.descargar.return_value = CAMBIO
        self.cliente.jobs.run_now.return_value.run_id = 45

        resultado = self.sondeo()

        nuevo = resultado["lote"]
        self.assertNotEqual(anterior, nuevo)
        self.assertEqual((resultado["estado"], resultado["run_id"]), ("ENVIADO", 45))
        self.assertEqual(resultado["conciliacion_anterior"], {
            "estado": "CONCILIADO", "run_id": 44, "lote": anterior,
        })
        decision, = resultado["decisiones"]
        self.assertEqual((decision["estado"], decision["accion"], decision["sha256"]),
                         ("MODIFICADO", "PREPARAR", HASH_B))
        self.assertEqual([tipo for tipo, _ in self.memoria if tipo != "VERIFICACION_VOLUMEN"],
                         ["SONDEO", "ENVIO", "CONCILIADO", "SONDEO", "ENVIO"])
        self.assertEqual(self.ultimo(None, ("SONDEO",))[1]["base"], {RUTA: HASH_A})
        self.assertEqual(monitor.objeto(HASH_B).read_bytes(), CAMBIO)
        solicitudes = self.cliente.jobs.run_now.call_args_list
        self.assertEqual([c.kwargs["idempotency_token"] for c in solicitudes], [anterior, nuevo])
        self.cliente.jobs.get_run.assert_called_once_with(44)

    def test_fallo_confirmado_no_crea_un_segundo_run(self):
        self.sondeo()
        self.cliente.jobs.get_run.return_value.state = SimpleNamespace(
            life_cycle_state=evento("TERMINATED"), result_state=evento("FAILED"),
        )
        with self.assertRaisesRegex(RuntimeError, "Repara ese Run ID"):
            self.sondeo()
        self.cliente.jobs.run_now.assert_called_once()

    def test_fallo_en_listado_no_declara_ausencias_ni_envia(self):
        self.vigentes[RUTA] = HASH_A
        self.sondeo()
        self.listar.side_effect = PermissionError("CATALOGOS")
        with self.assertRaises(PermissionError):
            self.sondeo()
        self.assertEqual(len(self.memoria), 1)
        self.cliente.jobs.run_now.assert_not_called()


if __name__ == "__main__":
    unittest.main()

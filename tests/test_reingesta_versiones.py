import hashlib
import json
import shutil
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))
import retiros_snapshot as retiros

try:
    import pyarrow as pa
    from deltalake import DeltaTable, write_deltalake
except ImportError:
    DeltaTable = None


A = b"PLAZOS\n240\n"
B = b"PLAZOS\n180\n60\n"
HASH_A, HASH_B = (hashlib.sha256(datos).hexdigest() for datos in (A, B))
NOMBRE = "creditos.csv"
RUTA = f"creditos_semicolon/{NOMBRE}"
OTRO = "otro.csv"
RETIRO = {"ruta_canonica": RUTA, "sha256": HASH_A, "nombre_archivo": NOMBRE,
          "id_solicitud": "abd3bcb2-4bc5-4ebb-89dd-880a54231c27"}


class SetupVersionesTests(unittest.TestCase):
    def test_set_up_bloquea_a_publica_b_y_conserva_b_cuando_vuelve_a(self):
        archivo = ROOT / "notebooks" / "00_SETUP.ipynb"
        notebook = json.loads(archivo.read_bytes())
        fuente = "".join(next(c["source"] for c in notebook["cells"]
                              if "".join(c["source"]).startswith("ID_EJECUCION_ARCHIVOS =")))
        # Ejecutar las decisiones y operaciones de archivo de la celda sin el append Spark del inventario.
        parte_local = compile(fuente.split("# Comparar el lote completo", 1)[0], str(archivo), "exec")
        with tempfile.TemporaryDirectory() as directorio:
            volumen = Path(directorio)
            for carpeta in ("creditos_semicolon", "incoming", "_actualizaciones_setup", "no_clasificados"):
                (volumen / carpeta).mkdir()
            origen, canonico = volumen / "incoming" / NOMBRE, volumen / RUTA
            respaldo = volumen / "_actualizaciones_setup" / "respaldo.csv"
            canonico.write_bytes(A)
            spark = Mock()
            spark.table.return_value.select.return_value.where.return_value.distinct.return_value.collect.return_value = []
            spark.sql.return_value.first.return_value = {"actor": "operador"}
            exclusiones = {retiros.identidad_retiro(RETIRO): RETIRO}
            inicio = datetime(2026, 11, 25, tzinfo=timezone.utc)
            reloj = Mock()
            reloj.now.side_effect = [inicio + timedelta(seconds=i) for i in range(4)]

            def datos(path):
                m = retiros.metadatos_archivo(path)
                return m["size_bytes"], m["sha256"]

            def actualizar(src, dst, grupo, nuevos, anteriores):
                shutil.copyfile(dst, respaldo)
                shutil.copyfile(src, dst)
                return {"nuevo": nuevos, "anterior": anteriores}, volumen / "_actualizaciones_setup"

            contexto = {
                "uuid": uuid, "datetime": reloj, "timezone": timezone, "Path": Path,
                "spark": spark, "retiros": retiros, "CATALOGO_DESTINO": retiros.CATALOGO,
                "VOLUMEN_DESTINO": str(volumen), "RUTA_INCOMING": str(origen.parent),
                "RUTA_RECUPERACION": str(respaldo.parent), "exclusiones_retiro": exclusiones,
                "CARPETAS_CLASIFICADAS": {"CREDITOS_SEMICOLON": "creditos_semicolon", "NO_CLASIFICADO": "no_clasificados"},
                "destino_clasificado": lambda nombre, _: canonico.with_name(nombre),
                "clasificar_archivo": lambda _: "CREDITOS_SEMICOLON", "metadatos_archivo": datos,
                "metadatos_si_existe": lambda path: datos(path) if path.is_file() else None,
                "actualizar_archivo": actualizar, "detalle_actualizacion": lambda *_: "Actualizado",
                "ErrorIntegridadArchivo": RuntimeError, "id_job_retiro": "123",
            }

            origen.write_bytes(A)
            exec(parte_local, contexto)
            self.assertEqual(contexto["eventos"][0][-3], "RETIRO_LOGICO")
            self.assertEqual(contexto["pendientes"], [])
            self.assertFalse(respaldo.exists())

            origen.write_bytes(B)
            exec(parte_local, contexto)
            lote_b = contexto["ID_EJECUCION_ARCHIVOS"]
            ts_b = contexto["TS_INVENTARIO"].replace(tzinfo=None)
            self.assertEqual(contexto["eventos"][0][-3], "MODIFICADO")
            self.assertEqual(canonico.read_bytes(), B)
            self.assertEqual(respaldo.read_bytes(), A)

            spark.table.return_value.select.return_value.where.return_value.distinct.return_value.collect.return_value = [
                {"_archivo_origen": NOMBRE},
            ]
            spark.sql.return_value.collect.return_value = [{
                "id_ejecucion": lote_b, "ts_evento": ts_b, "ruta_lab": str(canonico),
                "clasificacion": "CREDITOS_SEMICOLON", "estado_detectado": "MODIFICADO", "accion": "SOBRESCRIBIR",
                "size_origen_bytes": len(B), "size_lab_bytes": len(B), "sha256_origen": HASH_B, "sha256_lab": HASH_B,
            }]
            origen.write_bytes(A)
            for _ in range(2):
                exec(parte_local, contexto)
                evento, = contexto["eventos"]
                self.assertEqual(evento[-6:-3], (len(B), HASH_B, HASH_B))
                self.assertEqual(evento[-3:-1], ("SIN_CAMBIOS", "CONSERVAR_CANONICO"))
                self.assertEqual(contexto["pendientes"], [])
            self.assertEqual(canonico.read_bytes(), B)
            self.assertEqual(origen.read_bytes(), A)
            self.assertEqual(respaldo.read_bytes(), A)
            self.assertEqual(len(exclusiones), 1)
            eventos = [c.kwargs["args"] for c in spark.sql.call_args_list if "INSERT INTO" in c.args[0]]
            self.assertEqual([e["fase"] for e in eventos], ["REINGESTA_BLOQUEADA"] * 3)
            self.assertEqual({json.loads(e["detalle"])["sha256"] for e in eventos}, {HASH_A})


@unittest.skipIf(DeltaTable is None, "Prueba con Delta local. Requiere deltalake y pyarrow.")
class DeltaVersionesLocalTests(unittest.TestCase):
    def test_retiro_y_cdf_en_tres_tablas_delta_locales(self):
        with tempfile.TemporaryDirectory() as directorio:
            rutas = {capa: str(Path(directorio) / capa) for capa in ("bronze", "silver", "gold")}
            otra_fila = {"_archivo_origen": OTRO, "plazos": 12}
            tabla_a = pa.Table.from_pylist([otra_fila, {"_archivo_origen": NOMBRE, "plazos": 240}])
            predicado = f"_archivo_origen = '{NOMBRE}'"
            for ruta in rutas.values():
                write_deltalake(ruta, tabla_a, configuration={"delta.enableChangeDataFeed": "true"})

            def consumir_gold(version):
                silver = DeltaTable(rutas["silver"], version=version)
                cdf = pa.table(silver.load_cdf(starting_version=version, ending_version=version)).to_pylist()
                self.assertEqual({f["_archivo_origen"] for f in cdf}, {NOMBRE})
                filas = [f for f in silver.to_pyarrow_table(engine="datafusion").to_pylist()
                         if f["_archivo_origen"] == NOMBRE]
                if filas:
                    write_deltalake(rutas["gold"], pa.Table.from_pylist(filas), mode="overwrite", predicate=predicado)
                else:
                    self.assertEqual([(f["_change_type"], f["plazos"]) for f in cdf], [("delete", 240)])
                    DeltaTable(rutas["gold"]).delete(predicado)

            for capa in ("bronze", "silver"):
                delta = DeltaTable(rutas[capa])
                delta.delete(predicado)
                filas = delta.to_pyarrow_table(engine="datafusion").to_pylist()
                self.assertEqual(filas, [otra_fila])
                retiros.comprobar_recuento({NOMBRE: 1, OTRO: 1}, {OTRO: len(filas)}, NOMBRE)
            consumir_gold(1)
            exclusiones = {retiros.identidad_retiro(RETIRO): RETIRO}
            self.assertIsNone(retiros.exclusion_para(exclusiones, RUTA, HASH_B))
            tabla_b = pa.Table.from_pylist([{"_archivo_origen": NOMBRE, "plazos": valor} for valor in (180, 60)])
            for capa in ("bronze", "silver"):
                write_deltalake(rutas[capa], tabla_b, mode="overwrite", predicate=predicado)
            consumir_gold(2)
            esperado = [(NOMBRE, 60), (NOMBRE, 180), (OTRO, 12)]
            # Reaparecer A no ocasiona writes ni cambia los hechos ya publicados para B.
            self.assertIsNotNone(retiros.exclusion_para(exclusiones, RUTA, HASH_A))
            for ruta in rutas.values():
                delta = DeltaTable(ruta)
                self.assertEqual(delta.version(), 2)
                self.assertEqual(sorted((f["_archivo_origen"], f["plazos"])
                                        for f in delta.to_pyarrow_table(engine="datafusion").to_pylist()), esperado)
                self.assertEqual(DeltaTable(ruta, version=0).to_pyarrow_table(engine="datafusion").num_rows, 2)

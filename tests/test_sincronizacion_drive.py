import contextlib
import hashlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call

from scripts.planificar_sincronizacion_drive import permite_reusar_sha256, planificar


ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DRIVE = ROOT / "tests" / "fixtures" / "drive_sintetico"
sys.path[:0] = [str(ROOT / "notebooks"), str(ROOT / "scripts")]
import drive_fuente
RUTA = "creditos_comma/Data_NCMV_2018.csv"
HASH_A, HASH_B = [hashlib.sha256(datos).hexdigest() for datos in (b"A", b"B")]


class PlanificarDriveTests(unittest.TestCase):
    def plan(self, actuales, anterior, publicados, exclusiones=()):
        return planificar(actuales, anterior, publicados, exclusiones, listado_completo=True)

    def test_publicacion_confirmada_no_se_repite(self):
        vigente = {RUTA: HASH_B}
        self.assertEqual(self.plan(vigente, vigente, vigente)[0].accion, "NO_HACER_NADA")

    def test_drive_registrado_sin_publicacion_se_puede_reintentar(self):
        vigente = {RUTA: HASH_B}
        self.assertEqual(self.plan(vigente, vigente, {RUTA: HASH_A})[0].accion, "PREPARAR")

    def test_a_retirada_b_admitida_y_reaparicion_de_a_bloqueada(self):
        exclusiones = {(RUTA, HASH_A)}
        nueva = self.plan({RUTA: HASH_B}, {RUTA: HASH_A}, {}, exclusiones)[0]
        bloqueada = self.plan({RUTA: HASH_A}, {RUTA: HASH_B}, {RUTA: HASH_B}, exclusiones)[0]
        self.assertEqual((nueva.estado, nueva.accion), ("MODIFICADO", "PREPARAR"))
        self.assertEqual((bloqueada.sha256, bloqueada.accion), (HASH_A, "REINGESTA_BLOQUEADA"))
        otra_ruta = "creditos_comma/otro.csv"
        self.assertEqual(self.plan({otra_ruta: HASH_A}, {}, {}, exclusiones)[0].accion, "PREPARAR")

    def test_ausencia_es_informativa_solo_en_listado_completo(self):
        resultado = self.plan({}, {RUTA: HASH_A}, {RUTA: HASH_A})[0]
        self.assertEqual((resultado.estado, resultado.accion), ("AUSENTE_EN_DRIVE", "REPORTAR"))
        with self.assertRaises(ValueError):
            planificar({}, {RUTA: HASH_A}, {}, (), listado_completo=False)

    def test_duplicado_o_cambio_de_carpeta_requiere_revision(self):
        otra_ruta = RUTA.replace("comma", "semicolon")
        resultado = self.plan({otra_ruta: HASH_B}, {}, {RUTA: HASH_A})[0]
        self.assertEqual(resultado.accion, "REVISAR_RUTA")
        duplicados = self.plan({RUTA: HASH_A, otra_ruta: HASH_B}, {}, {})
        self.assertTrue(all(d.accion == "REVISAR_RUTA" for d in duplicados))

    def test_huella_invalida_o_ruta_fuera_de_volume_se_rechaza(self):
        with self.assertRaises(ValueError):
            self.plan({RUTA: "abc123"}, {}, {})
        with self.assertRaises(ValueError):
            self.plan({"creditos_comma/../archivo.csv": HASH_A}, {}, {})

    def test_solo_la_misma_revision_con_evidencia_reutiliza_sha(self):
        actual = {"id_drive": "1a", "version": "10", "bytes": 100}
        previo = dict(actual, sha256=HASH_A)
        self.assertTrue(permite_reusar_sha256(actual, previo))
        for campo, valor in (("id_drive", "1b"), ("version", "11"), ("bytes", 101)):
            self.assertFalse(permite_reusar_sha256(dict(actual, **{campo: valor}), previo))
        self.assertFalse(permite_reusar_sha256(dict(actual, version=None), previo))
        self.assertFalse(permite_reusar_sha256(actual, dict(previo, sha256="")))


class ConexionDriveTests(unittest.TestCase):
    def test_listado_y_lectura_usan_nombre_exacto_de_unity_catalog(self):
        reader = Mock()
        reader.format.return_value = reader
        reader.option.return_value = reader
        reader.load.return_value.selectExpr.return_value.take.return_value = []
        spark = SimpleNamespace(read=reader)

        drive_fuente.listar_csv(spark, "https://drive.google.com/drive/folders/prueba", "prueba")
        drive_fuente.leer_binario(spark, "https://drive.google.com/file/d/prueba/view")

        opciones_conexion = [
            opcion for opcion in reader.option.call_args_list if opcion.args[0] == "databricks.connection"
        ]
        self.assertEqual(opciones_conexion, [call("databricks.connection", "drive-creditos-ejemplo")] * 2)


class ValidarCsvDriveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "notebooks" / "04_TEST_GOOGLE_DRIVE.ipynb"
        notebook = json.loads(path.read_bytes())
        cls.codigo = [
            compile("".join(celda["source"]), f"{path.name}:celda-{indice}", "exec")
            for indice, celda in enumerate(notebook["cells"], 1)
            if celda["cell_type"] == "code"
        ]

    def setUp(self):
        self.variables = {}
        exec(self.codigo[1], self.variables)
        self.validar = self.variables["validar_csv"]

    def test_ocho_csv_sinteticos_se_validan_con_sus_delimitadores_y_filas(self):
        filas = (3, 2, 4, 3, 2, 4, 3, 3)
        nombres = self.variables["ARCHIVOS_ESPERADOS"]
        for nombre, conteo, sep in zip(nombres, filas, ",,,,,;;;", strict=True):
            with self.subTest(archivo=nombre):
                contenido = (FIXTURES_DRIVE / nombre).read_bytes()
                resultado = self.validar(nombre, contenido)
                self.assertEqual((resultado["filas"], resultado["delimitador"]), (conteo, sep))
                self.assertEqual(resultado["sha256"], hashlib.sha256(contenido).hexdigest())
                self.assertEqual(len(resultado["esquema"]), 4 if nombre.startswith("Lista_") else 14)
                self.assertEqual(set(resultado["esquema"].values()), {"string"})

    def test_bom_comillas_y_espacios(self):
        nombre = "Lista_Ubigeos_INEI.csv"
        contenido = '\ufeff" ubigeo ";departamento;provincia;distrito\n010101;A;"B;C";D\n'.encode()
        self.assertEqual(self.validar(nombre, contenido)["filas"], 1)

    def test_rechaza_cabeceras_y_filas_invalidas(self):
        nombre = "Lista_Ubigeos_INEI.csv"
        for contenido in (
            "\ufeff",
            "ubigeo;departamento;provincia;provincia\n01;A;B;C\n",
            "ubigeo;departamento;provincia;distrito;extra\n01;A;B;C;D\n",
            "ubigeo;provincia;distrito\n01;B;C\n",
            "ubigeo,departamento,provincia,distrito\n01,A,B,C\n",
            "ubigeo;departamento;provincia;distrito\n01;A;B\n",
            "ubigeo;departamento;provincia;distrito\n",
        ):
            with self.subTest(contenido=contenido), self.assertRaises(ValueError):
                self.validar(nombre, contenido.encode())

    def test_listado_y_lectura_individual_usan_conexion_sin_escribir(self):
        folder = "https://drive.google.com/drive/folders/xyz"
        catalogos = "https://drive.google.com/drive/folders/catalogos"
        nombres = self.variables["ARCHIVOS_ESPERADOS"]
        rutas = [f"https://drive.google.com/file/d/{i}/view" for i in range(len(nombres))]
        contenido = [(FIXTURES_DRIVE / nombre).read_bytes() for nombre in nombres]
        metas = [
            SimpleNamespace(nombre=nombre, id_drive=str(i), version="1",
                            bytes=len(datos), md5=hashlib.md5(datos, usedforsecurity=False).hexdigest(),
                            url_archivo=rutas[i], id_padre="historicos" if i < 7 else "catalogos",
                            ruta=f"gdrive://drive/xyz/{'CREDITOS_HISTORICOS' if i < 7 else 'CATALOGOS'}/{nombre}")
            for i, (nombre, datos) in enumerate(zip(nombres, contenido, strict=True))
        ]
        reader = Mock()
        reader.format.return_value = reader
        reader.option.return_value = reader
        listado = Mock()
        maestro_fuera_de_ruta = SimpleNamespace(**vars(metas[-1]))
        maestro_fuera_de_ruta.ruta = f"gdrive://drive/xyz/CREDITOS_HISTORICOS/{nombres[-1]}"
        listado.selectExpr.return_value.take.return_value = [*metas[:7], maestro_fuera_de_ruta]
        listado_catalogos = Mock()
        maestro_anidado = SimpleNamespace(**vars(metas[-1]))
        maestro_anidado.id_padre = "otro-nivel"
        listado_catalogos.selectExpr.return_value.take.return_value = [maestro_anidado, metas[-1]]
        archivos = []
        for meta, datos in zip(metas, contenido, strict=True):
            archivo = Mock()
            archivo.selectExpr.return_value.take.return_value = [
                SimpleNamespace(content=datos, id_drive=meta.id_drive, version=meta.version)
            ]
            archivos.append(archivo)
        reader.load.side_effect = [listado, listado_catalogos, *archivos]
        self.variables["spark"] = SimpleNamespace(read=reader)
        parametros = {
            "google_drive_folder_url": folder,
            "creditos_historicos_folder_url": "",
            "catalogos_folder_url": catalogos,
        }
        self.variables["dbutils"] = SimpleNamespace(widgets=SimpleNamespace(get=parametros.__getitem__))
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            exec(self.codigo[2], self.variables)
            exec(self.codigo[3], self.variables)
        self.assertEqual(reader.load.call_args_list, [call(folder), call(catalogos), *(call(url) for url in rutas)])
        self.assertEqual(reader.format.call_args_list, [call("binaryFile")] * 10)
        self.assertEqual(
            reader.option.call_args_list.count(call("databricks.connection", "drive-creditos-ejemplo")), 10
        )
        self.assertNotIn("content", listado.selectExpr.call_args.args)
        self.assertNotIn("content", listado_catalogos.selectExpr.call_args.args)
        resumen = salida.getvalue()
        self.assertIn("CREDITOS_HISTORICOS: 7 · CATALOGOS: 1 · Total: 8", resumen)
        self.assertIn('"ruta_relativa_drive": "CATALOGOS/Lista_Ubigeos_INEI.csv"', resumen)
        self.assertIn("LECTURA VERIFICADA · 8", resumen)

        # Un homónimo de otra carpeta no reemplaza al maestro esperado.
        parametros["catalogos_folder_url"] = ""
        reader.load.side_effect = [listado]
        with self.assertRaisesRegex(ValueError, "ausentes.*CATALOGOS/Lista_Ubigeos_INEI.csv"):
            exec(self.codigo[2], self.variables)

        # Si la raíz devuelve la jerarquía completa, basta con su URL.
        listado.selectExpr.return_value.take.return_value = metas
        reader.load.side_effect = [listado]
        with contextlib.redirect_stdout(io.StringIO()):
            exec(self.codigo[2], self.variables)
        self.assertEqual(len(self.variables["meta_por_ruta"]), 8)

        # Un listado ambiguo se detiene antes de leer contenido.
        listado.selectExpr.return_value.take.return_value = [*metas, metas[0]]
        reader.load.side_effect = [listado]
        with self.assertRaisesRegex(ValueError, "duplicada"):
            exec(self.codigo[2], self.variables)

        # Un cambio visible entre el listado y la descarga invalida el resultado.
        listado.selectExpr.return_value.take.return_value = metas
        archivos[0].selectExpr.return_value.take.return_value[0].version = "2"
        reader.load.side_effect = [listado, *archivos]
        salida = io.StringIO()
        traza = io.StringIO()
        with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(traza):
            exec(self.codigo[2], self.variables)
            with self.assertRaises(ExceptionGroup):
                exec(self.codigo[3], self.variables)
        self.assertIn("difiere del listado de metadatos", traza.getvalue())
        self.assertNotIn("LECTURA VERIFICADA", salida.getvalue())

        # Ambos enlaces directos funcionan con rutas opacas, usando el ID del padre.
        historicos = "https://drive.google.com/drive/folders/historicos"
        parametros.update(creditos_historicos_folder_url=historicos, catalogos_folder_url=catalogos)
        listado.selectExpr.return_value.take.return_value = [
            SimpleNamespace(**(vars(meta) | {"ruta": f"gdrive://drive/files/{meta.id_drive}"}))
            for meta in metas[:7]
        ]
        reader.load.reset_mock(side_effect=True)
        reader.load.side_effect = [listado, listado_catalogos]
        with contextlib.redirect_stdout(io.StringIO()):
            exec(self.codigo[2], self.variables)
        self.assertEqual(reader.load.call_args_list, [call(historicos), call(catalogos)])
        self.assertEqual(len(self.variables["meta_por_ruta"]), 8)


if __name__ == "__main__":
    unittest.main()

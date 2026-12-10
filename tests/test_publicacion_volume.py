import hashlib
import io
import json
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from publicacion_volume import IntegridadNoConfirmada, publicar, verificar


def identidad(contenido):
    return len(contenido), hashlib.sha256(contenido).hexdigest()


ANTERIOR = b"version anterior\n"
NUEVA = b"version nueva completa\n"
RUTA = Path("/Volumes/lab/bronze/data_input/incoming/prueba.csv")


class PublicacionVolumeTests(unittest.TestCase):
    def setUp(self):
        self.files = Mock()
        self.auditar = Mock()
        self.cargar = Mock()
        self.lectura_volume = self.enterContext(patch("publicacion_volume.leer_volume"))
        self.esperar = self.enterContext(patch("publicacion_volume.sleep"))

    def descargas(self, *contenidos):
        respuestas = []
        for contenido in contenidos:
            respuesta = Mock()
            respuesta.contents = io.BytesIO(contenido)
            respuestas.append(respuesta)
        self.files.download.side_effect = respuestas

    def publicar(self):
        publicar(self.files, RUTA, identidad(NUEVA), cargar=self.cargar,
                 anterior=identidad(ANTERIOR), auditar=self.auditar)

    def informe(self):
        return self.auditar.call_args.args[0]

    def test_volume_desactualizado_hasta_que_lee_version_confirmada_por_api(self):
        self.lectura_volume.side_effect = [identidad(x) for x in (ANTERIOR, ANTERIOR, ANTERIOR, NUEVA)]
        self.descargas(ANTERIOR, NUEVA)
        self.publicar()
        self.cargar.assert_called_once()
        self.assertEqual(self.files.download.call_count, 2)
        self.assertEqual(self.esperar.call_count, 2)
        self.assertEqual(self.informe()["decision"], "VERIFICADO")
        intentos = self.informe()["intentos"]
        self.assertEqual(intentos[0]["volume"]["sha256"], identidad(ANTERIOR)[1])
        self.assertEqual(intentos[0]["api"]["sha256"], identidad(NUEVA)[1])
        self.assertEqual(intentos[-1]["volume"]["sha256"], identidad(NUEVA)[1])

    def test_carga_parcial_bloquea_y_no_intenta_otra_escritura(self):
        parcial = NUEVA[:8]
        self.lectura_volume.side_effect = [identidad(ANTERIOR), identidad(parcial)]
        self.descargas(ANTERIOR, parcial)
        with self.assertRaises(IntegridadNoConfirmada):
            self.publicar()
        self.cargar.assert_called_once()
        self.esperar.assert_not_called()
        self.assertEqual(self.informe()["decision"], "BLOQUEAR")
        intento = self.informe()["intentos"][-1]
        self.assertEqual(intento["api"]["bytes"], len(parcial))
        self.assertEqual(intento["api"]["sha256"], intento["volume"]["sha256"])

    def test_respuesta_perdida_reconoce_publicacion_sin_repetirla(self):
        self.lectura_volume.side_effect = [identidad(ANTERIOR), identidad(NUEVA)]
        self.descargas(ANTERIOR, NUEVA)
        self.cargar.side_effect = TimeoutError("respuesta perdida")
        self.publicar()
        self.cargar.assert_called_once()
        self.assertEqual(self.informe()["error_carga"]["tipo"], "TimeoutError")
        self.assertEqual(self.informe()["decision"], "VERIFICADO")

    def test_discrepancia_persistente_con_api_correcta_queda_bloqueada(self):
        self.lectura_volume.return_value = identidad(ANTERIOR)
        self.descargas(ANTERIOR, NUEVA)
        with self.assertRaises(IntegridadNoConfirmada):
            self.publicar()
        self.cargar.assert_called_once()
        self.assertEqual(self.esperar.call_count, 3)
        self.assertEqual(self.informe()["decision"], "BLOQUEAR")
        intentos = self.informe()["intentos"]
        self.assertEqual(len(intentos), 4)
        self.assertEqual(intentos[0]["api"]["sha256"], identidad(NUEVA)[1])
        self.assertEqual(intentos[-1]["volume"]["sha256"], identidad(ANTERIOR)[1])

    def test_reintento_detecta_version_ya_publicada_aunque_volume_este_atrasado(self):
        self.lectura_volume.side_effect = [identidad(ANTERIOR), identidad(NUEVA)]
        self.descargas(NUEVA)
        self.publicar()
        self.cargar.assert_not_called()
        self.assertEqual(self.informe()["decision"], "VERIFICADO")

    def test_recuperacion_solo_acepta_version_anterior_confirmada_por_ambas_lecturas(self):
        self.lectura_volume.return_value = identidad(ANTERIOR)
        self.descargas(ANTERIOR)
        self.assertFalse(verificar(self.files, RUTA, identidad(NUEVA), auditar=self.auditar,
                                  fase="RECUPERACION", anterior=identidad(ANTERIOR), confirmar_api=True))
        self.assertEqual(self.informe()["decision"], "VERSION_ANTERIOR_CONFIRMADA")


class RecuperacionSetupTests(unittest.TestCase):
    def setUp(self):
        carpeta_notebook = Path(__file__).resolve().parents[1] / "notebooks"
        notebook = json.loads((carpeta_notebook / "00_SETUP.ipynb").read_bytes())
        codigo = next("".join(celda["source"]) for celda in notebook["cells"]
                      if "def publicar_verificado(" in "".join(celda["source"]))
        self.contexto = {}
        exec(compile(codigo, "00_SETUP_publicacion.py", "exec"), self.contexto)

        raiz = Path(self.enterContext(TemporaryDirectory()))
        self.respaldo = raiz / "respaldo"
        self.respaldo.mkdir()
        (self.respaldo / "anterior.csv").write_bytes(ANTERIOR)
        self.canonico = raiz / "creditos_comma" / "prueba.csv"
        self.canonico.parent.mkdir()
        self.origen = raiz / "incoming" / "prueba.csv"
        self.origen.parent.mkdir()
        self.origen.write_bytes(NUEVA)
        self.contexto.update(
            VOLUMEN_DESTINO=str(raiz), RUTA_INCOMING=str(self.origen.parent),
            CARPETAS_CLASIFICADAS={"CREDITOS_COMMA": "creditos_comma"},
            clasificar_archivo=Mock(return_value="CREDITOS_COMMA"),
            auditar_publicacion_volume=Mock(), registrar_archivo_control=Mock(),
        )
        self.files = Mock()
        self.files.download.side_effect = lambda ruta: SimpleNamespace(contents=Path(ruta).open("rb"))
        self.enterContext(patch("databricks.sdk.WorkspaceClient", return_value=SimpleNamespace(files=self.files)))
        self.operacion = {
            "nombre": "prueba.csv", "clasificacion": "CREDITOS_COMMA",
            "anterior": identidad(ANTERIOR), "nuevo": identidad(NUEVA),
        }

    def test_setup_conserva_intencion_y_respaldo_si_la_copia_es_parcial(self):
        parcial = NUEVA[:8]
        self.canonico.write_bytes(parcial)
        with self.assertRaises(self.contexto["ErrorIntegridadArchivo"]):
            self.contexto["recuperar_actualizacion"](self.respaldo, self.operacion, self.origen)
        self.files.upload.assert_not_called()
        self.contexto["registrar_archivo_control"].assert_not_called()
        self.assertEqual(self.canonico.read_bytes(), parcial)
        self.assertEqual((self.respaldo / "anterior.csv").read_bytes(), ANTERIOR)
        self.assertEqual(self.contexto["auditar_publicacion_volume"].call_args.args[0]["decision"], "BLOQUEAR")

    def test_setup_reconoce_version_completa_sin_volver_a_publicar(self):
        self.canonico.write_bytes(NUEVA)
        self.assertTrue(self.contexto["recuperar_actualizacion"](self.respaldo, self.operacion, self.origen))
        self.files.upload.assert_not_called()
        self.contexto["registrar_archivo_control"].assert_not_called()


if __name__ == "__main__":
    unittest.main()

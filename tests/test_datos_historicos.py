import csv
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile

from scripts.validar_datos_historicos import validar_lote


ROOT = Path(__file__).resolve().parents[1]
DATOS = ROOT / "data"
MAESTRO = "Lista_Ubigeos_INEI.csv"


class DatosHistoricosTests(unittest.TestCase):
    def test_lote_historico_conserva_cabeceras_rutas_y_filas(self):
        archivos = validar_lote(DATOS)
        self.assertEqual(len(archivos), 8)
        for archivo in archivos:
            with self.subTest(archivo=archivo["archivo"]):
                nombre = archivo["archivo"]
                if nombre == MAESTRO:
                    self.assertEqual(archivo["ruta_canonica_relativa"], f"ubigeo/{nombre}")
                    self.assertEqual(archivo["delimitador"], ";")
                    self.assertEqual(len(archivo["esquema"]), 4)
                    self.assertEqual(archivo["filas"], 1892)
                else:
                    anio = int(nombre.removeprefix("Data_NCMV_").removesuffix(".csv"))
                    carpeta, delimitador = ("creditos_comma", ",") if anio <= 2022 else ("creditos_semicolon", ";")
                    self.assertEqual(archivo["ruta_canonica_relativa"], f"{carpeta}/{nombre}")
                    self.assertEqual(archivo["delimitador"], delimitador)
                    self.assertEqual(len(archivo["esquema"]), 14)
        self.assertEqual(sum(a["filas"] for a in archivos if a["archivo"] != MAESTRO), 76936)

    def test_maestro_ubigeo_admite_homologacion_sin_duplicar_creditos(self):
        with (DATOS / "raw" / MAESTRO).open(encoding="utf-8-sig", newline="") as archivo:
            claves = [fila["ubigeo"].strip() for fila in csv.DictReader(archivo, delimiter=";")]
        self.assertEqual(len(claves), len(set(claves)))
        self.assertTrue(all(len(clave) == 6 and clave.isdecimal() for clave in claves))

    def test_rechaza_un_fixture_valido_con_el_nombre_historico(self):
        nombre = "Data_NCMV_2018.csv"
        with tempfile.TemporaryDirectory() as temporal:
            datos = Path(temporal)
            (datos / "raw").mkdir()
            copyfile(DATOS / "SHA256SUMS", datos / "SHA256SUMS")
            copyfile(ROOT / "tests" / "fixtures" / "drive_sintetico" / nombre, datos / "raw" / nombre)
            with self.assertRaisesRegex(ValueError, "SHA-256 no coincide"):
                validar_lote(datos)

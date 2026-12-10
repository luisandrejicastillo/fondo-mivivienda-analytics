import ast
import io
import json
import os
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import preparar_completa as completa


ROOT = Path(__file__).resolve().parents[1]


class DemoLocalTests(unittest.TestCase):
    def test_demo_ejecutable_sin_credenciales_ni_clientes_remotos(self):
        stdout = io.StringIO()
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("socket.socket", side_effect=AssertionError("La demo intentó abrir una conexión")),
            patch("subprocess.Popen", side_effect=AssertionError("La demo intentó iniciar un comando externo")),
            redirect_stdout(stdout),
        ):
            runpy.run_path(str(ROOT / "scripts" / "demo_local.py"), run_name="__main__")
        resultado = json.loads(stdout.getvalue())
        self.assertEqual(resultado["modo"], "DEMO_LOCAL")
        self.assertEqual(len(resultado["csv_validados"]), 8)
        self.assertEqual(sum(a["filas"] for a in resultado["csv_validados"]), 24)
        self.assertEqual({a["delimitador"] for a in resultado["csv_validados"]}, {",", ";"})
        self.assertRegex(resultado["firma_bronze"], r"^[0-9a-f]{64}$")
        self.assertEqual(set(resultado["plan_primera_observacion"].values()), {"PREPARAR"})
        self.assertEqual(set(resultado["plan_con_evidencia_simulada"].values()), {"NO_HACER_NADA"})


class CompletaLocalTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / "config" / "completa.example.json").read_text(encoding="utf-8"))
        self.cfg.update(workspace_host="https://otro-workspace.example.test", perfil="otro-perfil",
                        conexion_drive="otra-conexion")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "local"

    def generar(self):
        with (
            patch("socket.socket", side_effect=AssertionError("El preparador intentó conectar")),
            patch("subprocess.Popen", side_effect=AssertionError("El preparador intentó iniciar una CLI")),
        ):
            return completa.preparar(self.cfg, self.raiz, "instalacion")

    def test_configuracion_propia_y_monitor_seguro(self):
        salida = self.generar()
        bundle = (salida / "databricks.yml").read_text(encoding="utf-8")
        self.assertIn("host: https://otro-workspace.example.test", bundle)
        self.assertIn('profile: "otro-perfil"', bundle)
        self.assertIn('name: "fondo-mivivienda-aislado"', bundle)
        self.assertIn("${bundle.name}/${bundle.target}", bundle)
        self.assertIn("  include:\n    - 'notebooks/**'\n    - 'scripts/**'\n    - 'sql/**'\n", bundle)
        monitor = (salida / "resources" / "monitor_drive.job.yml").read_text(encoding="utf-8")
        self.assertIn("pause_status: PAUSED", monitor)
        self.assertIn("default: simular", monitor)
        self.assertIn('name: "creditos-monitor-drive"', monitor)
        self.assertNotIn("UNPAUSED", monitor)
        self.assertFalse((salida / "tests").exists())
        self.assertFalse((salida / "data").exists())
        self.assertFalse((salida / ".databricks").exists())

    def test_los_notebooks_ddl_y_scripts_resuelven_los_mismos_nombres(self):
        salida = self.generar()
        def leer(ruta):
            return (salida / ruta).read_text(encoding="utf-8")

        for ruta in completa.ARCHIVOS:
            fuente = leer(ruta)
            if ruta.endswith(".py"):
                ast.parse(fuente, filename=ruta)
            elif ruta.endswith(".ipynb"):
                for celda in json.loads(fuente)["cells"]:
                    if celda["cell_type"] == "code":
                        codigo = "".join(celda["source"])
                        if codigo.startswith("%sql\n"):
                            self.assertIn("FROM creditos_demo_lab.oro.fact_creditos", codigo)
                            self.assertNotIn("FROM gold.", codigo)
                        else:
                            ast.parse(codigo, filename=ruta)
            self.assertFalse("creditos_uc_ejemplo" in fuente, ruta)
        setup, gold = (
            "\n".join("".join(c["source"]) for c in json.loads(leer(f"notebooks/{n}.ipynb"))["cells"])
            for n in ("00_SETUP", "02_INGESTA_GOLD")
        )
        self.assertIn('for esquema in ("bronce", "plata", "oro", "control"):', setup)
        self.assertIn('"bronce": {', setup)
        self.assertIn("{CATALOGO}.oro.fact_creditos", gold)
        self.assertIn('"INGESTA_GOLD", "gold"', gold)
        self.assertIn("creditos_demo_lab.control.control_retiros_snapshot", leer("sql/crear_control_retiros_snapshot.sql"))
        self.assertIn("creditos_demo_lab.control.solicitudes_eliminacion", leer("sql/crear_tabla_solicitudes_eliminacion.sql"))
        self.assertIn("creditos_demo_lab.bronce.estado_autoloader", leer("sql/aprovisionar.sql"))
        self.assertIn("/Volumes/creditos_demo_lab/bronce/entrada", leer("scripts/crear_solicitud_eliminacion.py"))
        self.assertIn('CONEXION = "otra-conexion"', leer("notebooks/drive_fuente.py"))
        self.assertIn('PERFIL = "otro-perfil"', leer("scripts/crear_solicitud_eliminacion.py"))

    def test_la_seleccion_de_nombres_se_aplica_una_sola_vez(self):
        self.cfg["esquemas"] = dict(zip(completa.ESQUEMAS, ("silver", "gold", "bronze", "auditoria"), strict=True))
        self.assertEqual(
            completa.nombres_uc("{CATALOGO}.bronze.tabla /Volumes/{CATALOGO}/silver/checkpoints", self.cfg),
            "{CATALOGO}.silver.tabla /Volumes/{CATALOGO}/gold/estado_autoloader",
        )

    def test_rechaza_entornos_incompletos_y_nombres_inseguros(self):
        casos = (
            {"workspace_host": "https://workspace-publicacion.invalid"},
            {"workspace_host": "https://otro-workspace.example.test/endpoint"},
            {"catalogo": "lab;DROP"},
            {"perfil": "perfil\nvariables:"},
            {"volumes": {"checkpoints": "entrada", "data_input": "entrada"}},
            {"secreto": "sin-uso"},
        )
        for cambios in casos:
            with self.subTest(claves=tuple(cambios)), self.assertRaises(ValueError):
                completa.preparar({**self.cfg, **cambios}, self.raiz, "instalacion")
        self.assertFalse(self.raiz.exists())

    def test_rechaza_rutas_arbitrarias_y_conserva_salida_existente(self):
        with self.assertRaises(ValueError):
            completa.preparar(self.cfg, self.raiz, "../escape")
        salida = self.generar()
        evidencia = (salida / "databricks.yml").read_bytes()
        with self.assertRaises(FileExistsError):
            self.generar()
        self.assertEqual((salida / "databricks.yml").read_bytes(), evidencia)


if __name__ == "__main__":
    unittest.main()

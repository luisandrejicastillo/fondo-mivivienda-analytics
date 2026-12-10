"""Genera una copia privada del Bundle. Solo lee y escribe archivos locales."""

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
CATALOGO_BASE = "creditos_uc_ejemplo"
ESQUEMAS = ("bronze", "silver", "gold", "auditoria")
VOLUMES = ("data_input", "checkpoints")
JOBS = ("medallion", "monitor_drive")
ARCHIVOS = (
    "databricks.yml",
    *(f"resources/{job}.job.yml" for job in JOBS),
    "notebooks/00_SETUP.ipynb", "notebooks/01_INGESTA_SILVER.ipynb",
    "notebooks/02_INGESTA_GOLD.ipynb", "notebooks/03_CONTROL_RETIROS.ipynb",
    "notebooks/04_TEST_GOOGLE_DRIVE.ipynb", "notebooks/05_MONITOR_GOOGLE_DRIVE.py",
    "notebooks/drive_fuente.py", "notebooks/publicacion_volume.py",
    "notebooks/retiros_snapshot.py", "notebooks/sincronizar_drive.py",
    "scripts/crear_solicitud_eliminacion.py", "scripts/historial_ingesta.py",
    "scripts/planificar_sincronizacion_drive.py", "scripts/run_retiro.py",
    "sql/crear_control_retiros_snapshot.sql", "sql/crear_tabla_solicitudes_eliminacion.sql",
)
PREFIJO = rf"(?P<catalogo>\{{(?:CATALOGO(?:_DESTINO)?|retiros\.CATALOGO)\}}|\b{CATALOGO_BASE}\b)"
NOMBRE_UC = re.compile(
    PREFIJO + r"(?:(?P<sep>[./])(?P<esquema>bronze|silver|gold|auditoria)"
    r"(?:(?P<sep_vol>[./])(?P<volume>data_input|checkpoints)\b)?(?![\w]))?"
)
IDENTIFICADOR = r"[a-z][a-z0-9_]{0,62}"
ALIAS = r"[a-z][a-z0-9_-]{0,62}"


def nombre(valor, patron, campo):
    if not isinstance(valor, str) or not re.fullmatch(patron, valor):
        raise ValueError(f"{campo} debe ser un nombre simple en minúsculas.")
    return valor


def validar(config):
    campos = {"workspace_host", "perfil", "bundle", "catalogo", "esquemas", "volumes", "conexion_drive", "jobs"}
    if not isinstance(config, dict) or config.keys() != campos:
        raise ValueError("Usa exactamente las claves de config/completa.example.json.")
    host = config["workspace_host"]
    if not isinstance(host, str) or not re.fullmatch(
        r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}", host
    ) or urlsplit(host).hostname.endswith(".invalid"):
        raise ValueError("workspace_host debe ser la URL HTTPS de un Workspace propio, sin ruta ni parámetros.")
    for campo in ("perfil", "bundle", "conexion_drive"):
        nombre(config[campo], ALIAS, campo)
    if nombre(config["catalogo"], IDENTIFICADOR, "catalogo") == "creditos_mivivienda":
        raise ValueError("El nombre creditos_mivivienda está reservado por los notebooks.")
    for grupo, claves in (("esquemas", ESQUEMAS), ("volumes", VOLUMES), ("jobs", JOBS)):
        mapeo = config[grupo]
        if not isinstance(mapeo, dict) or mapeo.keys() != set(claves):
            raise ValueError(f"{grupo} requiere estas claves: {', '.join(claves)}.")
        mapeo_validado = [nombre(mapeo[k], ALIAS if grupo == "jobs" else IDENTIFICADOR, f"{grupo}.{k}") for k in claves]
        if len(set(mapeo_validado)) != len(mapeo_validado):
            raise ValueError(f"Los nombres de {grupo} deben ser distintos.")


def reemplazar_uno(texto, anterior, nuevo):
    if texto.count(anterior) != 1:
        raise ValueError(f"Actualiza el preparador porque cambió la plantilla: {anterior!r}.")
    return texto.replace(anterior, nuevo)


def nombres_uc(texto, cfg):
    def reemplazar(m):
        catalogo = m["catalogo"] if m["catalogo"].startswith("{") else cfg["catalogo"]
        esquema = m["sep"] + cfg["esquemas"][m["esquema"]] if m["esquema"] else ""
        volume = m["sep_vol"] + cfg["volumes"][m["volume"]] if m["volume"] else ""
        return catalogo + esquema + volume
    return NOMBRE_UC.sub(reemplazar, texto)


def personalizar_notebook(ruta, texto, cfg):
    notebook = json.loads(texto)
    metadata = notebook["metadata"].get("application/vnd.databricks.v1+notebook", {})
    widget = metadata.get("widgets", {}).get("catalogo", {})
    if widget.get("currentValue") == CATALOGO_BASE:
        widget["currentValue"] = cfg["catalogo"]
    for clave in ("typedWidgetInfo", "widgetInfo"):
        definicion = widget.get(clave, {})
        if definicion.get("defaultValue") == CATALOGO_BASE:
            definicion["defaultValue"] = cfg["catalogo"]
    for celda in notebook["cells"]:
        fuente = nombres_uc("".join(celda["source"]), cfg)
        if fuente.startswith("%sql\n"):
            fuente = re.sub(r"(?<![\w.])(bronze|silver|gold|auditoria)\.(?=[a-z_])",
                            lambda m: f"{cfg['catalogo']}.{cfg['esquemas'][m[1]]}.", fuente)
        if ruta.name == "00_SETUP.ipynb":
            esquemas = 'for esquema in ("bronze", "silver", "gold", "auditoria"):'
            nuevos = ", ".join(json.dumps(cfg["esquemas"][k]) for k in ESQUEMAS)
            fuente = fuente.replace(esquemas, f"for esquema in ({nuevos}):")
            if "tablas_requeridas = {" in fuente:
                fuente = re.sub(r'(?m)^(    )"(bronze|silver|gold|auditoria)": (\{)',
                                lambda m: f'{m[1]}"{cfg["esquemas"][m[2]]}": {m[3]}', fuente)
        if ruta.name == "04_TEST_GOOGLE_DRIVE.ipynb" and celda["cell_type"] == "markdown":
            fuente = fuente.replace("drive-creditos-ejemplo", cfg["conexion_drive"])
        celda["source"] = fuente.splitlines(keepends=True)
    return json.dumps(notebook, ensure_ascii=False, indent=1) + "\n"


def personalizar(ruta, texto, cfg):
    ruta = Path(ruta)
    if ruta.name == "databricks.yml":
        for anterior, nuevo in (
            ("name: fondo-mivivienda-analytics", f"name: {json.dumps(cfg['bundle'])}"),
            ("https://workspace-publicacion.invalid", cfg["workspace_host"]),
            ("profile: workspace-ejemplo", f"profile: {json.dumps(cfg['perfil'])}"),
        ):
            texto = reemplazar_uno(texto, anterior, nuevo)
        return texto
    if ruta.suffix == ".yml":
        base = {"medallion": "fondo-mivivienda-medallion", "monitor_drive": "fondo-mivivienda-monitor-drive"}
        job = ruta.name.removesuffix(".job.yml")
        return reemplazar_uno(texto, f"name: {base[job]}", f"name: {json.dumps(cfg['jobs'][job])}")
    if ruta.suffix == ".ipynb":
        return personalizar_notebook(ruta, texto, cfg)
    texto = nombres_uc(texto, cfg)
    if ruta.name == "drive_fuente.py":
        texto = reemplazar_uno(texto, '"drive-creditos-ejemplo"', json.dumps(cfg["conexion_drive"]))
    if ruta.name == "crear_solicitud_eliminacion.py":
        texto = reemplazar_uno(texto, '"workspace-ejemplo"', json.dumps(cfg["perfil"]))
    return texto


def aprovisionamiento(cfg):
    catalogo = cfg["catalogo"]
    bronze = cfg["esquemas"]["bronze"]
    return "\n".join([
        f"CREATE CATALOG IF NOT EXISTS {catalogo};",
        *(f"CREATE SCHEMA IF NOT EXISTS {catalogo}.{cfg['esquemas'][k]};" for k in ESQUEMAS),
        *(f"CREATE VOLUME IF NOT EXISTS {catalogo}.{bronze}.{cfg['volumes'][k]};" for k in VOLUMES),
        "",
    ])


def preparar(cfg, raiz_local, salida):
    validar(cfg)
    nombre(salida, ALIAS, "salida")
    destino = raiz_local / salida
    if raiz_local.is_symlink() or raiz_local.is_junction():
        raise ValueError("La raíz de salida debe ser un directorio local ordinario.")
    if destino.exists() or destino.is_symlink():
        raise FileExistsError("La salida ya existe. Elige otro nombre con --salida.")
    raiz_local.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="preparar-", dir=raiz_local) as temporal:
        carpeta = Path(temporal) / "bundle"
        for rel in ARCHIVOS:
            archivo = carpeta / rel
            archivo.parent.mkdir(parents=True, exist_ok=True)
            texto = (ROOT / rel).read_text(encoding="utf-8-sig")
            archivo.write_text(personalizar(rel, texto, cfg), encoding="utf-8", newline="\n")
        (carpeta / "sql" / "aprovisionar.sql").write_text(aprovisionamiento(cfg), encoding="utf-8", newline="\n")
        carpeta.rename(destino)
    return destino


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path, help="JSON privado con nombres y Workspace propios.")
    parser.add_argument("--salida", default="completa", help="Nombre de la carpeta generada dentro de .local/.")
    args = parser.parse_args()
    try:
        cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
        destino = preparar(cfg, ROOT / ".local", args.salida)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Bundle preparado en {destino.relative_to(ROOT).as_posix()}")
    print(f"Ruta de carga: dbfs:/Volumes/{cfg['catalogo']}/{cfg['esquemas']['bronze']}/{cfg['volumes']['data_input']}/incoming")


if __name__ == "__main__":
    main()

"""Planificación local. Las entradas representan evidencias, sin acceso a servicios."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Decision:
    ruta_canonica: str
    sha256: str
    estado: str
    accion: str


def permite_reusar_sha256(actual, anterior):
    """Compara revisiones de Drive. El SHA previo debe venir de bytes ya verificados."""
    if not anterior or not re.fullmatch(r"[0-9a-f]{64}", anterior.get("sha256") or ""):
        return False
    campos = ("id_drive", "version", "bytes")
    return all(actual.get(campo) and actual[campo] == anterior.get(campo) for campo in campos)


def planificar(observados, anterior, publicados, exclusiones, *, listado_completo):
    """Entradas ruta relativa → SHA-256. 'publicados' requiere conciliación Medallion.

    El historial de Drive y los recibos de publicación tienen vidas independientes.
    Las exclusiones usan las claves de retiros_snapshot.cargar_exclusiones.
    """
    if not listado_completo:
        raise ValueError("Se requiere un listado completo de la carpeta.")

    huellas = [*observados.values(), *anterior.values(), *publicados.values(), *(sha for _, sha in exclusiones)]
    if any(not re.fullmatch(r"[0-9a-f]{64}", sha or "") for sha in huellas):
        raise ValueError("Se requieren huellas SHA-256 completas y verificadas.")

    rutas_por_nombre = {}
    for ruta in {*anterior, *publicados, *(ruta for ruta, _ in exclusiones), *observados}:
        carpeta, _, nombre = ruta.partition("/")
        if (
            carpeta not in {"creditos_comma", "creditos_semicolon", "ubigeo"}
            or not nombre.lower().endswith(".csv")
            or nombre.startswith((".", "_", "~"))
            or any(c in nombre for c in "/\\:")
            or not nombre.isprintable()
            or (carpeta == "ubigeo") != (nombre.casefold() == "lista_ubigeos_inei.csv")
        ):
            raise ValueError(f"Ruta canónica inválida: {ruta}.")
        rutas = rutas_por_nombre.setdefault(nombre.casefold(), set())
        rutas.add(ruta)

    decisiones = []
    for ruta, sha in sorted(observados.items()):
        previo = anterior.get(ruta)
        estado = "NUEVO" if previo is None else "SIN_CAMBIOS" if previo == sha else "MODIFICADO"
        nombre = ruta.partition("/")[2].casefold()
        if (ruta, sha) in exclusiones:
            accion = "REINGESTA_BLOQUEADA"
        elif len(rutas_por_nombre[nombre]) > 1:
            accion = "REVISAR_RUTA"
        elif publicados.get(ruta) == sha:
            accion = "NO_HACER_NADA"
        else:
            accion = "PREPARAR"
        decisiones.append(Decision(ruta, sha, estado, accion))

    for ruta in sorted(anterior.keys() - observados.keys()):
        decisiones.append(Decision(ruta, anterior[ruta], "AUSENTE_EN_DRIVE", "REPORTAR"))
    return decisiones

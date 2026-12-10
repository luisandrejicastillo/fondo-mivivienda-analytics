"""Publicación de una versión y verificación de la lectura que usa el pipeline."""

import hashlib
from time import sleep

from databricks.sdk.errors import NotFound


REINTENTOS_LECTURA = (0.25, 0.5, 1.0)
SIN_ANTERIOR = object()


class IntegridadNoConfirmada(ValueError):
    pass


def huella(flujo):
    digest = hashlib.sha256()
    total = 0
    for bloque in iter(lambda: flujo.read(1024 * 1024), b""):
        total += len(bloque)
        digest.update(bloque)
    return total, digest.hexdigest()


def leer_volume(ruta):
    antes = ruta.stat()
    with ruta.open("rb") as flujo:
        medida = huella(flujo)
    despues = ruta.stat()
    if not medida[0] == antes.st_size == despues.st_size or antes.st_mtime_ns != despues.st_mtime_ns:
        raise OSError("Cambió el archivo durante la lectura del Volume.")
    return medida


def leer_api(files, ruta):
    with files.download(ruta.as_posix()).contents as flujo:
        return huella(flujo)


def describir(medida):
    if medida is None:
        return {"estado": "AUSENTE"}
    return {"estado": "LEIDO", "bytes": medida[0], "sha256": medida[1]}


def medir(lectura):
    # Un error distinto de 404 no acredita que el archivo esté ausente.
    try:
        return describir(lectura())
    except (FileNotFoundError, NotFound):
        return describir(None)
    except Exception as error:
        return {"estado": "ERROR", "tipo": type(error).__name__}


def verificar(files, ruta, esperado, *, auditar, fase, anterior=SIN_ANTERIOR,
              confirmar_api=False, error_carga=None):
    nuevo = describir(esperado)
    volume = medir(lambda: leer_volume(ruta))
    api = None
    if confirmar_api or volume != nuevo:
        api = medir(lambda: leer_api(files, ruta))
    intentos = [{"intento": 1, "volume": volume, "api": api}]
    if api == nuevo and volume != nuevo:
        for espera in REINTENTOS_LECTURA:
            sleep(espera)
            volume = medir(lambda: leer_volume(ruta))
            intentos.append({"intento": len(intentos) + 1, "volume": volume, "api": None})
            if volume == nuevo:
                break

    if volume == nuevo and (api is None or api == nuevo):
        decision = "VERIFICADO"
    elif anterior is not SIN_ANTERIOR and volume == api == describir(anterior):
        decision = "VERSION_ANTERIOR_CONFIRMADA"
    else:
        decision = "BLOQUEAR"
    detalle = {"ruta": ruta.as_posix(), "fase": fase, "esperado": nuevo,
               "decision": decision, "intentos": intentos}
    if anterior is not SIN_ANTERIOR:
        detalle["anterior"] = describir(anterior)
    if error_carga is not None:
        detalle["error_carga"] = error_carga
    if api is not None or fase != "ANTES_DE_CARGAR":
        auditar(detalle)
    if decision == "BLOQUEAR":
        raise IntegridadNoConfirmada(
            f"No se confirmó la integridad de {ruta.name} en {fase}. Consulta la auditoría de verificación."
        )
    return decision == "VERIFICADO"


def publicar(files, ruta, esperado, *, cargar, anterior, auditar, diagnosticar_carga=None):
    if verificar(files, ruta, esperado, auditar=auditar, fase="ANTES_DE_CARGAR",
                 anterior=anterior, confirmar_api=anterior is not None):
        return
    error_carga = None
    try:
        cargar()
    except Exception as error:
        error_carga = {"tipo": type(error).__name__}
        if diagnosticar_carga is not None:
            try:
                error_carga.update(diagnosticar_carga(error))
            except Exception:
                pass
    verificar(files, ruta, esperado, auditar=auditar, fase="DESPUES_DE_CARGAR",
              confirmar_api=error_carga is not None, error_carga=error_carga)

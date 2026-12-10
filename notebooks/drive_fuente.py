"""Lectura binaria y prevalidación compartidas por el diagnóstico y el monitor."""
import csv
import hashlib
import io
import re
import unicodedata
from urllib.parse import unquote, urlsplit

CONEXION = "drive-creditos-ejemplo"
MAESTRO_INEI = "Lista_Ubigeos_INEI.csv"
ARCHIVOS_ESPERADOS = tuple(f"Data_NCMV_{anio}.csv" for anio in range(2018, 2025)) + (MAESTRO_INEI,)
COLUMNAS_CREDITOS = {
    "fecha_desembolso", "producto", "departamento", "provincia", "distrito",
    "ubigeo", "ifi", "tipo_ifi", "monto_credito", "monto_cuota_inicial",
    "plazos", "tasa", "monto_valor_vivienda", "fecha_corte",
}
COLUMNAS_UBIGEO = {"ubigeo", "departamento", "provincia", "distrito"}
MAX_BYTES = 16 * 1024 * 1024


def normalizar_columna(nombre):
    texto = unicodedata.normalize("NFKD", nombre.strip().lstrip("\ufeff"))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", texto.strip().lower()).strip("_")


def validar_csv(nombre, contenido):
    if not 0 < len(contenido) <= MAX_BYTES:
        raise ValueError(f"{nombre}: tamaño fuera del límite de la prueba.")

    ubicacion = nombre.casefold() == MAESTRO_INEI.casefold()
    esperadas = COLUMNAS_UBIGEO if ubicacion else COLUMNAS_CREDITOS
    texto = contenido.decode("utf-8-sig")
    primera_linea = io.StringIO(texto, newline="").readline()
    candidatos = []
    for separador, carpeta in ((",", "creditos_comma"), (";", "creditos_semicolon")):
        try:
            campos = next(csv.reader([primera_linea], delimiter=separador, strict=True), [])
        except csv.Error:
            continue
        columnas = [normalizar_columna(campo) for campo in campos]
        if len(columnas) == len(esperadas) and set(columnas) == esperadas:
            candidatos.append((separador, carpeta, columnas))

    if len(candidatos) != 1 or (ubicacion and candidatos[0][0] != ";"):
        raise ValueError(f"{nombre}: cabecera o delimitador incompatible con SETUP.")

    separador, carpeta, columnas = candidatos[0]
    lector = csv.reader(io.StringIO(texto, newline=""), delimiter=separador, strict=True)
    next(lector)
    filas = 0
    for fila in lector:
        if not fila:
            continue
        if len(fila) != len(columnas):
            raise ValueError(f"{nombre}: registro con {len(fila)} campos en la línea {lector.line_num}.")
        if any(campo.strip() for campo in fila):
            filas += 1
    if not filas:
        raise ValueError(f"{nombre}: no contiene filas de datos.")

    return {
        "archivo": nombre,
        "ruta_canonica_relativa": f"{'ubigeo' if ubicacion else carpeta}/{nombre}",
        "delimitador": separador,
        "esquema": {columna: "string" for columna in columnas},
        "filas": filas,
        "bytes": len(contenido),
        "sha256": hashlib.sha256(contenido).hexdigest(),
    }


def id_carpeta_drive(url_carpeta):
    url = urlsplit(url_carpeta)
    coincidencia = re.fullmatch(r"/drive/(?:u/[0-9]+/)?folders/([A-Za-z0-9_-]+)/?", url.path)
    if url.scheme != "https" or url.netloc.lower() != "drive.google.com" or not coincidencia:
        raise ValueError("Introduce una URL HTTPS de carpeta de Google Drive.")
    return coincidencia[1]


def leer_binario(spark, url_drive):
    return spark.read.format("binaryFile").option("databricks.connection", CONEXION).load(url_drive)


def listar_csv(spark, url_drive, alcance):
    listado = (
        spark.read.format("binaryFile")
        .option("databricks.connection", CONEXION)
        .option("recursiveFileLookup", True)
        .option("pathGlobFilter", "*.csv")
        .load(url_drive)
        .selectExpr(
            "_metadata.file_name AS nombre",
            "_metadata.file_path AS ruta",
            "length AS bytes",
            "_gdrive_metadata.id AS id_drive",
            "_gdrive_metadata.parent_id AS id_padre",
            "_gdrive_metadata.version AS version",
            "_gdrive_metadata.md5_checksum AS md5",
            "_gdrive_metadata.web_url AS url_archivo",
        )
        .take(101)
    )
    if len(listado) > 100:
        raise ValueError(f"Más de 100 CSV visibles en {alcance}. El listado no es concluyente.")
    return listado


def descargar_csv(spark, meta):
    url_archivo = urlsplit(meta.url_archivo or "")
    if (
        not meta.id_drive
        or not (meta.version or meta.md5)
        or url_archivo.scheme != "https"
        or url_archivo.netloc.lower() != "drive.google.com"
        or not 0 < meta.bytes <= MAX_BYTES
    ):
        raise ValueError("Metadatos insuficientes o tamaño fuera del límite de la prueba.")

    resultados = (
        leer_binario(spark, meta.url_archivo)
        .selectExpr("content", "_gdrive_metadata.id AS id_drive", "_gdrive_metadata.version AS version")
        .take(2)
    )
    if len(resultados) != 1:
        raise ValueError("La URL individual debe devolver exactamente un archivo.")

    registro = resultados[0]
    contenido = registro.content
    if registro.id_drive != meta.id_drive or registro.version != meta.version or len(contenido) != meta.bytes:
        raise ValueError("El archivo difiere del listado de metadatos. Repite el listado.")
    if meta.md5 and hashlib.md5(contenido, usedforsecurity=False).hexdigest() != meta.md5.lower():
        raise ValueError("El contenido difiere del checksum de Drive. Repite el listado.")

    return contenido

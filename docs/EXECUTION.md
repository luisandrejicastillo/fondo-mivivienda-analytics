# Guía de reproducción de Fondo MIVIVIENDA Analytics

Este recorrido parte de un clon limpio y reproduce la modalidad COMPLETA con PowerShell en Windows. Usa la misma terminal para conservar las variables de los ejemplos. Si solo quieres comprobar los contratos de los CSV y la planificación local, sigue la [guía DEMO](DEMO.md). Para consultar el flujo y las responsabilidades de los componentes, abre [Arquitectura](ARCHITECTURE.md).

## Etapa 1. Requisitos previos

| Requisito | Alcance |
|---|---|
| Windows y PowerShell | Entorno utilizado para los comandos de esta guía. |
| Git, Python 3.12 y `uv` | Necesarios para clonar, instalar las dependencias fijadas y preparar COMPLETA. La DEMO básica puede ejecutarse solo con Python 3.12. |
| Databricks CLI y cuenta con acceso a un Workspace | Necesarios para COMPLETA. Usa un Workspace de pruebas con Unity Catalog y cómputo compatible. |
| SQL Warehouse | Usa uno disponible o solicita al administrador que aprovisione uno de pruebas. La identidad operadora necesita permiso para usarlo y para crear los objetos indicados en la etapa 6. |
| Google Drive | Necesario para el monitor y los cuatro ensayos. Usa una cuenta con acceso a las carpetas de prueba, posibilidad de editar el CSV sintético y una conexión OAuth de solo lectura para Databricks. |
| VS Code y Codex | Opcionales. VS Code facilita la edición y Codex puede automatizar comandos, verificaciones y recopilación de evidencias dentro del alcance autorizado. |

Consulta la [instalación local](INSTALLATION.md#herramientas) para instalar Git, `uv` y Databricks CLI. La [guía de seguridad](SECURITY.md#permisos-por-responsabilidad) detalla los permisos del operador y las identidades de ejecución de los Jobs.

## Etapa 2. Clonar el repositorio

Abre PowerShell en la carpeta donde quieras guardar el proyecto y usa un destino nuevo o vacío.

```powershell
git clone --branch main https://github.com/luisandrejicastillo/fondo-mivivienda-analytics.git
if ($LASTEXITCODE -ne 0) { throw 'Falló la clonación' }
Set-Location -LiteralPath fondo-mivivienda-analytics -ErrorAction Stop
$RaizProyecto = (Get-Location).Path
git status --short --branch
git log -1 --oneline
git ls-files
```

Comprueba que estás en `main`, que el árbol de trabajo está limpio y que el clon contiene `databricks.yml`, `uv.lock`, `config/`, `data/`, `docs/`, `notebooks/`, `resources/`, `scripts/`, `sql/` y `tests/`.

## Etapa 3. Preparar el entorno local

Desde la raíz, instala el intérprete y las dependencias bloqueadas. `uv sync` crea `.venv/` e instala el grupo de desarrollo, que incluye Databricks Connect. En VS Code puedes seleccionar el intérprete de `.venv` para ejecutar celdas o scripts locales.

```powershell
uv python install 3.12 --no-bin
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación de Python' }
uv sync --locked --python 3.12
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación de dependencias' }
uv run --locked python --version
uv --version
databricks --version
$Python = Join-Path $RaizProyecto '.venv/Scripts/python.exe'
uv run --locked python -B -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Fallaron las pruebas locales' }
```

Comprueba que el intérprete es Python 3.12 y que la suite termina correctamente. La variante básica puede omitir la integración Delta local. Para incluirla, usa las versiones de [CONTRIBUTING.md](../CONTRIBUTING.md#pruebas-locales).

Prepara los archivos privados del entorno. En un clon limpio se copian a partir de los ejemplos versionados.

```powershell
New-Item -ItemType Directory -Path .local -Force | Out-Null
if (!(Test-Path -LiteralPath .local/completa.json)) {
    Copy-Item -LiteralPath config/completa.example.json -Destination .local/completa.json
}
if (!(Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
git check-ignore .local/completa.json .env .venv/
```

Guarda los enlaces autorizados en `.env` y los parámetros de infraestructura en `.local/completa.json`. Carga las variables del Bundle después de rellenar los archivos, como indica la etapa siguiente.

## Etapa 4. Configurar Databricks y Google Drive

### Perfil, catálogo y Bundle

Conserva las claves de [`config/completa.example.json`](../config/completa.example.json). Rellena `workspace_host` y `perfil` con tu host y alias. Elige un nombre de Bundle estable, un catálogo de pruebas y nombres físicos para los esquemas y Volumes. La guía de [Configuración](CONFIGURATION.md#preparar-completa) describe cada campo.

| Origen | Función |
|---|---|
| `config/completa.example.json` | Ejemplo que contiene `catalogo: creditos_demo_lab` y nombres de muestra para esquemas, Volumes y Jobs. |
| Notebooks, SQL y utilidades de plantilla | `creditos_uc_ejemplo` es la referencia base que el preparador sustituye al generar los archivos. En la instalación del ensayo se eligió ese mismo nombre como catálogo físico. |
| `databricks.yml` | Configura el Bundle y sus recursos. En el target `publicacion`, el host, el perfil y la ruta raíz del Workspace determinan el destino del despliegue. |
| `.local/completa.json` | Configuración efectiva. Su campo obligatorio `catalogo` determina el nombre físico que se aplica al DDL, los notebooks y las utilidades generadas. `creditos_mivivienda` está reservado y el preparador lo rechaza. |

El target es `publicacion`. Sus claves de recurso son `medallion` y `monitor_drive`, incluso cuando el JSON define otros nombres de presentación. Las variables de carpetas se pasan al Bundle con el prefijo `BUNDLE_VAR_`. Los parámetros operativos son `modo_drive` para el monitor y `accion`, `id_solicitud` y `lote_drive` para Medallion.

```powershell
$Config = Get-Content -LiteralPath .local/completa.json -Raw | ConvertFrom-Json
databricks auth login --host $Config.workspace_host --profile $Config.perfil
if ($LASTEXITCODE -ne 0) { throw 'Falló la autenticación' }
databricks current-user me --profile $Config.perfil
if ($LASTEXITCODE -ne 0) { throw 'El perfil no puede consultar el Workspace' }
databricks warehouses list --profile $Config.perfil
if ($LASTEXITCODE -ne 0) { throw 'El perfil no puede listar SQL Warehouses' }
$WarehouseId = Read-Host 'ID del SQL Warehouse autorizado para el ensayo'
```

Si el perfil ya está autenticado, comienza por `current-user me`. Comprueba que la identidad sea la esperada antes de desplegar. El operador completa el inicio de sesión OAuth si el navegador lo solicita. Codex puede preparar los archivos privados y verificar el perfil, el host y el acceso desde la CLI. [Perfil CLI](CONFIGURATION.md#workspace-y-perfil-cli)

### Conexión de Drive y carpetas

En el JSON, asigna a `conexion_drive` el nombre exacto de una conexión de Google Drive del Workspace de pruebas. Si el Workspace es nuevo y carece de conexión, el administrador autorizado debe crearla y completar el consentimiento OAuth conforme a [Configuración de Drive](CONFIGURATION.md#google-drive-y-oauth). La conexión de Databricks lee Drive. El operador usa la interfaz de Drive para subir versiones o mover el fixture donde lo indica cada caso.

Prepara una raíz de pruebas `FONDO_MIVIVIENDA_DATA` con las subcarpetas `CREDITOS_HISTORICOS` y `CATALOGOS`. Guarda en `.env` las tres URLs directas de carpeta, cada una con su propio ID. La carga de los ocho archivos en esas carpetas se verifica antes del primer sondeo, en la etapa 7.

```powershell
$Drive = Get-Content -LiteralPath .env -Raw | ConvertFrom-StringData
$env:BUNDLE_VAR_google_drive_folder_url = $Drive.BUNDLE_VAR_google_drive_folder_url
$env:BUNDLE_VAR_creditos_historicos_folder_url = $Drive.BUNDLE_VAR_creditos_historicos_folder_url
$env:BUNDLE_VAR_catalogos_folder_url = $Drive.BUNDLE_VAR_catalogos_folder_url

$SalidaCompleta = 'completa'
uv run --locked python -B scripts/preparar_completa.py --config .local/completa.json --salida $SalidaCompleta
if ($LASTEXITCODE -ne 0) { throw 'Falló la preparación del Bundle' }
$RutaBundle = Join-Path $RaizProyecto ".local/$SalidaCompleta"
Set-Location -LiteralPath $RutaBundle -ErrorAction Stop
```

Comprueba que las tres variables tengan valor antes de usar el monitor. La salida generada incluye el Bundle, los notebooks, las utilidades y `sql/aprovisionar.sql`. Si el directorio de salida ya existe, elige otro valor de `$SalidaCompleta` y vuelve a evaluar el destino remoto antes de desplegar. [Parámetros configurables](CONFIGURATION.md#parámetros-configurables)

<a name="1-validar-y-desplegar-el-bundle"></a>

## Etapa 5. Desplegar y verificar el Bundle

Desde `$RutaBundle`, valida el target, revisa el inventario del dry-run y despliega una vez confirmado el destino.

```powershell
$JsonValidacion = databricks bundle validate --strict -t publicacion --output json
if ($LASTEXITCODE -ne 0) { throw 'Falló la validación del Bundle' }
$Validacion = ($JsonValidacion -join "`n") | ConvertFrom-Json -ErrorAction Stop
$Validacion.workspace | Select-Object host, root_path, file_path
$Validacion.workspace.current_user | Select-Object userName
```

Comprueba que el host, la identidad y la raíz pertenecen al Workspace de ensayo. La validación puede preparar la ruta remota de archivos. El paso `sync --dry-run` muestra los archivos del Bundle sin sincronizarlos.

```powershell
databricks bundle sync --dry-run --full -t publicacion
if ($LASTEXITCODE -ne 0) { throw 'Falló la vista previa de sincronización' }
databricks bundle deploy -t publicacion
if ($LASTEXITCODE -ne 0) { throw 'Falló el despliegue' }
$JsonResumen = databricks bundle summary -t publicacion --output json
if ($LASTEXITCODE -ne 0) { throw 'No se pudo consultar el Bundle' }
$Resumen = ($JsonResumen -join "`n") | ConvertFrom-Json -ErrorAction Stop
$MedallionJobId = $Resumen.resources.jobs.medallion.id
$MonitorJobId = $Resumen.resources.jobs.monitor_drive.id
if (!$MonitorJobId -or !$MedallionJobId) { throw 'Faltan Jobs en el despliegue' }
$Monitor = databricks jobs get $MonitorJobId --profile $Config.perfil --output json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'No se pudo consultar el monitor' }
$Modo = $Monitor.settings.parameters | Where-Object name -eq 'modo_drive'
$Tarea = $Monitor.settings.tasks | Where-Object task_key -eq 'sondear_drive'
if ($Monitor.settings.schedule.pause_status -ne 'PAUSED' -or $Modo.default -ne 'simular' -or
    $Tarea.notebook_task.base_parameters.medallion_job_id -ne "$MedallionJobId") {
    throw 'El monitor desplegado difiere del alcance previsto'
}
databricks workspace list "$($Validacion.workspace.file_path)/notebooks" --profile $Config.perfil
```

Verifica que ambos Jobs tienen ID, que el monitor referencia al Medallion del mismo Bundle y que `pause_status` es `PAUSED` con `modo_drive=simular`. En **Jobs & Pipelines**, contrasta la secuencia `preparar → continuar → setup → silver → gold` y la tarea `cerrar`. En la ruta de archivos del Bundle, verifica los seis notebooks de `00_SETUP` a `05_MONITOR_GOOGLE_DRIVE` y compara su contenido con las copias generadas. En la ejecución comprobada, el dry-run enumeró doce archivos de código y DDL. Los CSV históricos se cargan al Volume en la etapa siguiente. [Comandos del Bundle](https://docs.databricks.com/aws/en/dev-tools/cli/bundle-commands)

<a name="2-primera-ingesta-completa"></a>

## Etapa 6. Inicializar recursos y ejecutar la primera ingesta

### Aprovisionar catálogo, esquemas y Volumes

Abre el editor SQL del Workspace, selecciona el Warehouse autorizado y ejecuta las sentencias de `$RutaBundle/sql/aprovisionar.sql`. El DDL generado crea un catálogo, cuatro esquemas del proyecto y dos Volumes administrados. Para ver las sentencias desde la terminal:

```powershell
Get-Content -LiteralPath (Join-Path $RutaBundle 'sql/aprovisionar.sql')
databricks schemas list $Config.catalogo --profile $Config.perfil
databricks volumes list $Config.catalogo $Config.esquemas.bronze --profile $Config.perfil
```

Ejecuta las dos consultas de inventario después de aplicar el DDL. Confirma los nombres físicos contra `$Config`. El DDL prepara el almacenamiento, y el SETUP integrado en el Job vuelve a acreditar esos recursos e inicializa las tablas, el inventario y las rutas de ingesta. [Unity Catalog y Volumes](CONFIGURATION.md#unity-catalog-y-volumes)

### Preparar y verificar los ocho CSV

El bloque ejecuta el validador original, crea copias privadas y verifica SHA-256 antes y después de subir cada archivo a `incoming`. Inicia con un `incoming` vacío dentro del Volume nuevo de pruebas.

```powershell
$Validador = Join-Path $RaizProyecto 'scripts/validar_datos_historicos.py'
$LoteJson = & $Python -B $Validador
if ($LASTEXITCODE -ne 0) { throw 'El lote histórico no pasó la validación' }
$Lote = ($LoteJson -join "`n") | ConvertFrom-Json -ErrorAction Stop
$Origen = Join-Path $RaizProyecto 'data/raw'
$Ensayo = Join-Path $RaizProyecto ('.local/ensayo-drive-' + [guid]::NewGuid().ToString('N'))
$Base = Join-Path $Ensayo 'base'
$Descarga = Join-Path $Ensayo 'verificacion-volume'
New-Item -ItemType Directory -Path $Base,$Descarga -ErrorAction Stop | Out-Null

$Incoming = "dbfs:/Volumes/$($Config.catalogo)/$($Config.esquemas.bronze)/$($Config.volumes.data_input)/incoming"
databricks fs mkdir $Incoming --profile $Config.perfil
if ($LASTEXITCODE -ne 0) { throw 'No se pudo preparar incoming' }
$Existentes = databricks fs ls $Incoming --profile $Config.perfil --output json
if ($LASTEXITCODE -ne 0) { throw 'No se pudo listar incoming' }
if (($Existentes -join "`n") | ConvertFrom-Json -ErrorAction Stop) { throw 'incoming contiene archivos' }

foreach ($Archivo in $Lote) {
    $Nombre = $Archivo.archivo
    $Copia = Join-Path $Base $Nombre
    $Verificada = Join-Path $Descarga $Nombre
    Copy-Item -LiteralPath (Join-Path $Origen $Nombre) -Destination $Copia -ErrorAction Stop
    if ((Get-FileHash -LiteralPath $Copia -Algorithm SHA256).Hash -ne $Archivo.sha256) {
        throw "La copia local no conserva el SHA-256 de $Nombre"
    }
    databricks fs cp $Copia "$Incoming/$Nombre" --profile $Config.perfil
    if ($LASTEXITCODE -ne 0) { throw "Falló la carga de $Nombre" }
    databricks fs cp "$Incoming/$Nombre" $Verificada --profile $Config.perfil
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $Verificada -Algorithm SHA256).Hash -ne $Archivo.sha256) {
        throw "Falló la verificación de $Nombre en el Volume"
    }
}
```

Conserva `$Base` para preparar las carpetas de Drive. Si una carga se interrumpe, vuelve a descargar y verificar el objeto existente antes de continuar con los archivos faltantes.

### Ejecutar y validar Medallion

```powershell
databricks bundle run medallion -t publicacion --params accion=ingesta
if ($LASTEXITCODE -ne 0) { throw 'Falló la ingesta histórica' }
$MedallionRunId = Read-Host 'Run ID de la ingesta histórica'
databricks jobs get-run $MedallionRunId --profile $Config.perfil --output json
& $Python -B scripts/run_retiro.py --run-id $MedallionRunId --warehouse-id $WarehouseId
```

La corrida ejecuta SETUP como parte del Job. Comprueba las seis tareas, los ocho archivos inventariados y la coincidencia de `sha256_origen` y `sha256_lab` con [`data/SHA256SUMS`](../data/SHA256SUMS). Verifica los checkpoints de `creditos_comma`, `creditos_semicolon` y `ubigeo`, las versiones Delta, las claves dimensionales y la auditoría del Run ID. [Verificación operativa](OPERATIONS.md#verificar-el-ensayo-de-drive)

Para comprobar recuentos y versiones entre casos, genera las consultas con los nombres físicos de tu instalación y ejecútalas en el editor SQL. Guarda los resultados antes y después de cada caso.

```powershell
$Tablas = @(
    "$($Config.catalogo).$($Config.esquemas.bronze).creditos_hipotecarios_raw"
    "$($Config.catalogo).$($Config.esquemas.silver).creditos_hipotecarios_delta"
    "$($Config.catalogo).$($Config.esquemas.gold).fact_creditos"
)
foreach ($Tabla in $Tablas) {
    "SELECT count(*) AS total, count_if(substring_index(_archivo_origen, '/', -1) = 'Data_NCMV_PRUEBA_NUEVO.csv') AS filas_prueba FROM $Tabla;"
    "DESCRIBE HISTORY $Tabla LIMIT 1;"
}
```

Usa el inventario y la bitácora para identificar los commits de datos del Run ID. Si las capas confirman un cambio, compara las filas históricas contra la versión Delta anterior con `EXCEPT ALL` en ambos sentidos. Compara las columnas de negocio en Bronze consolidada, porque la relectura puede renovar `_ingesta_ts`. En Silver y Gold comprueba la unicidad de `id_credito` y la integridad de las claves dimensionales de `fact_creditos`.

| Capa | Resultado comprobado |
|---|---:|
| Bronze consolidada de créditos | 83 122 filas físicas |
| Silver de créditos | 76 936 registros válidos |
| Gold, tabla de hechos | 76 936 créditos |

Bronze conserva 6 186 filas con todos los campos vacíos, presentes en los CSV de 2023 y 2024. Silver las descarta. El maestro UBIGEO sigue su propio flujo y queda fuera de estos recuentos. [Datos de entrada](../data/README.md)

<a name="3-primer-sondeo-de-drive-en-modo-completa"></a>

## Etapa 7. Reproducir los cuatro casos funcionales

Ejecuta los casos en orden sobre el mismo entorno de pruebas. Conserva `$Ensayo`, el Run ID de cada Job y las evidencias privadas bajo `.local/`. Usa los comandos desde `$RutaBundle` con las variables de etapa 4 cargadas. Mantén **PAUSED** el horario y `simular` como modo predeterminado.

El diagrama resume el sondeo de Drive, la validación de integridad y SHA-256, la preparación del lote y las rutas de aceptación, rechazo y escenarios sin envío hacia `incoming`, Auto Loader y auditoría.

![Ingesta y sincronización de archivos fuente](../.archify/image/ingesta-y-sincronización-de-archivos-fuente.png)

[Abrir diagrama interactivo de ingesta y sincronización](../.archify/diagrams/02-ingesta-sincronizacion/ingesta-sincronizacion.html)

### Preparar la línea base de Drive

**Acción manual.** En Drive, sube desde `$Base` las siete copias de créditos a `CREDITOS_HISTORICOS` y el maestro a `CATALOGOS`. Si ya están presentes, verifica que exista una sola copia por nombre y que sus bytes coincidan con el manifiesto. Mantén intactos los ocho históricos durante los ensayos.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=simular
```

El resultado inicial debe incluir ocho acciones `NO_HACER_NADA` con los SHA-256 publicados. Los estados de observación pueden ser `NUEVO` si aún no hay línea base de Drive. Con cero candidatos y el origen estable, registra la línea base mediante una corrida manual en `sincronizar`. Debe devolver `SIN_CAMBIOS_VALIDOS` sin lote ni Run ID de Medallion y escribir un evento `SONDEO`. Espera el resultado de cada corrida antes de lanzar otra.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=sincronizar
```

### Consultar el resultado del monitor

Copia el Run ID padre de la corrida recién lanzada. La salida de `sondear_drive` contiene `estado`, `decisiones` y `lote`. Consulta el Run ID de la tarea para recuperar el JSON del notebook.

```powershell
$MonitorRunId = Read-Host 'Run ID padre de monitor_drive'
$MonitorRun = databricks jobs get-run $MonitorRunId --profile $Config.perfil --output json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $MonitorRun.state.result_state -ne 'SUCCESS') {
    throw 'El sondeo no terminó correctamente'
}
$TareaMonitor = $MonitorRun.tasks | Where-Object task_key -eq 'sondear_drive'
if (!$TareaMonitor.run_id) { throw 'La tarea sondear_drive aún no tiene Run ID' }
$SalidaMonitor = databricks jobs get-run-output $TareaMonitor.run_id --profile $Config.perfil --output json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $SalidaMonitor.notebook_output.truncated -or !$SalidaMonitor.notebook_output.result) {
    throw 'Falta una salida completa del monitor'
}
$ResultadoMonitor = $SalidaMonitor.notebook_output.result | ConvertFrom-Json -ErrorAction Stop
$ResultadoMonitor.decisiones | Format-Table ruta_canonica, estado, accion, sha256
$ResultadoMonitor | Select-Object estado, lote, run_id, conciliacion_anterior
```

### Aplicar y conciliar un lote

Este procedimiento se usa para los casos 1 y 2. El monitor arma el lote con todas las decisiones `PREPARAR`. Antes de sincronizar, confirma que el caso produjo un único candidato, cuyo nombre y SHA-256 coinciden con el archivo de ensayo. Comprueba que las ocho huellas históricas y sus acciones `NO_HACER_NADA` coinciden con la base. Detente si el listado está incompleto, aparece otro candidato o hay un lote o una promoción pendiente. Mantén estables las carpetas monitoreadas mientras el monitor vuelve a listarlas.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=sincronizar
```

Consulta la salida de esa corrida. Debe indicar `ENVIADO` con el lote y el Run ID de Medallion. El monitor usa el UUID del lote como token de idempotencia y pasa `accion=ingesta` y `lote_drive`. Medallion promueve el objeto a `incoming` y ejecuta SETUP, Bronze, Silver y Gold. Espera que termine ese Run ID y revisa todas sus tareas.

```powershell
$LoteDrive = Read-Host 'UUID del lote devuelto por monitor_drive'
$MedallionRunId = Read-Host 'Run ID de Medallion devuelto por monitor_drive'
databricks jobs get-run $MedallionRunId --profile $Config.perfil --output json
& $Python -B scripts/run_retiro.py --run-id $MedallionRunId --warehouse-id $WarehouseId
```

Confirma que el lote solo publicó el archivo esperado. En SETUP verifica sus huellas de origen y destino, y los ocho históricos en `SIN_CAMBIOS / NO_HACER_NADA`. En Silver y Gold revisa el snapshot afectado y sus commits con `DESCRIBE HISTORY`. En la auditoría sigue `SONDEO`, `ENVIO`, `PROMOCION_INICIADA` y `PROMOCION_COMPLETA`. Si falla una etapa, diagnostica y repara el mismo Run ID. [Auditoría y recuperación](OPERATIONS.md#recuperación-de-publicaciones)

Antes de conciliar, verifica que el listado actual no generará otro lote. La simulación con un lote pendiente devuelve `PENDIENTE` antes de revisar cambios nuevos. El siguiente chequeo de solo lectura usa Databricks Connect y las funciones del Bundle generado. Confirma que el lote pendiente es el esperado, que la publicación acredita sus huellas y que las nueve decisiones son `SIN_CAMBIOS / NO_HACER_NADA`.

```powershell
@'
from pathlib import Path
import os
import sys
from databricks.connect import DatabricksSession

bundle, profile, lote, run_id = sys.argv[1:]
root = Path(bundle)
sys.path[:0] = [str(root / "notebooks"), str(root / "scripts")]
import sincronizar_drive as monitor

urls = {
    "FONDO_MIVIVIENDA_DATA": os.environ["BUNDLE_VAR_google_drive_folder_url"],
    "CREDITOS_HISTORICOS": os.environ["BUNDLE_VAR_creditos_historicos_folder_url"],
    "CATALOGOS": os.environ["BUNDLE_VAR_catalogos_folder_url"],
}
spark = DatabricksSession.builder.profile(profile).serverless(True).getOrCreate()
try:
    _, previo = monitor.ultimo(spark, ("SONDEO",))
    _, envio = monitor.ultimo(spark, ("ENVIO",), lote)
    if previo.get("lote") != lote or str(envio.get("medallion_run_id")) != run_id:
        raise RuntimeError("El lote remoto o el Run ID difieren del esperado")
    if monitor.ultimo(spark, ("CONCILIADO", "CANCELADO"), lote)[0]:
        raise RuntimeError("El lote ya tiene estado terminal")
    exclusiones, _ = monitor.retiros.cargar_exclusiones(spark, monitor.retiros.CATALOGO)
    vigentes = monitor.publicados(spark, exclusiones)
    ids, metadatos = monitor.listar(spark, urls)
    if ids != previo["carpetas"]:
        raise RuntimeError("Cambió el alcance de Drive")
    _, decisiones, _ = monitor.sondear(spark, metadatos, previo["observados"], vigentes, exclusiones)
    esperado = {
        item["ruta_canonica_relativa"]: item["sha256"]
        for item in previo["observados"].values()
    }
    actual = {d.ruta_canonica: d.sha256 for d in decisiones}
    if len(decisiones) != 9 or actual != esperado or any(
        (d.estado, d.accion) != ("SIN_CAMBIOS", "NO_HACER_NADA") for d in decisiones
    ):
        raise RuntimeError("El listado actual no permite conciliar sin otro candidato")
    print("Nueve archivos verificados. Cero candidatos para otro lote.")
finally:
    spark.stop()
'@ | & $Python -B - $RutaBundle $Config.perfil $LoteDrive $MedallionRunId
if ($LASTEXITCODE -ne 0) { throw 'Detén la conciliación y revisa el alcance' }
```

Con el chequeo aprobado y Drive estable, ejecuta una corrida manual en `sincronizar`. Verifica que devuelve `conciliacion_anterior.estado = CONCILIADO` para el mismo lote y Run ID, y que `lote` queda vacío. La auditoría debe registrar `CONCILIADO` y ningún envío adicional.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=sincronizar
```

### Caso 1. Incorporación de un archivo nuevo

**Objetivo y preparación.** Agregar tres créditos sintéticos con la base histórica conciliada. Copia el fixture de alta a la carpeta de ensayo y registra su SHA-256.

```powershell
$NombrePrueba = 'Data_NCMV_PRUEBA_NUEVO.csv'
$Alta = Join-Path $Ensayo $NombrePrueba
$FixtureAlta = Join-Path $RaizProyecto "tests/fixtures/$NombrePrueba"
Copy-Item -LiteralPath $FixtureAlta -Destination $Alta -ErrorAction Stop
Get-FileHash -LiteralPath $Alta -Algorithm SHA256
```

**Acción manual.** Sube `$Alta` una sola vez a `CREDITOS_HISTORICOS`. Deja el archivo allí para el Caso 2.

**Ejecución y resultado esperado.** Ejecuta `databricks bundle run monitor_drive -t publicacion --params modo_drive=simular`. Verifica `NUEVO / PREPARAR` para `creditos_comma/Data_NCMV_PRUEBA_NUEVO.csv` y que la huella coincida con la copia local. En los ocho históricos se espera `NO_HACER_NADA`. [Aplica y concilia el lote](#aplicar-y-conciliar-un-lote).

**Resultado comprobado.** SETUP copió el fixture y conservó los históricos. Bronze consolidada pasó de **83 122 a 83 125**. Silver y Gold pasaron de **76 936 a 76 939**. Los tres créditos nuevos llegaron a Gold sin claves huérfanas.

**Evidencias.** Guarda la decisión, la huella, el lote, el Run ID, el inventario, los recuentos por archivo y el checkpoint de `creditos_comma`. Compara las filas históricas con las versiones anteriores. Durante las altas y modificaciones, la implementación actual vuelve a leer los siete CSV históricos de créditos desde el Volume y reconstruye Bronze consolidada. Silver y Gold aplican el cambio al snapshot afectado. [Firma del inventario Bronze](DECISIONS.md#firma-del-inventario-bronze)

### Caso 2. Modificación de un archivo existente

**Objetivo y preparación.** Cambiar únicamente la tasa del primer crédito sintético de `8.50` a `8.51`, con tres filas y el mismo nombre. Genera una copia privada a partir de `$Alta`. El fixture versionado bajo `tests/fixtures/drive_modificado/` tiene cuatro filas y conserva `8.50` en la primera. La ejecución comprobada usó la copia de tres filas que se genera a continuación.

```powershell
$CarpetaCambio = Join-Path $Ensayo 'solo-tasa'
New-Item -ItemType Directory -Path $CarpetaCambio -ErrorAction Stop | Out-Null
$CopiaCambio = Join-Path $CarpetaCambio $NombrePrueba
@'
import csv
import io
import sys
from pathlib import Path

origen, destino = map(Path, sys.argv[1:])
base = origen.read_bytes()
anterior = b",180,8.50,150000.00,"
nuevo = b",180,8.51,150000.00,"
if base.count(anterior) != 1:
    raise ValueError("La tasa esperada debe identificarse una sola vez")
cambio = base.replace(anterior, nuevo, 1)

def leer(contenido):
    return list(csv.DictReader(io.StringIO(contenido.decode("utf-8-sig"), newline="")))

antes, despues = leer(base), leer(cambio)
if len(antes) != 3 or len(despues) != 3 or antes[1:] != despues[1:]:
    raise ValueError("Se deben conservar los tres registros")
primero = antes[0]
if (primero["FECHA_DESEMBOLSO"], primero["UBIGEO"], primero["TASA"]) != ("20261103", "150101", "8.50"):
    raise ValueError("El primer registro no coincide con el fixture")
if despues[0] != {**primero, "TASA": "8.51"}:
    raise ValueError("Debe cambiar exclusivamente TASA")
with destino.open("xb") as salida:
    salida.write(cambio)
'@ | & $Python -B - $Alta $CopiaCambio
if ($LASTEXITCODE -ne 0) { throw 'No se pudo generar la versión de ensayo' }
Get-FileHash -LiteralPath $Alta,$CopiaCambio -Algorithm SHA256
```

**Acción manual.** En el CSV existente de Drive, usa **Información del archivo → Gestionar versiones → Subir nueva versión** y selecciona `$CopiaCambio`. Confirma que el archivo conserva su ID y nombre y que hay una sola entrada en la carpeta. [Gestionar versiones en Drive](https://support.google.com/drive/answer/2409045?hl=es)

**Ejecución y resultado esperado.** Ejecuta el monitor manual en `simular`. Verifica `MODIFICADO / PREPARAR` solo para el fixture, el SHA-256 de la copia y las ocho decisiones `NO_HACER_NADA`. [Aplica y concilia el lote](#aplicar-y-conciliar-un-lote). En SETUP se espera `MODIFICADO / SOBRESCRIBIR` para el fixture.

**Resultado comprobado.** Bronze, Silver y Gold conservaron los totales **83 125**, **76 939** y **76 939**, respectivamente. Silver y Gold registraron tres bajas y tres altas del mismo snapshot, sin duplicados. La tasa del registro del 03/11/2026, UBIGEO `150101`, llegó a Gold como `8.51`. Las otras dos tasas y las claves dimensionales conservaron sus valores. Los tres IDs técnicos del snapshot fueron reasignados.

**Evidencias.** Guarda las huellas anterior y nueva, la comprobación del ID de Drive, el inventario, el lote y los Run IDs. Documenta la comparación de filas y el CDF, y verifica los recuentos, las claves y los checkpoints antes y después.

### Caso 3. Archivos sin cambios

**Objetivo y preparación.** Comprobar el comportamiento del monitor con los nueve archivos ya publicados y el Caso 2 conciliado. Registra los últimos Run IDs de Medallion, los conteos, las versiones Delta, los checkpoints, las huellas canónicas y los eventos de auditoría.

**Acción del operador.** Mantén Drive estable durante el ensayo. Ejecuta el monitor de forma manual en simulación.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=simular
databricks jobs list-runs --job-id $MedallionJobId --profile $Config.perfil --output json
```

**Resultado esperado y comprobado.** El sondeo devolvió `SIN_CAMBIOS_VALIDOS` y nueve decisiones `SIN_CAMBIOS / NO_HACER_NADA` con las mismas huellas del Caso 2. Hubo cero lotes, cero sincronizaciones y cero ejecuciones de Medallion. Bronze conservó **83 125** filas y Silver y Gold **76 939** cada una.

**Evidencias.** Compara el historial de Medallion, `DESCRIBE HISTORY`, los conteos, las rutas canónicas y los checkpoints contra la captura anterior. El ensayo comprobado conservó también los registros de auditoría, sin eventos nuevos de envío o promoción.

### Caso 4. Retiro del archivo de prueba

**Objetivo y preparación.** Detectar primero la ausencia en Drive y después retirar la publicación de los tres créditos sintéticos mediante la solicitud de baja del proyecto. Confirma que no existan lotes o promociones pendientes, que las tres capas tengan tres filas del fixture y que su copia canónica coincida con la huella del Caso 2. Registra las versiones Delta, recuentos y checkpoints previos.

**Acción manual.** Selecciona el fixture existente en `CREDITOS_HISTORICOS` y usa **Organizar → Mover** para llevarlo a una carpeta de ensayo fuera de `FONDO_MIVIVIENDA_DATA`. Conserva su nombre, contenido e ID. Mantén los ocho históricos en sus ubicaciones. [Mover archivos en Drive](https://support.google.com/drive/answer/2375091?hl=es)

**Detectar y registrar la ausencia.** Ejecuta primero `simular` y comprueba que el listado esté completo, que los ocho históricos sigan en `NO_HACER_NADA` y que solo el fixture devuelva `AUSENTE_EN_DRIVE / REPORTAR`. Con cero candidatos, ejecuta `sincronizar` para registrar el `SONDEO` de ausencia.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=simular
```

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=sincronizar
```

El resultado comprobado fue `SIN_CAMBIOS_VALIDOS`, con lote vacío y sin `ENVIO` ni cambios en las tres capas. El monitor registra la ausencia. La baja de datos ocurre mediante la solicitud de retiro que se ejecuta a continuación.

**Registrar y aprobar el retiro.** En una instalación nueva, inicializa las tablas de solicitudes y de control. La aprobación puede ser realizada por el operador autorizado a través del Job. Codex puede automatizar estos pasos cuando la ruta, la huella y el retiro han sido autorizados.

```powershell
& $Python -B scripts/crear_solicitud_eliminacion.py --inicializar --warehouse-id $WarehouseId
if ($LASTEXITCODE -ne 0) { throw 'Falló la inicialización de solicitudes' }
& $Python -B scripts/crear_solicitud_eliminacion.py --validar --warehouse-id $WarehouseId
if ($LASTEXITCODE -ne 0) { throw 'El contrato de solicitudes no es válido' }
databricks bundle run medallion -t publicacion --params accion=inicializar_control
if ($LASTEXITCODE -ne 0) { throw 'Falló la inicialización del control de retiros' }
```

Ejecuta el generador interactivo y selecciona exclusivamente `creditos_comma/Data_NCMV_PRUEBA_NUEVO.csv`. Comprueba que el SHA-256 coincide con `$CopiaCambio` antes de confirmar. Registra el motivo y copia el UUID emitido.

```powershell
& $Python -B scripts/crear_solicitud_eliminacion.py --warehouse-id $WarehouseId
if ($LASTEXITCODE -ne 0) { throw 'No se confirmó la solicitud' }
$Solicitud = Read-Host 'UUID de la solicitud del fixture'
databricks bundle run medallion -t publicacion --params "accion=aprobar,id_solicitud=$Solicitud"
if ($LASTEXITCODE -ne 0) { throw 'Falló la aprobación del retiro' }
```

Comprueba el evento `APROBADA` para la ruta y huella correctas. La solicitud conserva el estado `PENDIENTE` tras aprobarse. El Job de aprobación omite la rama de datos. Procesa el retiro solo después de comprobar esa aprobación. [Control de retiros](OPERATIONS.md#control-de-retiros)

```powershell
& $Python -B scripts/run_retiro.py --id-solicitud $Solicitud --warehouse-id $WarehouseId
```

**Resultado esperado y comprobado.** Medallion activa la exclusión por ruta y SHA-256. SETUP confirma el alcance. El paso Silver aplica las bajas en Bronze consolidada y Silver sin ejecutar Auto Loader. Gold verifica el CDF de Silver y retira los tres hechos. `cerrar` verifica las versiones y recuentos, y deja la solicitud en `COMPLETADA`. Bronze pasó de **83 125 a 83 122**, y Silver y Gold de **76 939 a 76 936**. El CSV canónico, el staging crudo, los checkpoints, las dimensiones y los ocho históricos se conservaron.

**Evidencias.** Guarda el sondeo de ausencia, el UUID de solicitud, el Run ID del retiro, los eventos `EXCLUSION_ACTIVA` y `CIERRE_VERIFICADO` y la comparación antes y después. Verifica tres bajas para el mismo archivo en el CDF y cero filas del fixture en las tres tablas publicadas. La conciliación de este caso es el cierre de la solicitud de retiro. El sondeo de ausencia carece de lote Drive.

## Etapa 8. Operación y seguridad

- El monitor se distribuye en `PAUSED` y con `modo_drive=simular`. Su horario está definido cada seis horas en `America/Lima`. Las ejecuciones de la guía son manuales. Mantén pausado el horario durante el ensayo.
- `simular` devuelve decisiones y conserva la línea base existente. `sincronizar` registra el sondeo, y cuando encuentra candidatos prepara un lote y puede enviar Medallion. El parámetro `--params modo_drive=...` se aplica a la corrida manual.
- Verifica el listado completo, la ruta y el SHA-256 antes de aplicar cambios. Comprueba las decisiones de todo el listado, incluidas las que no requieren acción. La sincronización y la conciliación vuelven a listar Drive.
- Mantén las mutaciones del ensayo sobre el fixture. Conserva las copias de los ocho históricos, las rutas canónicas y los checkpoints. El operador de Drive necesita permisos sobre el fixture y la carpeta de ensayo. La identidad de Databricks usa la conexión de solo lectura.
- Conserva resultados en `.local/` y protege los perfiles, URLs privadas, credenciales y salidas de Jobs. Comprueba el `Run as` y el horario tras desplegar. La activación de un horario recurrente requiere revisar permisos, concurrencia y alcance en el Workspace. [Seguridad](SECURITY.md) · [Operación](OPERATIONS.md)

## Etapa 9. Solución de problemas

| Síntoma | Qué comprobar |
|---|---|
| `python` selecciona otra versión o faltan dependencias | Ejecuta con `uv run --locked` o con el intérprete de `.venv`. Comprueba Python 3.12 y repite `uv sync --locked --python 3.12`. [Instalación](INSTALLATION.md#clonar-y-preparar-python) |
| La CLI no autentica o apunta a otro host | Revisa `workspace_host` y `perfil` en el JSON privado. Confirma la identidad con `databricks current-user me` y el perfil de la instalación. [Configuración del perfil](CONFIGURATION.md#workspace-y-perfil-cli) |
| Aparece un catálogo de ejemplo o falta un esquema o Volume | Revisa `catalogo` y los nombres físicos del JSON. Contrástalos con `sql/aprovisionar.sql` y con las rutas del Bundle generado. [Unity Catalog y Volumes](CONFIGURATION.md#unity-catalog-y-volumes) |
| Falla `bundle validate` o faltan notebooks publicados | Ejecuta desde `$RutaBundle` y confirma target, perfil, variables y permisos. Revisa la salida de `sync --dry-run --full` antes de desplegar. |
| `CONNECTION_NOT_FOUND` o listado incompleto de Drive | Revisa el nombre exacto de `conexion_drive`, permisos del `Run as`, OAuth y las tres URLs directas. Investiga errores de listado antes de declarar un archivo ausente. [Configuración de Drive](CONFIGURATION.md#google-drive-y-oauth) |
| `dbutils` no está definido o una tarea queda excluida | Ejecuta los notebooks operativos a través del Job y revisa la condición `continuar`. La inicialización y la aprobación del retiro terminan en la rama de control. |
| Carga parcial, huella distinta o recuentos dispares | Contrasta bytes de origen, `incoming` e inventario. Usa `VERIFICACION_VOLUMEN` para investigar una carga parcial. Ten en cuenta las filas vacías de 2023 y 2024 al comparar Bronze con Silver. [Datos](../data/README.md) · [Recuperación](OPERATIONS.md#recuperación-de-publicaciones) |
| Lote pendiente, auditoría incompleta o CDF desalineado | Consulta el lote y el Run ID existentes, comprueba las versiones Delta y el marcador de Gold, y recupera la corrida afectada. Conserva checkpoints y respaldos. [Operación](OPERATIONS.md#errores-frecuentes) · [Decisiones técnicas](DECISIONS.md#consumo-de-cdf-en-gold) |

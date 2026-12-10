# Operación

## Auditoría y reportes

| Evidencia | Qué revisar |
|---|---|
| `creditos_demo_lab.control.inventario_archivos_fuente` | Lote de SETUP, nombre, ruta, huella, clasificación y decisión para cada archivo. |
| `creditos_demo_lab.control.ejecuciones_etl` | Estado de etapa, versiones, lotes Drive y eventos de retiro. La auditoría actual correlaciona el Run ID padre en `detalle.id_ejecucion_job`. |
| `creditos_demo_lab.control.solicitudes_eliminacion` y `creditos_demo_lab.control.control_retiros_snapshot` | Solicitud, evidencia de aprobación, intento, exclusión activa y versiones acreditadas. |
| Historial Delta y salidas de tareas | Evidencia adicional cuando falta la correlación histórica. Consulta el Run ID de cada tarea para sus salidas. |

La tabla anterior usa los nombres de `config/completa.example.json`. Consulta los esquemas físicos del JSON de tu instalación. Ejecuta los scripts desde la carpeta generada del Bundle, donde los nombres coinciden con los Jobs y las tablas de tu Workspace.

```powershell
# Desde la raíz del proyecto
$Config = Get-Content .local/completa.json -Raw | ConvertFrom-Json
$Python = Join-Path (Get-Location).Path '.venv/Scripts/python.exe'
if (!$SalidaCompleta) { $SalidaCompleta = 'completa' }
Set-Location -LiteralPath (Join-Path (Get-Location).Path ".local/$SalidaCompleta") -ErrorAction Stop
$WarehouseId = Read-Host 'ID de tu SQL Warehouse'
```

Los siguientes modos consultan ejecuciones existentes. El informe distingue eventos directos de evidencia reconstruida. Si una capa carece de evidencia, su resultado queda sin verificar.

```powershell
$RunId = Read-Host 'Run ID de Medallion'
& $Python -B scripts/run_retiro.py --ingesta --warehouse-id $WarehouseId
& $Python -B scripts/run_retiro.py --run-id $RunId --warehouse-id $WarehouseId
```

Para investigar una salida vacía o un error de tarea, abre el Run ID padre en Jobs & Pipelines y copia el ID de la tarea correspondiente.

```powershell
$TaskRunId = Read-Host 'Run ID de la tarea'
databricks jobs get-run-output $TaskRunId --profile $Config.perfil
```

## Estado de los Jobs y modos del monitor

Ejecuta la CLI desde la carpeta generada del Bundle, con las variables privadas de la instalación cargadas. Identifica los Jobs por sus claves de recurso y verifica que `monitor_drive` tenga `schedule.pause_status = PAUSED` y `modo_drive = simular` como valor predeterminado. Usa la consulta de Jobs existente para revisar el estado padre y cada tarea antes de avanzar. [Verificar el Bundle y los Jobs](EXECUTION.md#etapa-5-desplegar-y-verificar-el-bundle)

```powershell
databricks bundle summary -t publicacion
$RunId = Read-Host 'Run ID padre del Job'
databricks jobs get-run $RunId --profile $Config.perfil --output json
```

| Modo | Efecto | Cuándo usarlo |
|---|---|---|
| `simular` | Devuelve decisiones sin preparar objetos, persistir `SONDEO` ni enviar Medallion. Si hay un lote pendiente, devuelve `PENDIENTE` antes de volver a listar Drive. | Comprobar alcance y huellas. En el Caso 3 es la única corrida necesaria. |
| `sincronizar` | Persiste `SONDEO`. Si hay candidatos válidos, crea un lote, prepara sus archivos en el Volume y envía Medallion. Si hay un lote pendiente, primero procesa ese lote y solo vuelve a sondear cuando lo ha conciliado. | Registrar la línea base o una ausencia con cero candidatos, publicar un cambio autorizado o conciliar un lote. |

Selecciona el modo al iniciar la corrida manual. Conserva la configuración del Job. El segundo comando escribe auditoría y puede enviar Medallion. Úsalo únicamente después de comprobar el alcance y con la autorización correspondiente.

```powershell
databricks bundle run monitor_drive -t publicacion --params modo_drive=simular
databricks bundle run monitor_drive -t publicacion --params modo_drive=sincronizar
```

## Verificar el ensayo de Drive

Anota el SHA-256 local del archivo del escenario, el Run ID padre del monitor y, cuando el resultado sea `ENVIADO`, el identificador de lote y el `run_id` de Medallion. El monitor devuelve `decisiones` con la ruta canónica, `sha256`, `estado` y `accion`. Para recuperar la salida de una ejecución anterior, consulta la tarea `sondear_drive` del Run ID padre.

```powershell
$MonitorRunId = Read-Host 'Run ID padre del monitor'
$MonitorJson = databricks jobs get-run $MonitorRunId --profile $Config.perfil --output json
if ($LASTEXITCODE -ne 0) { throw 'No se pudo consultar el Run ID del monitor' }
$MonitorRun = ($MonitorJson -join "`n") | ConvertFrom-Json -ErrorAction Stop
$TareaMonitor = $MonitorRun.tasks | Where-Object task_key -eq 'sondear_drive'
if (!$TareaMonitor.run_id) { throw 'La tarea sondear_drive aún no tiene Run ID' }
databricks jobs get-run-output $TareaMonitor.run_id --profile $Config.perfil
```

Para el alta o la modificación conciliada, consulta ese Run ID de Medallion con el modo de reporte de solo lectura desde la carpeta generada del Bundle.

```powershell
$MedallionRunId = Read-Host 'Run ID de Medallion devuelto por el monitor'
& $Python -B scripts/run_retiro.py --run-id $MedallionRunId --warehouse-id $WarehouseId
```

### Decisiones comprobadas

| Observación | Decisión y verificación |
|---|---|
| Archivo nuevo | `NUEVO` si la ruta no figura en el último sondeo registrado. La decisión es `PREPARAR` si el CSV es válido, difiere de la publicación vigente o aún no se publicó, y no hay conflicto de ruta ni exclusión. En el Caso 1 verifica que solo el fixture sea candidato y que los ocho históricos conserven sus huellas. |
| Archivo modificado | `MODIFICADO` si el SHA-256 cambió respecto al último sondeo registrado. La decisión es `PREPARAR` si el contenido válido difiere además de lo publicado y no hay conflicto de ruta ni exclusión. En el Caso 2, comprueba que la nueva versión mantenga el ID de Drive y que su huella coincida con la copia de tres filas. |
| Archivos estables | `SIN_CAMBIOS / NO_HACER_NADA` para los nueve archivos. El Caso 3 devuelve `SIN_CAMBIOS_VALIDOS`, sin lote ni Medallion. Compara las versiones Delta, los conteos, las rutas, los checkpoints y la auditoría antes y después. Consulta las corridas de Medallion con `databricks jobs list-runs --job-id $MedallionJobId --profile $Config.perfil --output json`, usando su ID real obtenido del resumen del Bundle. |
| Archivo ausente | `AUSENTE_EN_DRIVE / REPORTAR` para la ruta que dejó de aparecer en el listado. Verifica que el listado esté completo. Con cero `PREPARAR`, una sincronización autorizada registra solo el sondeo de ausencia y conserva la publicación. El [retiro lógico](#control-de-retiros) requiere una solicitud separada. |

Con los históricos ya publicados, el primer sondeo puede observarlos como `NUEVO` y decidir `NO_HACER_NADA` si sus huellas coinciden. Usa el procedimiento de [línea base](EXECUTION.md#preparar-la-línea-base-de-drive) antes de ensayar cambios.

### Consultas de auditoría

Las consultas siguientes usan el catálogo y los esquemas del JSON de ejemplo. Sustituye el catálogo y los esquemas si tu instalación ya usa otro mapeo. Ejecuta las consultas en el editor SQL de tu Workspace de pruebas. El campo `detalle` puede incluir metadatos de Drive. Conserva la salida completa como evidencia privada.

```sql
SELECT ts_fin, operacion, estado,
       get_json_object(detalle, '$.id_ejecucion_job') AS run_id_padre,
       get_json_object(detalle, '$.lote') AS lote,
       get_json_object(detalle, '$.medallion_run_id') AS medallion_run_id,
       detalle
FROM creditos_demo_lab.control.ejecuciones_etl
WHERE notebook = 'SINCRONIZACION_DRIVE'
ORDER BY ts_fin DESC
LIMIT 30;

SELECT ts_evento, id_ejecucion, nombre_archivo, ruta_lab, estado_detectado,
       accion, sha256_origen, sha256_lab, detalle
FROM creditos_demo_lab.control.inventario_archivos_fuente
WHERE nombre_archivo IN ('Data_NCMV_PRUEBA_NUEVO.csv', 'Data_NCMV_2024.csv')
ORDER BY ts_evento DESC
LIMIT 30;

SELECT COUNT(*) AS filas_publicadas
FROM creditos_demo_lab.oro.fact_creditos
WHERE substring_index(_archivo_origen, '/', -1) = 'Data_NCMV_PRUEBA_NUEVO.csv';

SELECT ts_fin, operacion, estado, detalle
FROM creditos_demo_lab.control.ejecuciones_etl
WHERE notebook = 'RETIRO_SNAPSHOT'
ORDER BY ts_fin DESC
LIMIT 30;
```

- **Carga inicial.** Consulta el inventario del primer lote omitiendo el filtro por nombre para verificar los ocho archivos. Ambas columnas SHA-256 deben coincidir con `data/SHA256SUMS`. Usa el Run ID de la carga manual para verificar las etapas de Medallion.
- **Alta y modificación.** Cruza los eventos `SONDEO`, `ENVIO`, `PROMOCION_INICIADA`, `PROMOCION_COMPLETA` y `CONCILIADO` por el campo `lote` de `detalle`. El inventario de SETUP acredita las huellas del archivo recibido y del canónico. Para la modificación, compara ambas con la copia nueva y confirma la huella anterior en el detalle del evento o en el inventario previo. El reporte de Medallion permite verificar Bronze, Silver y Gold y sus versiones Delta.
- **Sondeo estable.** La corrida en `simular` conserva la auditoría de sincronización. Usa la salida de `sondear_drive` como evidencia y comprueba que no se añadieron eventos de envío o promoción.
- **Registro de ausencia.** Correlaciona el `SONDEO` de la corrida manual en `sincronizar` con su Run ID padre en `detalle.id_ejecucion_job`. Verifica lote vacío, ausencia de `ENVIO` y tres hechos aún publicados. Tras el retiro lógico, esa consulta de Gold debe devolver cero filas del fixture.

## Conciliación de lotes

1. Coteja el lote y el Run ID devueltos por el monitor con la auditoría. Revisa que Medallion termine en `SUCCESS`, que SETUP, Bronze, Silver y Gold tengan evidencia `OK` para ese Run ID, y que el inventario publicado acredite los SHA-256 del lote.
2. Aplica el [chequeo de solo lectura con Databricks Connect](EXECUTION.md#aplicar-y-conciliar-un-lote). Comprueba que el lote pendiente sea el esperado, que la publicación acredite sus huellas y que el listado actual de Drive no tenga otro `PREPARAR`. El modo `simular` por sí solo devuelve `PENDIENTE` en este punto.
3. Con Drive estable, ejecuta una corrida manual en `sincronizar`. Comprueba `conciliacion_anterior.estado = CONCILIADO` para el mismo lote y Run ID, que el sondeo quede sin lote nuevo y que la auditoría registre `CONCILIADO` sin un segundo `ENVIO`.

## Control de retiros

En el Caso 4, el movimiento del CSV fuera de la raíz monitoreada dejó el archivo disponible en Drive y sus tres créditos publicados. La baja de esos créditos ocurrió después, mediante una solicitud autorizada por la ruta canónica `creditos_comma/Data_NCMV_PRUEBA_NUEVO.csv` y su SHA-256 vigente. [Caso 4](EXECUTION.md#caso-4-retiro-del-archivo-de-prueba)

Tras la primera ingesta, si falta el control de retiros, crea y valida la tabla de solicitudes y luego inicializa el control mediante Medallion. `--validar` revisa el contrato. `--inicializar` puede crear o migrar la tabla.

```powershell
& $Python -B scripts/crear_solicitud_eliminacion.py --inicializar --warehouse-id $WarehouseId
& $Python -B scripts/crear_solicitud_eliminacion.py --validar --warehouse-id $WarehouseId
databricks bundle run medallion -t publicacion --params accion=inicializar_control
databricks bundle run medallion -t publicacion --params accion=pendientes
```

El script de solicitudes, ejecutado sin `--inicializar` ni `--validar`, guía la selección de un CSV canónico y registra una solicitud `PENDIENTE` con su huella. La aprobación verifica la evidencia y conserva `PENDIENTE`. Verifica el evento `APROBADA` antes de procesar. La ejecución reclama la solicitud y activa la exclusión para ese par de ruta y SHA-256. El cierre acredita `COMPLETADA` después de conciliar las tres capas.

```powershell
# Estos comandos registran, aprueban y procesan un retiro autorizado.
& $Python -B scripts/crear_solicitud_eliminacion.py --warehouse-id $WarehouseId
$Solicitud = Read-Host 'UUID de la solicitud revisada'
databricks bundle run medallion -t publicacion --params "accion=aprobar,id_solicitud=$Solicitud"
# Comprueba APROBADA y la huella esperada antes de procesar.
& $Python -B scripts/run_retiro.py --id-solicitud $Solicitud --warehouse-id $WarehouseId
```

La acción `cancelar` acepta solicitudes `PENDIENTE` o `ERROR` sin plan ni exclusión aplicada. Para un retiro que ya activó la exclusión y quedó sin conciliar, conserva la evidencia y usa `--reanudar` sobre el mismo UUID tras investigar el fallo. Un error posterior a la reclamación puede dejar la solicitud en `EN_PROCESO`.

```powershell
# Elegir la acción según el estado de la solicitud.
databricks bundle run medallion -t publicacion --params "accion=cancelar,id_solicitud=$Solicitud"
& $Python -B scripts/run_retiro.py --id-solicitud $Solicitud --reanudar --warehouse-id $WarehouseId
```

El retiro tiene alcance de snapshot. Conserva los CSV y los checkpoints. Una exclusión activa bloquea la combinación de ruta y SHA-256 retirada. Una huella diferente en la misma ruta vuelve a pasar por las validaciones de publicación. Para acreditar el cierre, correlaciona el UUID, la huella y el par de eventos `EXCLUSION_ACTIVA` y `CIERRE_VERIFICADO` en la auditoría. Consulta la exclusión y las versiones acreditadas en el control.

```sql
SELECT s.id_solicitud, s.ruta_canonica, s.sha256_solicitado, s.estado,
       r.sha256, r.exclusion_activa, r.version_bronze, r.version_silver, r.version_gold
FROM creditos_demo_lab.control.solicitudes_eliminacion AS s
LEFT JOIN creditos_demo_lab.control.control_retiros_snapshot AS r
  ON s.id_solicitud = r.id_solicitud
WHERE s.ruta_canonica = 'creditos_comma/Data_NCMV_PRUEBA_NUEVO.csv'
ORDER BY s.fecha_solicitud DESC;
```

Comprueba que la solicitud esperada esté `COMPLETADA` y tenga exclusión activa para la misma huella. Usa las versiones Delta y `_archivo_origen` para comprobar tres bajas en Bronze consolidada, Silver y Gold y cero filas vigentes del fixture. En el ensayo, Bronze volvió de 83 125 a 83 122 filas. Silver y Gold volvieron de 76 939 a 76 936 créditos. Se conservaron los ocho históricos, el CSV canónico, el staging crudo, las dimensiones y los checkpoints. El cierre de la solicitud concilia el retiro. El registro de ausencia carece de lote Drive.

## Recuperación de publicaciones

1. En la salida de `monitor_drive`, identifica el lote y el Run ID de Medallion. Busca los eventos `SONDEO`, `ENVIO`, `PROMOCION_INICIADA`, `PROMOCION_COMPLETA` o `CONCILIADO` en auditoría.
2. Si Medallion sigue activo, espera su resultado. Si falló, inspecciona y corrige la tarea afectada. Repara la ejecución existente desde Jobs & Pipelines y conserva el identificador de lote. El monitor exige auditoría y huellas conciliadas antes de aceptar la publicación.
3. Si falló una comprobación de integridad, revisa tamaño y SHA-256 de las lecturas del Volume y Files API y el respaldo acreditado. Conserva los objetos de control y los checkpoints. Un reintento puede confirmar la versión ya publicada sin volver a copiarla. [Publicación segura](DECISIONS.md#publicación-y-recuperación-en-el-volume)
4. Cuando la ejecución existente quede reparada, sigue [Conciliación de lotes](#conciliación-de-lotes). Si el retiro tiene una exclusión activa y falta cerrar la solicitud, investiga su estado y reanuda el mismo UUID según [Control de retiros](#control-de-retiros).

## Errores frecuentes

| Síntoma | Comprobación |
|---|---|
| Perfil ausente o host de marcador | Confirma que autenticación y Bundle apuntan a tu Workspace aislado. [Configuración](CONFIGURATION.md#workspace-y-perfil-cli) |
| `dbutils` no definido | Los notebooks operativos necesitan el runtime remoto de Databricks. Ejecuta la tarea desde su Job. |
| `CONNECTION_NOT_FOUND` | Comprueba que `conexion_drive` coincida con el nombre exacto en Unity Catalog. Revisa permisos del Run as, OAuth y disponibilidad en el Workspace. |
| Publicación base sin conciliar | Revisa evidencias en Bronze y Silver, el maestro INEI y la marca de CDF de Gold. El monitor exige una primera publicación acreditada. |
| `REINGESTA_BLOQUEADA` | Confirma la ruta, huella y solicitud en `control_retiros_snapshot`. Un bloqueo esperado queda registrado como evento de control. |
| Falta historial CDF o evidencia de Silver | Revisa retención, versiones y auditoría. Los widgets `reconstruir_gold` y `reconstruir_evidencia_silver` son controles excepcionales de los notebooks. Evalúa impacto y autorización antes de usarlos. [Reconstrucción de evidencia Silver](DECISIONS.md#reconstrucción-de-evidencia-en-silver) |

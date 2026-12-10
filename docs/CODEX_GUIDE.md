# Guía de Codex para Fondo MIVIVIENDA Analytics

Codex puede leer el repositorio, ejecutar comandos de terminal y verificar resultados como parte de un ensayo. Los pasos, comandos y resultados de referencia están en la [guía de ejecución](EXECUTION.md). Esta guía aporta instrucciones para delegar esos pasos y revisar sus evidencias. [Entrada al proyecto](../README.md)

## Trabajar desde VS Code

1. Abre la carpeta raíz del clon donde están `databricks.yml`, `uv.lock` y `docs/`. Instala o habilita la extensión de Codex, inicia sesión y abre su panel. [Extensión de Codex para el IDE](https://learn.chatgpt.com/docs/codex/ide)
2. Consulta `docs/EXECUTION.md` y copia de esta guía el prompt de la etapa que quieras ejecutar. Proporciona el alcance y las autorizaciones aplicables en la conversación. Codex debe resolver el perfil, catálogo y recursos a partir de la configuración privada de esa instalación.
3. Revisa el resultado y los cambios locales al cierre. Para repetir una etapa, indica el último estado confirmado. Antes de reenviar un Job, recupera el Run ID o el UUID existente.

Codex puede ejecutar las comprobaciones de lectura, las tareas locales reversibles y los comandos de Databricks que permita el perfil autorizado. El usuario interviene cuando se requiere iniciar sesión, conceder permisos, aprobar una escritura sensible o actuar sobre Drive sin una integración autorizada. Pide solo la intervención que falte y deja lista la siguiente verificación.

## Reglas de trabajo

- Inspecciona el estado de Git, las instrucciones aplicables y los archivos de la etapa antes de modificar nada. Conserva los cambios preexistentes y limita el trabajo al clon abierto.
- Conserva la arquitectura, los ocho CSV históricos, los fixtures versionados, los checkpoints y el estado de Auto Loader y CDF. Usa SETUP dentro de Medallion cuando el procedimiento lo invoque.
- Conserva los nombres físicos `bronce`, `plata`, `oro` y `control` en instalaciones basadas en ese mapeo del JSON de ejemplo. Si una instalación ya tiene otro mapeo confirmado, usa exactamente sus nombres privados y verifica que coincidan con el Workspace. Las claves lógicas del JSON siguen siendo `bronze`, `silver`, `gold` y `auditoria`. [Configuración](CONFIGURATION.md#preparar-completa)
- Resuelve el catálogo físico desde `.local/completa.json`. `creditos_demo_lab` es el valor del JSON de ejemplo, `creditos_uc_ejemplo` es el marcador base que sustituye el preparador y `creditos_mivivienda` está reservado. Usa el perfil, el host y los recursos confirmados del entorno. [Perfil y catálogo](EXECUTION.md#perfil-catálogo-y-bundle)
- Ejecuta las lecturas y las acciones locales reversibles desde la terminal. Antes de una eliminación, sobrescritura o cambio de configuración compartida, verifica que exista una autorización explícita para la operación y su alcance. Si falta, detente en ese punto. Detente también ante un alcance incierto, riesgo para los históricos o falta de permisos.
- Deja el monitor en `PAUSED` y con `simular` como modo predeterminado. Usa parámetros de corrida para los sondeos manuales autorizados. Una sincronización o conciliación vuelve a listar Drive, por lo que debes comprobar el alcance antes de cada envío.
- Mantén `.env`, `.local/`, las credenciales y las evidencias fuera de Git. Usa variables sin mostrar sus valores. Los informes compartibles deben omitir datos personales, URLs privadas y los identificadores reales del entorno. Reserva los commits, pushes y publicaciones para una autorización expresa. [Seguridad](SECURITY.md)
- Al cerrar, informa qué ejecutaste, qué archivos modificaste, qué verificaste y qué falta. Guarda en `.local/` los Run IDs y UUID necesarios para retomar la operación.

En la implementación actual, las altas y modificaciones reconstruyen Bronze consolidada con una relectura de los siete CSV históricos de créditos desde el Volume. Silver y Gold aplican el cambio al snapshot afectado. La guía cubre los cuatro ensayos comprobados. [Arquitectura](ARCHITECTURE.md) · [Resultados de reproducción](EXECUTION.md#etapa-7-reproducir-los-cuatro-casos-funcionales)

### Acciones en Google Drive

La conexión de Unity Catalog lee Drive. Codex puede verificar metadatos, SHA-256 y decisiones con las herramientas aprobadas. La capacidad de cambiar un archivo depende de que exista una integración de escritura autorizada y del alcance concedido. Si no está disponible, indica al usuario el archivo, la carpeta y la operación, y continúa con la verificación cuando esté hecha.

| Operación | Acción manual y comprobación |
|---|---|
| Alta | Sube una sola copia del fixture `Data_NCMV_PRUEBA_NUEVO.csv` a `CREDITOS_HISTORICOS`. Comprueba que aparezca una sola entrada y que la huella coincida con la copia local. |
| Nueva versión | Selecciona el CSV existente. Usa **Información del archivo → Gestionar versiones → Subir nueva versión** y elige la copia de tres filas del Caso 2. Comprueba que el nombre y el ID se conserven. |
| Movimiento | Selecciona ese mismo CSV y usa **Organizar → Mover** a una carpeta de ensayo fuera de `FONDO_MIVIVIENDA_DATA`. El archivo debe desaparecer del listado monitoreado y conservar su ID y contenido. |
| Papelera | Es una acción de escritura distinta que requiere autorización específica. El Caso 4 usa un movimiento a una carpeta de ensayo. |

## Prompts reutilizables

Copia un bloque completo para la etapa que vas a ejecutar. Cada bloque incluye sus controles. Aplica las reglas de trabajo anteriores y pide solo los datos o permisos que falten. Para registrar evidencias en los casos de Drive, consulta la [verificación del ensayo](OPERATIONS.md#verificar-el-ensayo-de-drive).

### Prompt 1. Preparación del entorno local

```text
Trabaja en el clon de Fondo MIVIVIENDA Analytics abierto en VS Code. Prepara y verifica el entorno local de COMPLETA.
Inspecciona el estado de Git, pyproject.toml, uv.lock, .gitignore, los ejemplos privados y las etapas 1 a 3 de docs/EXECUTION.md.
Comprueba Git, Python y uv. Si hace falta, instala Python con uv python install 3.12 --no-bin. Ejecuta uv sync --locked --python 3.12 y uv run --locked python -B -m unittest discover -s tests -v. Distingue pruebas aprobadas y omitidas.
Copia .env.example a .env y config/completa.example.json a .local/completa.json solo si faltan. Verifica con git check-ignore que .env, .local/ y .venv/ queden fuera de Git. Conserva los valores existentes.
Pide intervención solo si falta instalar una herramienta del sistema que requiera permisos del usuario. Mantén esta tarea en local y conserva el lock, los datos y los fixtures versionados.
Entrega la versión del intérprete, las dependencias instaladas, el resultado de las pruebas, los archivos creados o modificados y cualquier requisito pendiente. Omite los valores de configuración privada.
```

### Prompt 2. Configuración de Databricks

```text
Trabaja en el clon de Fondo MIVIVIENDA Analytics. Prepara el perfil y el Bundle local de COMPLETA para el Workspace de pruebas autorizado.
Inspecciona databricks.yml, resources/, config/completa.example.json, scripts/preparar_completa.py, .env.example, docs/CONFIGURATION.md y la etapa 4 de docs/EXECUTION.md.
Comprueba databricks --version. Lee el host, el nombre de perfil y el catálogo autorizado de .local/completa.json. Verifica el perfil con databricks current-user me --profile $Config.perfil según la etapa 4. Si falta autenticarlo, inicia databricks auth login con ese host y perfil y pide al usuario que complete OAuth cuando haga falta.
Conserva los nombres físicos bronce, plata, oro y control si corresponden al mapeo elegido. En un entorno ya configurado usa exactamente sus nombres confirmados. Distingue creditos_demo_lab del ejemplo, creditos_uc_ejemplo de la plantilla y creditos_mivivienda reservado. Resuelve el nombre efectivo desde catalogo.
Verifica la conexión Google Drive existente, su uso autorizado de solo lectura y la presencia de tres URLs de carpeta distintas. Si falta una conexión o el consentimiento, indica al administrador qué debe completar. Conserva las URLs y los secretos fuera de la salida.
Carga las variables BUNDLE_VAR_ y genera la copia privada mediante scripts/preparar_completa.py con el JSON confirmado. Protege una salida generada existente y detente ante un destino ambiguo o un cambio en configuración compartida. El despliegue corresponde a otra etapa.
Entrega el resultado de autenticación y conectividad, la presencia de las tres variables, el target publicacion y las rutas locales generadas. Indica qué permisos o pasos manuales quedan pendientes sin exponer identificadores privados.
```

### Prompt 3. Despliegue

```text
Trabaja en el clon de Fondo MIVIVIENDA Analytics con el perfil de pruebas verificado. Despliega el Bundle generado solo en el destino autorizado.
Inspecciona .local/completa.json, el databricks.yml generado, los dos YAML de resources/ y la etapa 5 de docs/EXECUTION.md. Confirma el host, el perfil, la identidad y la raíz de archivos y verifica que estén cargadas las variables privadas.
Desde el Bundle generado ejecuta databricks bundle validate --strict -t publicacion. La validación puede preparar una ruta remota. Si esa preparación queda fuera del alcance autorizado, detente antes de validar. Revisa el plan de archivos con databricks bundle sync --dry-run --full -t publicacion. Contiene código y DDL. Los CSV históricos se cargan por separado.
Si destino, alcance y autorización coinciden, ejecuta databricks bundle deploy -t publicacion y consulta databricks bundle summary -t publicacion. Detente si el plan afecta recursos ajenos, cambia una configuración compartida sin aprobación o indica una sobrescritura fuera del alcance.
Verifica los Jobs medallion y monitor_drive, sus referencias y los notebooks publicados contra la copia generada. Comprueba PAUSED y modo_drive=simular. Limita esta etapa al despliegue.
Entrega un resumen de validación, dry-run, despliegue y verificación, con las rutas de las evidencias privadas. Indica las diferencias encontradas, los archivos modificados y cualquier autorización pendiente.
```

### Prompt 4. Primera ingesta histórica

```text
Trabaja en Fondo MIVIVIENDA Analytics con el Bundle desplegado en el Workspace de pruebas autorizado. Ejecuta la primera ingesta histórica una sola vez.
Inspecciona el JSON privado, el sql/aprovisionar.sql generado, data/SHA256SUMS, scripts/validar_datos_historicos.py, la definición de medallion, 00_SETUP, 01_INGESTA_SILVER, 02_INGESTA_GOLD y la etapa 6 de docs/EXECUTION.md.
Verifica en el Bundle cuáles son el catálogo, los esquemas y los dos Volumes esperados. Ejecuta el DDL generado con permiso de aprovisionamiento confirmado o pide al administrador que lo aplique. Verifica el aprovisionamiento y que incoming esté vacío antes de cargar. Ante una carga parcial, consulta las huellas existentes antes de intentar una recuperación.
Valida los ocho CSV locales y prepara copias privadas. Carga las copias a incoming y comprueba sus SHA-256 en el Volume. Conserva intactos los originales.
Ejecuta databricks bundle run medallion -t publicacion --params accion=ingesta. Verifica las seis tareas y el SETUP integrado usando el Run ID de esa corrida. Consulta la salida existente antes de reenviar ante un resultado incierto.
Comprueba inventario, huellas de origen y destino, versiones Delta, auditoría y checkpoints. Contrasta las 83 122 filas físicas de Bronze, incluidas 6 186 filas vacías del origen, con los 76 936 registros de Silver y los 76 936 créditos de Gold. Revisa la integridad de claves dimensionales.
Entrega los recuentos por capa, el estado de las tareas y el inventario. Guarda Run ID y salidas en evidencias privadas. Informa cualquier desviación, archivo modificado y el estado del monitor pausado.
```

### Prompt 5. Caso 1 — Incorporación de un archivo

```text
En Fondo MIVIVIENDA Analytics, reproduce el Caso 1 incorporando únicamente Data_NCMV_PRUEBA_NUEVO.csv. Revisa la sección del Caso 1 y «Aplicar y conciliar un lote» en docs/EXECUTION.md, docs/OPERATIONS.md, el fixture tests/fixtures/Data_NCMV_PRUEBA_NUEVO.csv y el código de monitor y promoción. Comprueba que la instalación terminó la primera ingesta y que existe una línea base de Drive con los ocho históricos y sus huellas de referencia. Si falta, sigue «Preparar la línea base de Drive» y registra la línea base en sincronizar solo con cero candidatos, origen estable y autorización.

Prepara una copia privada del fixture, valida sus tres registros y calcula su SHA-256. Comprueba que el nombre no existe en CREDITOS_HISTORICOS y que no hay lote ni promoción pendiente. Para incorporar el archivo usa una integración autorizada con permiso de escritura. Si hace falta intervención manual, pide al usuario que abra FONDO_MIVIVIENDA_DATA/CREDITOS_HISTORICOS, use Nuevo → Subir archivo y seleccione la copia privada. Debe aparecer un único archivo con ese nombre. Reanuda al confirmar su presencia.

Ejecuta el sondeo manual con modo_drive=simular y verifica NUEVO / PREPARAR solo para ese CSV, con los ocho históricos en NO_HACER_NADA y sus SHA-256 intactos. Detente si el alcance difiere. Ejecuta la sincronización documentada cuando esté autorizada y registra el lote y Run ID de Medallion que envía el monitor. Sigue sus seis tareas con SETUP integrado. Antes de conciliar, realiza el control de solo lectura de «Aplicar y conciliar un lote» con Databricks Connect para comprobar que la conciliación no preparará otro lote. Concilia y verifica CONCILIADO.

Mantén el monitor pausado y simular como modo predeterminado. Conserva fixtures, históricos y checkpoints. Bronze reconstruye su consolidado leyendo también los siete CSV históricos de créditos. Comprueba que Silver y Gold incorporen los tres créditos sin duplicados y que los históricos se conserven.

Informa la decisión, SHA-256, lote, Run ID, tareas, auditoría y conteos antes y después. Para la reproducción de referencia, espera 83 125 filas físicas en Bronze y 76 939 registros en Silver y Gold, con tres créditos nuevos respecto a la primera ingesta.
```

### Prompt 6. Caso 2 — Modificación de un archivo existente

```text
En Fondo MIVIVIENDA Analytics, reproduce el Caso 2 para Data_NCMV_PRUEBA_NUEVO.csv después de conciliar el Caso 1. Inspecciona el Caso 2 y «Aplicar y conciliar un lote» en docs/EXECUTION.md, docs/OPERATIONS.md y los fixtures de alta y modificación. Comprueba que el archivo vigente coincide con el alta de tres registros y que no hay lotes ni promociones pendientes.

Genera una copia privada desde tests/fixtures/Data_NCMV_PRUEBA_NUEVO.csv en .local/, con el mismo nombre. Conserva formato, codificación y saltos de línea. Cambia únicamente TASA del primer registro de 8.50 a 8.51. Compara ambos CSV por campo y fila y calcula sus SHA-256. El fixture versionado de drive_modificado tiene cuatro registros y conserva la TASA original, por lo que para este ensayo debes partir del fixture de alta. Preserva ambos fixtures.

Con autorización para reemplazar la versión, usa una integración de Drive autorizada que preserve el ID. Si falta esa capacidad, pide al usuario que seleccione el archivo existente en FONDO_MIVIVIENDA_DATA/CREDITOS_HISTORICOS y abra «Gestionar versiones» → «Subir nueva versión» para elegir la copia privada. El ID y el nombre de Drive deben permanecer iguales y el contenido debe coincidir con la nueva huella. Verifícalo al reanudar.

Sondea en simular. Exige MODIFICADO / PREPARAR para el objetivo y NO_HACER_NADA con las mismas huellas para los otros ocho. Si hay un cambio adicional o una duda sobre el alcance, detente. Ejecuta la sincronización autorizada y sigue el único Run ID de Medallion lanzado por el monitor, incluido su SETUP. Comprueba el alcance con el control de solo lectura documentado antes de conciliar. Verifica CONCILIADO y que no se generó un segundo lote. Conserva programación pausada, simular predeterminado, rutas de los históricos y checkpoints.

Comprueba que Bronze reconstruye el consolidado y que Silver y Gold sustituyen los tres registros mediante bajas e inserciones de la nueva versión. Verifica 8.51 en Gold para el primer crédito, tres créditos vigentes, sin claves huérfanas ni duplicados y con los totales por capa del Caso 1. Informa comparación de filas, huellas, confirmación del mismo ID sin imprimirlo, lote, Run ID, tareas, auditoría, conteos y cambios en claves técnicas si los hubo.
```

### Prompt 7. Caso 3 — Archivos sin cambios

```text
En Fondo MIVIVIENDA Analytics, reproduce el Caso 3 después de conciliar la modificación. Revisa el Caso 3 de docs/EXECUTION.md, docs/OPERATIONS.md, el Job monitor_drive y el estado de auditoría. Verifica la referencia de nueve archivos tras el Caso 2, la ausencia de lotes o promociones pendientes y el estado PAUSED con modo predeterminado simular. Registra antes del sondeo los conteos y versiones Delta por capa, rutas canónicas, checkpoints, auditoría y ejecuciones de Medallion.

Ejecuta únicamente databricks bundle run monitor_drive -t publicacion --params modo_drive=simular desde el Bundle generado. Compara los nueve SHA-256 con la referencia conciliada y verifica el resultado global SIN_CAMBIOS_VALIDOS y SIN_CAMBIOS / NO_HACER_NADA para cada archivo. Si el monitor devuelve un pendiente, un cambio válido, una ausencia o una huella distinta, detén el ensayo y diagnostica el hallazgo. Solicita intervención del usuario únicamente si hace falta habilitar acceso de lectura o resolver el estado antes de continuar.

Repite las comprobaciones y verifica que no haya lote nuevo, ejecución de Medallion, promoción ni cambio en tablas, checkpoints o rutas canónicas. Mantén PAUSED y simular. Presenta el Run ID del sondeo, decisiones y coincidencia de huellas por archivo, comparación de conteos y versiones Delta, auditoría y estado final del monitor.
```

### Prompt 8. Caso 4 — Retiro del archivo de prueba

```text
En Fondo MIVIVIENDA Analytics, reproduce el Caso 4 solo para Data_NCMV_PRUEBA_NUEVO.csv tras el Caso 3. Inspecciona el Caso 4 de docs/EXECUTION.md, «Control de retiros» en docs/OPERATIONS.md y la implementación de monitor y retiro. Registra los ocho históricos con sus SHA-256, conteos y versiones Delta, checkpoints, auditoría y los tres créditos que pertenecen al SHA-256 vigente de la ruta canónica creditos_comma/Data_NCMV_PRUEBA_NUEVO.csv. Exige que no haya lotes ni promociones pendientes.

Con autorización para mover el objetivo, usa una integración de Drive autorizada. Si debe hacerlo el usuario, pídele seleccionar únicamente Data_NCMV_PRUEBA_NUEVO.csv en FONDO_MIVIVIENDA_DATA/CREDITOS_HISTORICOS y usar «Organizar → Mover» hacia una carpeta de ensayo fuera de FONDO_MIVIVIENDA_DATA. El archivo debe conservar su ID y quedar fuera de las carpetas monitoreadas. Verifica la ausencia al reanudar. Conserva disponible el archivo movido.

Sondea en simular. Exige AUSENTE_EN_DRIVE / REPORTAR solo para el objetivo y NO_HACER_NADA con huella idéntica para los ocho históricos. Si el alcance difiere, detente. Con cero PREPARAR y alcance comprobado, usa el modo sincronizar documentado para persistir la ausencia como SONDEO. Verifica que la ausencia no genere lote ni Medallion y que los tres créditos sigan vigentes antes del retiro lógico.

En una instalación nueva, prepara los recursos de retiro después de la primera ingesta y desde la carpeta del Bundle generado. Con autorización para aprovisionarlos, usa el intérprete y el SQL Warehouse de las etapas anteriores. Ejecuta estos comandos en orden y verifica el resultado de cada uno antes de continuar.
1. Ejecuta & $Python -B scripts/crear_solicitud_eliminacion.py --inicializar --warehouse-id $WarehouseId para inicializar la tabla de solicitudes. Luego ejecuta & $Python -B scripts/crear_solicitud_eliminacion.py --validar --warehouse-id $WarehouseId para comprobar su contrato.
2. Ejecuta databricks bundle run medallion -t publicacion --params accion=inicializar_control para inicializar el control de retiros. Estos pasos preparan las tablas y dejan los créditos publicados.

Con autorización explícita para las bajas, continúa con la solicitud del Caso 4. Crea la solicitud con crear_solicitud_eliminacion.py usando exactamente la ruta canónica y el SHA-256 vigente. Valida el alcance de tres registros, aprueba mediante la acción documentada y procesa la misma solicitud con run_retiro.py. Sigue el Run ID de Medallion para el retiro y sus tareas. Comprueba CIERRE_VERIFICADO y la solicitud COMPLETADA como cierre del retiro. La conciliación de un lote de Drive solo aplica cuando hubo un lote de sincronización.

Verifica que las tres filas se retiraron del consolidado Bronze y que sus tres créditos causaron baja en Silver y Gold. Conserva históricos, dimensiones, archivo canónico y checkpoints. Comprueba ausencia de duplicados y huérfanos y que monitor_drive siga PAUSED con simular. Presenta sondeo, resultado del registro de ausencia, solicitud, Run ID, resultado de tareas, auditoría y conteos antes y después. En la reproducción de referencia deben volver a 83 122 en Bronze y 76 936 en Silver y Gold.
```

### Prompt 9. Diagnóstico y recuperación

```text
En Fondo MIVIVIENDA Analytics, diagnostica el fallo que te describiré antes de reintentar. Inspecciona «Solución de problemas» en docs/EXECUTION.md, «Recuperación de publicaciones» y «Control de retiros» en docs/OPERATIONS.md, docs/SECURITY.md, los archivos y notebooks implicados y la auditoría del entorno seleccionado. Verifica perfil y target, estado del monitor, Run ID y Run ID de la tarea fallida cuando existan, lote o solicitud, promoción, huellas y estado de las capas y checkpoints. Consulta la salida de la tarea existente y determina el último paso que dejó efectos persistidos.

Distingue la causa comprobada de las hipótesis. Propón la corrección mínima y ejecuta las comprobaciones de lectura y pruebas locales reversibles. Antes de escribir, valida que el lote o solicitud, las huellas y el alcance sigan siendo los correctos. Si la recuperación documentada y autorizada permite reparar la misma ejecución o reanudar la misma solicitud con --reanudar, hazlo y verifica su estado antes de considerar un envío nuevo. Mantén SETUP dentro del Job cuando corresponda. Preserva datos históricos, fixtures, checkpoints y la configuración PAUSED con modo simular.

Pide intervención solo si falta acceso, se requiere una acción concreta en Drive o Databricks, la recuperación implica eliminar o sobrescribir información o configurar un recurso compartido, o el alcance es incierto. En ese caso explica la acción exacta, el riesgo y qué evidencia necesitas para reanudar. Protege credenciales, salidas privadas y archivos de configuración. Evita reenvíos ciegos y borrados de estado.

Presenta el síntoma, la causa, la evidencia que la sustenta, la corrección aplicada o pendiente, pruebas y validaciones posteriores. Incluye el estado de tareas, auditoría y conciliación, conteos y huellas relevantes, y los archivos modificados si los hubo.
```

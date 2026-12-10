# Informe de reproducibilidad de Fondo MIVIVIENDA Analytics

## Contexto y alcance

Fondo MIVIVIENDA Analytics integra los CSV históricos de créditos y el maestro UBIGEO en un modelo dimensional auditable. El flujo usa Unity Catalog para los archivos, Auto Loader y Delta Lake para Bronze y Silver, y Change Data Feed (CDF) para propagar cambios de Silver a Gold. SETUP está integrado en Medallion. Un segundo Job observa Google Drive y prepara lotes para Medallion cuando detecta cambios válidos. [Arquitectura](ARCHITECTURE.md)

La reconstrucción partió de `main` en el commit público `d4cd6e9c4e6a0f4d6f0dcbb966b43d3aff814813` del repositorio de GitHub. Se validaron la DEMO local y, en Windows con PowerShell y un Workspace de ensayo, el despliegue de COMPLETA, la primera ingesta y cuatro casos de Drive. Los resultados que siguen provienen del informe anterior y de las capturas locales disponibles. Las referencias a evidencias nombran los archivos sin divulgar su contenido ni los identificadores del entorno. [Proyecto](../README.md) · [Seguridad](SECURITY.md)

## Antecedentes históricos

La primera validación se hizo sobre una instantánea local anterior a la publicación. Se clonó con `git clone --no-hardlinks` y se partió de 71 archivos versionados, sin entorno virtual, configuración privada ni CSV históricos. Se verificaron la instalación de Python 3.12.13, el lock con 30 paquetes resueltos y la DEMO de ocho CSV sintéticos y 24 filas. La suite básica descubrió 129 pruebas, con 128 aprobadas y una omitida. Con Delta local aprobaron las 129. Las pruebas preservaron los archivos versionados y la ejecución aislada de la DEMO excluyó credenciales de Databricks.

En esa instantánea se generaron 21 archivos de COMPLETA y se comprobó en local el horario pausado y el modo `simular`. La validación estricta con acceso de red bloqueado se detuvo al resolver el perfil. Una inspección autenticada posterior encontró Unity Catalog y un SQL Warehouse serverless disponibles, con el catálogo, la conexión de Drive y los Jobs del proyecto aún por aprovisionar en aquel Workspace. Estos hallazgos corresponden a esa fase previa. La revisión actual pudo consultar el resumen del informe anterior, pero los registros de `.local/fase5/` no están disponibles en este clon.

Con los datos históricos incorporados al repositorio, una verificación local posterior registró 76 936 filas de crédito con datos, 1 892 códigos UBIGEO únicos y un crédito sin coincidencia en INEI. También registró 132 pruebas aprobadas con Delta y verificó el bloque de carga con una CLI simulada. La reconstrucción conectada desde GitHub, descrita a continuación, se registró por separado. [Datos de entrada](../data/README.md) · [DEMO local](DEMO.md)

## Preparación y despliegue de COMPLETA

El 1 de diciembre de 2026, hora de Lima, se clonó el repositorio de GitHub y se comprobó la rama, el commit y el estado del árbol. La reconstrucción registró Python 3.12.13, uv 0.12.2, Databricks CLI 1.27.0 y Databricks Connect 18.2.9. La suite con Delta aprobó 132 pruebas. El validador comprobó cabeceras, formato, recuentos, rutas y SHA-256 de los ocho CSV. [Preparación del entorno](EXECUTION.md#etapa-3-preparar-el-entorno-local)

| Elemento | Configuración comprobada |
|---|---|
| Autenticación y cómputo | Perfil CLI con OAuth confirmado con `databricks current-user me`. Se reutilizaron un SQL Warehouse serverless y una conexión de Unity Catalog de Google Drive con lectura autorizada. |
| Configuración privada | `.local/completa.json` fijó los nombres físicos y `.env` aportó tres URLs de carpetas autorizadas con IDs distintos. El preparador generó `.local/completa/`. |
| Bundle | `fondo-mivivienda-analytics`, target `publicacion` y recursos `medallion` y `monitor_drive`. El monitor quedó en `PAUSED` y con modo predeterminado `simular`. |
| Unity Catalog de este ensayo | Catálogo físico `creditos_uc_ejemplo`, esquemas `bronze`, `silver`, `gold` y `auditoria`, y Volumes `data_input` y `checkpoints`. |

En este ensayo, el valor efectivo de `catalogo` coincidió con el marcador de las plantillas. El JSON de ejemplo distribuye `creditos_demo_lab` y el mapeo físico `bronce`, `plata`, `oro` y `control`. El preparador rechaza `creditos_mivivienda` por estar reservado. Para reproducir el flujo en otra instalación, usa el mapeo confirmado de su JSON privado. [Configuración](CONFIGURATION.md#catálogo-físico-y-bundle-generado)

Durante la reconstrucción se retiraron dos Jobs de un despliegue anterior identificado por su estado remoto. Después pasaron la validación estricta y la vista previa `bundle sync --dry-run --full -t publicacion`. El despliegue creó los dos Jobs y se compararon 12 archivos publicados con la copia generada. Se comprobó la referencia de Medallion desde el monitor y el horario quedó pausado. [Despliegue y verificación](EXECUTION.md#etapa-5-desplegar-y-verificar-el-bundle) · [Automatización con Codex](CODEX_GUIDE.md)

## Primera ingesta histórica

Se aplicaron las siete sentencias del DDL generado para el catálogo, cuatro esquemas del proyecto y dos Volumes administrados. Se cargaron los siete CSV de créditos y el maestro UBIGEO a `incoming`. Los SHA-256 coincidieron entre el clon, las copias privadas y el Volume. Medallion ejecutó las seis tareas, con SETUP integrado, y dejó ocho entradas en el inventario con `sha256_origen = sha256_lab`. Se comprobaron las rutas canónicas y los checkpoints de `creditos_comma`, `creditos_semicolon` y `ubigeo`. [Carga y verificación](EXECUTION.md#etapa-6-inicializar-recursos-y-ejecutar-la-primera-ingesta)

| Capa | Tabla de créditos en el ensayo | Resultado |
|---|---|---:|
| Bronze consolidada | `bronze.creditos_hipotecarios_raw` | 83 122 filas físicas |
| Silver | `silver.creditos_hipotecarios_delta` | 76 936 registros válidos |
| Gold | `gold.fact_creditos` | 76 936 registros de negocio |

Bronze conserva 6 186 filas con todos los campos vacíos del origen, 2 026 en el CSV de 2023 y 4 160 en el de 2024. Silver las descarta. Silver y Gold registraron 76 936 identificadores de crédito distintos y cero nulos. El maestro UBIGEO se contó por separado, con 1 892 códigos únicos en Bronze y Silver. Silver registró 76 935 créditos homologados con INEI y uno sin coincidencia para el que conservó la geografía de origen. [Recuentos y datos de origen](../data/README.md#recuentos-de-la-primera-ingesta)

| Objeto de Gold | Filas verificadas |
|---|---:|
| `gold.fact_creditos` | 76 936 |
| `gold.dim_fecha` | 1 319 |
| `gold.dim_producto` | 5 |
| `gold.dim_ifi` | 23 |
| `gold.dim_ubicacion` | 367 |

Las claves de las cuatro dimensiones fueron únicas y no nulas. La comprobación de la tabla de hechos obtuvo cero referencias huérfanas para cada dimensión. La evidencia está en los archivos privados `validacion-medallion-*.json` y `conciliacion-bronze-*.json`.

## Cuatro casos de uso comprobados

Los cuatro ensayos siguieron a la primera ingesta en la instalación reconstruida. Los recuentos corresponden a Bronze consolidada de créditos, Silver de créditos y la tabla de hechos de Gold.

| Caso | Bronze antes → después | Silver antes → después | Gold antes → después |
|---|---:|---:|---:|
| 1. Incorporación | 83 122 → 83 125 | 76 936 → 76 939 | 76 936 → 76 939 |
| 2. Modificación | 83 125 → 83 125 | 76 939 → 76 939 | 76 939 → 76 939 |
| 3. Sin cambios | 83 125 → 83 125 | 76 939 → 76 939 | 76 939 → 76 939 |
| 4. Retiro lógico | 83 125 → 83 122 | 76 939 → 76 936 | 76 939 → 76 936 |

### Caso 1. Incorporación de un archivo nuevo

**Fecha y objetivo.** El 1 de diciembre de 2026 se ensayó la incorporación de tres créditos sintéticos de `Data_NCMV_PRUEBA_NUEVO.csv`.

**Procedimiento.** El sondeo manual en `simular` acreditó el mismo SHA-256 que el fixture y encontró un único `NUEVO / PREPARAR`. Los ocho históricos conservaron sus huellas y la decisión `NO_HACER_NADA`. El monitor envió un lote a Medallion, SETUP copió el fixture y las seis tareas terminaron correctamente.

**Resultado.** Las tres filas llegaron a Gold. En staging de créditos con coma, el recuento pasó de 56 108 a 56 111. Bronze consolidada releyó los siete CSV de créditos desde el Volume. La comparación de las columnas de negocio con `EXCEPT ALL` en ambos sentidos obtuvo cero diferencias en las filas históricas. Silver y Gold aplicaron los cambios al snapshot de prueba y conservaron las filas históricas. El checkpoint de `creditos_comma` conservó el commit y offset `0` y añadió `1`. Los otros dos flujos conservaron `0`. Los tres nuevos créditos se homologaron con INEI y se comprobaron cero referencias dimensionales huérfanas.

**Cierre y evidencia.** Antes de conciliar, el chequeo de solo lectura obtuvo nueve `SIN_CAMBIOS / NO_HACER_NADA`. El monitor registró `CONCILIADO` para el lote existente, sin generar otro. La auditoría del lote mostró un solo `ENVIO`. Las evidencias privadas están en `drive-alta-preenvio.json`, `drive-alta-preconciliacion.json`, `drive-alta-cierre.json` y `validacion-alta-*.json`. [Procedimiento de alta](EXECUTION.md#caso-1-incorporación-de-un-archivo-nuevo)

### Caso 2. Modificación del mismo archivo

**Fecha y objetivo.** La comprobación previa a la conciliación se registró el 1 de diciembre de 2026. El objetivo fue sustituir la versión del CSV de prueba conservando sus tres créditos y su identidad en Drive.

**Procedimiento.** Se creó una copia privada de tres filas a partir del fixture de alta. El cotejo actual confirmó que el único cambio de bytes fue la `TASA` del primer registro, de `8.50` a `8.51`. El archivo se actualizó mediante «Gestionar versiones» sobre el original, que conserva su nombre e ID según el procedimiento registrado. Las capturas JSON de sondeo conservan ruta, huella y decisión, y omiten el ID de Drive, por lo que este cotejo documental no permite comprobarlo de forma independiente. El sondeo detectó un único `MODIFICADO / PREPARAR`, con el nuevo SHA-256. Los ocho históricos conservaron `NO_HACER_NADA`.

**Resultado.** Bronze reconstruyó el consolidado. Silver y Gold aplicaron tres bajas y tres inserciones para ese snapshot. Gold publicó la tasa `8.51` y mantuvo tres créditos vigentes del archivo, sin duplicar sus IDs técnicos. Los 76 939 IDs de cada una de las dos capas eran distintos. Se conservaron las claves de las cuatro dimensiones, con cero referencias huérfanas y cero diferencias en las filas históricas. Los checkpoints conservaron sus commits y offsets.

**Cierre y evidencia.** El lote se concilió como `CONCILIADO`, con las nueve decisiones en `NO_HACER_NADA` y sin otro lote. La copia privada, `drive-caso2-preenvio.json`, `drive-caso2-conciliacion.json` y `validacion-caso2-*.json` acreditan la huella, el cambio de tasa, el CDF y la integridad. El fixture versionado de modificación tiene cuatro filas y conserva `8.50` en la primera. [Procedimiento de modificación](EXECUTION.md#caso-2-modificación-de-un-archivo-existente)

### Caso 3. Detección de archivos sin cambios

**Objetivo y procedimiento.** Tras conciliar el Caso 2, se comparó el estado antes y después de un sondeo manual en `simular`. La fecha exacta de la corrida no figura en las capturas revisadas.

**Resultado.** Las nueve huellas SHA-256 coincidieron con los valores del Caso 2. El monitor devolvió `SIN_CAMBIOS_VALIDOS` y nueve `SIN_CAMBIOS / NO_HACER_NADA`. El sondeo produjo cero lotes y cero ejecuciones de Medallion. Las capturas conservaron los mismos conteos, versiones Delta, checkpoints, rutas canónicas y registros de auditoría, sin envíos ni promociones nuevos.

**Evidencia.** `drive-caso3-sin-cambios.json`, `caso3-estado-antes.json`, `caso3-estado-despues.json` y `validacion-caso3.json`. [Procedimiento de sondeo sin cambios](EXECUTION.md#caso-3-archivos-sin-cambios)

### Caso 4. Detección de ausencia y retiro lógico

**Fecha y objetivo.** La solicitud de retiro se registró el 1 de diciembre de 2026. El ensayo distinguió el registro de la ausencia en Drive de la retirada de tres créditos ya publicados.

**Procedimiento.** El archivo de prueba se movió fuera de la raíz monitoreada. La simulación encontró `AUSENTE_EN_DRIVE / REPORTAR` y ocho decisiones `NO_HACER_NADA` con sus huellas históricas. Con cero candidatos, una corrida en `sincronizar` registró `SONDEO` con resultado `SIN_CAMBIOS_VALIDOS`, sin lote ni envío a Medallion. Los tres créditos siguieron publicados. Después se registró y aprobó una solicitud para `creditos_comma/Data_NCMV_PRUEBA_NUEVO.csv` y el SHA-256 vigente del Caso 2.

**Resultado.** El Job de retiro completó sus seis tareas y activó la exclusión para la ruta y huella solicitadas. Bronze consolidada, Silver y Gold dieron de baja tres filas y quedaron con cero filas vigentes del fixture. Silver y Gold registraron cada una tres bajas en CDF. Se comprobaron cero diferencias en las filas históricas. Se conservaron las huellas de los ocho archivos históricos, la copia canónica del fixture, las tres filas en staging crudo, las dimensiones y los checkpoints.

**Cierre y evidencia.** La auditoría registró `EXCLUSION_ACTIVA` y `CIERRE_VERIFICADO`, y la solicitud quedó `COMPLETADA`. La conciliación de este caso corresponde a ese cierre. La observación de Drive careció de lote. Las capturas `drive-caso4-ausencia.json`, `drive-caso4-registro.json`, `caso4-solicitud.json` y `validacion-caso4.json` respaldan las decisiones y el estado de las capas. El monitor seguía `PAUSED`, con `simular` como modo predeterminado. [Procedimiento de retiro](EXECUTION.md#caso-4-retiro-del-archivo-de-prueba)

## Limitaciones y aspectos por evaluar

- Durante un alta o una modificación, la implementación vuelve a leer los siete CSV históricos de créditos desde el Volume y reconstruye Bronze consolidada. Silver y Gold aplican el cambio al snapshot afectado. [Firma del inventario Bronze](DECISIONS.md#firma-del-inventario-bronze)
- La simulación devuelve `PENDIENTE` si existe un lote pendiente. La conciliación puede volver a listar Drive y preparar otro lote si encuentra cambios. Los ensayos comprobaron el alcance mediante la lectura previa y mantuvieron estable el origen. [Conciliación](OPERATIONS.md#conciliación-de-lotes)
- En la reconstrucción registrada, `bundle plan` sincronizó archivos. Para previsualizar los archivos, el procedimiento usa `bundle sync --dry-run --full`. La validación estricta puede preparar la ruta remota. [Validar y desplegar](EXECUTION.md#etapa-5-desplegar-y-verificar-el-bundle)
- La conexión de Drive de la instalación se usó para lectura. Las subidas, nuevas versiones y movimientos requirieron la intervención del operador. Las comprobaciones se acotan al Workspace y la configuración descritos. [Conexión de Drive](CONFIGURATION.md#google-drive-y-oauth)
- Las oportunidades por evaluar incluyen optimización de Bronze, eficiencia incremental, alcance de lotes, calidad de datos, observabilidad y automatización de la reproducción. Su evaluación requiere una propuesta con evidencia y criterios de aceptación. [Propuestas de mejora](../CONTRIBUTING.md#propuestas-de-mejora-y-evolución-del-proyecto)

## Conclusiones

La reconstrucción acreditó el despliegue de COMPLETA, la primera carga de los ocho CSV y cuatro comportamientos del monitor y de Medallion. Las comprobaciones por SHA-256, comparaciones Delta y referencias dimensionales documentaron qué cambió en cada caso y qué se conservó. Tras el retiro lógico, las tres capas volvieron al volumen inicial de créditos y los ocho archivos históricos conservaron sus huellas.

La evidencia cubre el entorno y las ejecuciones descritos. La reincorporación de un archivo retirado y las propuestas de evolución quedan fuera de este informe.

# Seguridad

## Credenciales y acceso a los datos

- Usa OAuth de Databricks para el perfil CLI. El inicio de sesión queda fuera del repositorio. Crea la conexión de Google Drive con una cuenta autorizada y el alcance de solo lectura indicado en [Configuración](CONFIGURATION.md#google-drive-y-oauth).
- Introduce el secreto OAuth únicamente en el asistente de Unity Catalog. Mantén fuera de Git los perfiles, tokens, JSON del cliente OAuth, exportaciones de configuración, URLs privadas, correos, Run IDs reales, Warehouse IDs y salidas de notebooks.
- Guarda el JSON de COMPLETA y el Bundle que genera bajo `.local/`. Introduce las URLs de Drive en variables de entorno de la terminal a la hora de desplegar. El ejemplo versionado usa un host de marcador.
- La identidad Google autorizada determina qué archivos puede leer la conexión. Usa una cuenta con acceso limitado a las carpetas destinadas a la sincronización. Los permisos de Databricks para utilizar la conexión se administran por separado.
- La distribución admite únicamente los ocho CSV históricos identificados por huella y los fixtures sintéticos declarados. Mantén fuera de Git otros extractos, respaldos y archivos de control. Revisa la procedencia y condiciones de redistribución de los datos históricos antes de publicar. [Procedencia y licencias](../data/README.md#procedencia-y-licencias)

## Permisos por responsabilidad

| Identidad | Acceso necesario en su ámbito |
|---|---|
| Administrador o propietario de recursos | Aprovisiona el catálogo, esquemas, Volumes y conexión, y asigna permisos a las identidades autorizadas. Para crear explícitamente objetos se requieren privilegios como `CREATE CATALOG`, `CREATE SCHEMA`, `CREATE VOLUME`, `CREATE TABLE` o `CREATE CONNECTION`, según el recurso. |
| Identidad Run as de Medallion | `USE CATALOG` y `USE SCHEMA` en los padres, `READ VOLUME` y `WRITE VOLUME` en los Volumes que utiliza, y `SELECT` o `MODIFY` en las tablas que lee o escribe. SETUP también ejecuta DDL y necesita permisos para las creaciones y cambios de propiedades correspondientes. Verifica esto incluso si algunos objetos ya existen. |
| Identidad Run as del monitor | Acceso a la conexión y carpetas autorizadas, lectura de tablas de evidencia, escritura de auditoría, lectura y escritura en `data_input` cuando sincroniza y permiso `CAN MANAGE RUN` sobre Medallion para enviar el lote. Para Google Drive en Standard, la documentación indica `USE CONNECTION`. Dedicated tiene requisitos distintos. |
| Operador del Bundle y de los Jobs | Acceso de escritura a su ruta del Workspace y permisos para crear o actualizar los Jobs que despliega. Para observar o disparar Jobs existentes se necesitan `CAN VIEW` o `CAN MANAGE RUN`, respectivamente. Pausar o reanudar horarios requiere administración del Job. |
| Solicitante y auditor | El solicitante opera con permiso de lectura del Volume y escritura limitada a la tabla de solicitudes, además de las lecturas que requiere la validación. El auditor consulta tablas y resultados con acceso de lectura. Ambos requieren `CAN USE` sobre el SQL Warehouse si ejecutan los scripts de consulta o registro. |

Confirma en el Workspace qué persona o identidad figura en **Run as** para cada Job. El Bundle de la distribución carece de un bloque `run_as` y de concesiones de permisos. Revisa quién puede ejecutar Medallion con acciones de aprobación y procesamiento. Los permisos del Job se aplican a la ejecución y sus parámetros, así que la revisión organizativa de esas acciones requiere acceso restringido al Job. [Privilegios de Unity Catalog](https://docs.databricks.com/aws/en/data-governance/unity-catalog/access-control/privileges-reference) · [Permisos de Volumes](https://docs.databricks.com/aws/en/volumes/privileges) · [Identidades y permisos de Jobs](https://docs.databricks.com/aws/en/jobs/privileges) · [Acceso a Google Drive](https://docs.databricks.com/aws/en/ingestion/google-drive)

El propietario de cada instalación debe verificar los permisos efectivos, los requisitos de su cuenta Google y los límites de la edición Databricks antes de habilitar el monitor o cargar datos reales.

# Configuración

## Modalidades

DEMO trabaja con archivos locales y carece de target. COMPLETA genera una copia privada de [la plantilla Bundle](../databricks.yml), con el target `publicacion` y los dos Jobs en modo de desarrollo.

| | DEMO | COMPLETA |
|---|---|---|
| Entrada | CSV sintéticos de `tests/fixtures/drive_sintetico/`. | Los siete CSV históricos y el maestro UBIGEO de `data/raw/` se cargan primero al Volume. Drive es el origen de los cambios posteriores. |
| Componentes que se ejecutan | Validación y planificación local. [Guía DEMO](DEMO.md) | Medallion y el monitor, primero en `simular`. |
| Recursos externos | Ninguno. | Workspace, catálogo, esquemas y Volumes. SQL Warehouse para aprovisionamiento y reportes. Google Drive con OAuth para el monitor. |

## Preparar COMPLETA

Usa un Workspace de pruebas propio con Unity Catalog. Desde la raíz, prepara los archivos privados a partir de los ejemplos versionados. Conserva los archivos existentes y comprueba que Git los ignore. [Entorno local](EXECUTION.md#etapa-3-preparar-el-entorno-local) · [Seguridad](SECURITY.md)

```powershell
New-Item -ItemType Directory -Path .local -Force | Out-Null
if (!(Test-Path .local/completa.json)) {
    Copy-Item -LiteralPath config/completa.example.json -Destination .local/completa.json
}
if (!(Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
git check-ignore .local/completa.json .env .venv/
```

Guarda en `.local/completa.json` la identidad del Workspace, los nombres físicos y la conexión. Guarda en `.env` las tres URLs autorizadas de Drive. La CLI conserva la autenticación en su archivo de perfiles. Mantén las credenciales y las salidas generadas fuera de Git y de los informes compartidos.

| Campo | Qué configurar |
|---|---|
| `workspace_host`, `perfil` | Host HTTPS del Workspace propio y alias CLI. Sustituye el host de marcador. |
| `bundle` | Nombre estable para tu instalación. La ruta remota depende del usuario, el nombre y el target. |
| `catalogo`, `esquemas` | Nombres físicos del catálogo y de los cuatro esquemas. El mapeo distribuido asigna `bronze → bronce`, `silver → plata`, `gold → oro` y `auditoria → control`. Conserva las claves y los nombres físicos de una instalación existente. Los identificadores admiten minúsculas, números y guiones bajos, con letra inicial. |
| `volumes` | Nombres físicos del Volume de entrada y el de checkpoints. Conserva las claves `data_input` y `checkpoints`. |
| `conexion_drive`, `jobs` | Nombre exacto de tu conexión nativa y nombres de presentación de los dos Jobs. Las claves de recursos `medallion` y `monitor_drive` siguen siendo las usadas por la CLI. |

### Catálogo físico y Bundle generado

| Nombre | Significado |
|---|---|
| `creditos_demo_lab` | Valor del campo `catalogo` en el [JSON de ejemplo publicado en GitHub](../config/completa.example.json). Copiar el ejemplo lo deja como valor provisional del JSON privado. |
| `creditos_uc_ejemplo` | Marcador base en los notebooks, el SQL y las utilidades versionadas. También fue el catálogo físico elegido expresamente para el ensayo reconstruido al configurar su JSON privado. |
| `creditos_mivivienda` | Nombre reservado que el preparador rechaza en el campo `catalogo`. |

El campo obligatorio `catalogo` de `.local/completa.json` determina el nombre efectivo. El preparador aplica ese valor y el mapeo de esquemas y Volumes a las referencias de Unity Catalog en los notebooks, scripts y SQL generados. `sql/aprovisionar.sql` se construye con el mismo mapeo, y el SETUP integrado usa esas referencias. El YAML generado fija el nombre del Bundle, host y perfil, y conserva el target `publicacion` en modo de desarrollo y las claves `medallion` y `monitor_drive`. [Preparador](../scripts/preparar_completa.py) · [Plantilla del Bundle](../databricks.yml)

La copia sale bajo `.local/`. Si la carpeta ya existe, el preparador rechaza la sobrescritura. Puedes elegir otra con `--salida`. Eso cambia la ruta local. Verifica la identidad y la raíz remota del Bundle antes de desplegar. [Validación y despliegue](EXECUTION.md#etapa-5-desplegar-y-verificar-el-bundle)

```powershell
$Config = Get-Content .local/completa.json -Raw | ConvertFrom-Json
$SalidaCompleta = 'completa'
uv run --locked python -B scripts/preparar_completa.py --config .local/completa.json --salida $SalidaCompleta
```

## Workspace y perfil CLI

En COMPLETA, usa el alias `perfil` y el host HTTPS `workspace_host` del JSON privado. Si el perfil ya existe, empieza por `databricks current-user me` con ese alias. Cuando haga falta autenticarlo, ejecuta `auth login` y completa el inicio de sesión OAuth en el navegador. La CLI guarda el perfil fuera del repositorio. Usa el mismo perfil en los comandos posteriores. [Autenticación de la CLI](https://docs.databricks.com/aws/en/dev-tools/cli/authentication)

```powershell
databricks auth login --host $Config.workspace_host --profile $Config.perfil
databricks current-user me --profile $Config.perfil
```

Confirma la identidad antes de cualquier operación remota. Si usas un archivo de perfiles independiente, configura `DATABRICKS_CONFIG_FILE` con su ruta absoluta en la misma terminal.

## Unity Catalog y Volumes

La salida generada incluye `sql/aprovisionar.sql` con los nombres de tu instalación. Ejecuta ese DDL en tu Workspace con una identidad autorizada para crear el catálogo, los esquemas y los dos Volumes antes de cargar archivos. El despliegue del Bundle sincroniza código y registra Jobs.

| Recurso | Cómo se prepara |
|---|---|
| Catálogo y esquemas | Usa los nombres del JSON. SETUP contiene el mismo DDL idempotente en la copia generada. |
| Volumes administrados | El Volume de entrada recibe los CSV en `incoming`. SETUP prepara las carpetas de clasificación y las rutas de estado del Volume de checkpoints. |
| Tablas de ingesta y auditoría | Las crean o completan los notebooks. El despliegue del Bundle sincroniza código y registra Jobs. |
| Control de retiros | Inicializa las tablas de solicitudes y control si usarás retiros. El script local requiere un SQL Warehouse. Consulta el orden en [Operación](OPERATIONS.md#control-de-retiros). |

## Google Drive y OAuth

Para reutilizar una conexión de Google Drive existente, comprueba su nombre exacto en Unity Catalog y escríbelo en `conexion_drive`. El preparador lo aplica en `drive_fuente.py`. Verifica que la identidad de ejecución del monitor tenga permiso de uso y que la cuenta OAuth pueda leer las carpetas autorizadas. La conexión configurada en el proyecto tiene alcance de solo lectura. Las subidas, nuevas versiones y movimientos corresponden al operador de Drive o a una integración de escritura autorizada. [Permisos por responsabilidad](SECURITY.md#permisos-por-responsabilidad)

Si el Workspace aún no tiene conexión, el administrador autorizado puede configurarla así.

1. Crea o selecciona un proyecto de Google Cloud, habilita Google Drive API y configura la pantalla de consentimiento con el alcance `https://www.googleapis.com/auth/drive.readonly`.
2. Crea un cliente OAuth de tipo **Web application**. Registra la URI de redirección formada por el host de tu Workspace y `/login/oauth/google.html`. Si la aplicación externa está en pruebas, autoriza como usuario de prueba la cuenta que concederá el acceso.
3. Abre **Catalog → External locations → Connections** en Databricks. Crea una conexión Google Drive con el nombre exacto de `conexion_drive` en tu JSON. Introduce el ID y secreto del cliente en el asistente y completa **Sign in with Google**.
4. Prepara una raíz `FONDO_MIVIVIENDA_DATA` con `CREDITOS_HISTORICOS` para `Data_NCMV_2018.csv` a `Data_NCMV_2024.csv` y `CATALOGOS` para `Lista_Ubigeos_INEI.csv`. Para empezar con la versión ya cargada al Volume, usa las mismas copias byte por byte de `data/raw/`. El monitor necesita tres URLs con IDs distintos y comprueba la carpeta padre. Las correcciones deben preservar nombre, clasificación y esquema. El monitor acepta UTF-8 y hasta 16 MiB por archivo. [Archivos y formatos](../data/README.md)

La disponibilidad de la conexión depende del Workspace y del cómputo. El conector nativo requiere Unity Catalog, Databricks Runtime 17.3 o posterior según la documentación del conector, y permisos de uso según el modo de acceso. Confirma su disponibilidad efectiva en el cómputo serverless de tu Workspace antes de planificar el piloto de Drive. Revisa [Seguridad](SECURITY.md) antes de conceder acceso. [Requisitos y configuración de Google Drive en Databricks](https://docs.databricks.com/aws/en/ingestion/google-drive)

## Edición y costos

La DEMO requiere solo cómputo local. En Free Edition el cómputo es serverless y está sujeto a cuotas, límites de concurrencia y restricciones de acceso de red. El Warehouse se usa para aprovisionar con SQL y para consultas y retiros. En una edición de pago, revisa el consumo del cómputo SQL y de Jobs, y considera el almacenamiento de respaldos y checkpoints antes de habilitar el horario del monitor. [Límites de Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)

## Parámetros configurables

| Clave | Dónde se usa | Valor distribuido |
|---|---|---|
| `google_drive_folder_url` | Raíz `FONDO_MIVIVIENDA_DATA`. Carga la URL directa con `BUNDLE_VAR_google_drive_folder_url`. | Vacío |
| `creditos_historicos_folder_url` | Subcarpeta `CREDITOS_HISTORICOS`. Carga la URL directa con `BUNDLE_VAR_creditos_historicos_folder_url`. | Vacío |
| `catalogos_folder_url` | Subcarpeta `CATALOGOS`. Carga la URL directa con `BUNDLE_VAR_catalogos_folder_url`. | Vacío |
| `modo_drive` | Parámetro del Job. Admite `simular` y `sincronizar`. | `simular` |
| `accion`, `id_solicitud`, `lote_drive` | Parámetros de Medallion. El monitor proporciona `lote_drive` cuando envía una ingesta. | `ingesta`, vacío, vacío |
| `--warehouse-id` | Opción de los scripts de solicitudes y de reportes. | Sin ID fijo |

Si vas a usar el monitor, carga las tres URLs antes de validar y desplegar. En `.env`, rellena cada variable con su URL autorizada, sin comillas y una por línea. Las tres claves de carpeta se definen como variables del Bundle y se transmiten al Job como parámetros. PowerShell las carga en la sesión actual. Mantén el horario `PAUSED` y `simular` como modo predeterminado. Los valores de despliegue quedan visibles para quienes puedan consultar la configuración del Job. [Ejemplo de variables](../.env.example) · [Definición de monitor_drive](../resources/monitor_drive.job.yml) · [Variables de Bundles](https://docs.databricks.com/aws/en/dev-tools/bundles/variables)

```powershell
$Drive = Get-Content -LiteralPath .env -Raw | ConvertFrom-StringData
$env:BUNDLE_VAR_google_drive_folder_url = $Drive.BUNDLE_VAR_google_drive_folder_url
$env:BUNDLE_VAR_creditos_historicos_folder_url = $Drive.BUNDLE_VAR_creditos_historicos_folder_url
$env:BUNDLE_VAR_catalogos_folder_url = $Drive.BUNDLE_VAR_catalogos_folder_url
```

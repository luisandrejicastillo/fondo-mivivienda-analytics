# Fondo MIVIVIENDA Analytics

Pipeline Medallion en Databricks que integra los CSV de colocaciones de créditos hipotecarios de Fondo MIVIVIENDA y el maestro geográfico UBIGEO en un modelo dimensional auditable.

## Problema que aborda

Los archivos históricos de créditos usan distintos delimitadores y la fuente carece de una clave de negocio estable por crédito. Al incorporar o corregir un archivo, se necesita identificar qué versión se publicó, mantener la trazabilidad y homologar la geografía de los registros.

## Objetivo general

Convertir los archivos de origen en datos aptos para análisis de créditos, con controles de integridad por SHA-256, trazabilidad por versión de archivo y actualización incremental del modelo dimensional.

## Arquitectura y flujo Medallion

```mermaid
flowchart LR
    H["CSV históricos del repositorio"] --> I["Volume de Unity Catalog · incoming"]
    D["Google Drive"] --> M["Monitor de cambios"]
    M --> I
    I --> S["SETUP · validación y clasificación"]
    S --> B["Bronze · Auto Loader y consolidación"]
    B --> L["Silver · snapshots tipados y homologación UBIGEO"]
    L -->|Delta CDF| G["Gold · hechos y dimensiones"]
```

SETUP valida cabeceras, delimitadores y huellas, y conserva respaldos para recuperar publicaciones. Bronze usa checkpoints por flujo. Silver reemplaza versiones completas de un archivo, y Gold aplica los cambios a partir de Delta Change Data Feed (CDF). El Job `monitor_drive` concilia lotes de cambios con el Job `medallion`. La auditoría registra las etapas y los retiros autorizados por ruta canónica y SHA-256. [Arquitectura](docs/ARCHITECTURE.md)

## Tecnologías

Python 3.12, PySpark, Delta Lake, Unity Catalog, Databricks Auto Loader, Lakeflow Jobs, Databricks CLI, Declarative Automation Bundles y Google Drive con OAuth. El entorno local usa Git y `uv`.

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `notebooks/` | SETUP, ingesta Bronze/Silver, Gold, control de retiros y monitor de Drive. |
| `databricks.yml`, `resources/` | Plantilla del Bundle y definiciones de los Jobs. |
| `config/`, `scripts/`, `sql/` | Configuración de ejemplo, utilidades y DDL de control. |
| `data/`, `tests/` | CSV históricos, manifiesto SHA-256, fixtures y pruebas automatizadas. |
| `docs/` | Guías técnicas y evidencias de reproducibilidad. |

## Requisitos previos

- **DEMO** requiere Python 3.12. Puedes usar `uv` para seleccionar el intérprete. [Instalación local](docs/INSTALLATION.md)
- **COMPLETA** requiere `uv`, Databricks CLI, un Workspace con Unity Catalog y cómputo compatible, y acceso a un SQL Warehouse para el aprovisionamiento y las consultas. Para ensayar el monitor, usa una conexión OAuth de solo lectura a las carpetas de Drive autorizadas. Verifica los requisitos de la edición del Workspace. [Configuración](docs/CONFIGURATION.md) · [Límites de Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)

## Modalidades de reproducción

- **DEMO local.** Usa la biblioteca estándar de Python para validar ocho CSV sintéticos, calcular sus huellas y simular decisiones de publicación. Desde la raíz, con Python 3.12, ejecuta `python -B scripts/demo_local.py`. [Guía DEMO](docs/DEMO.md)
- **COMPLETA.** Despliega el Bundle y carga desde `data/raw/` los siete CSV de créditos de 2018 a 2024 y el catálogo UBIGEO. Los cambios posteriores se prueban con el monitor de Google Drive. [Guía de ejecución](docs/EXECUTION.md) · [Datos de entrada](data/README.md#completa)

## Estado actual

Se verificaron el despliegue, la ingesta histórica y los cuatro casos de uso en un Workspace de ensayo. El monitor se distribuye pausado y con `simular` como modo predeterminado. [Informe de reproducibilidad](docs/informe_reproducibilidad.md)

## Primera ingesta histórica

| Capa | Resultado comprobado |
|---|---:|
| Bronze consolidada | 83 122 filas físicas |
| Silver de créditos | 76 936 registros válidos |
| Gold, tabla de hechos | 76 936 créditos |

Bronze conserva 6 186 filas vacías presentes en los CSV de origen. Silver las descarta antes de publicar. El maestro UBIGEO se carga por separado. [Inventario y huellas de entrada](data/README.md)

## Casos de uso comprobados

| Caso | Resultado observado |
|---|---|
| **1. Incorporación de un archivo** | Tres registros del CSV de prueba incorporados hasta Gold. |
| **2. Modificación del mismo archivo** | Tres registros reemplazados sin duplicación. El cambio de tasa de `8.50` a `8.51` llegó a Gold. |
| **3. Sondeo sin cambios** | Nueve archivos sin cambios, cero lotes y cero ejecuciones de Medallion. |
| **4. Retiro de un archivo** | La ausencia en Drive quedó registrada. El retiro lógico posterior dio de baja tres registros de Bronze consolidada, Silver y Gold. Se conservaron los ocho archivos históricos. |

## Documentación

| Guía | Qué encontrarás |
|---|---|
| [Ejecución](docs/EXECUTION.md) | Validación, despliegue, carga histórica y ensayos de Drive. |
| [Automatización con Codex](docs/CODEX_GUIDE.md) | Guía disponible con nueve prompts reutilizables para automatizar con Codex la preparación, la configuración, el despliegue, la ingesta, los casos de uso y la recuperación. |
| [Instalación](docs/INSTALLATION.md) | Herramientas, Python y entorno local. |
| [Configuración](docs/CONFIGURATION.md) | Perfil, catálogo, Volumes y OAuth. |
| [Arquitectura](docs/ARCHITECTURE.md) | Flujo, contratos de datos y orquestación. |
| [Decisiones técnicas](docs/DECISIONS.md) | Integridad, idempotencia y recuperación. |
| [Operación](docs/OPERATIONS.md) | Auditoría, retiros y diagnóstico. |
| [Seguridad](docs/SECURITY.md) | Credenciales, permisos y responsabilidades. |

## Licencia y contribución

El código y la documentación originales de Luis Andre Jiménez Castillo se distribuyen bajo la licencia [MIT](LICENSE). Los CSV históricos de créditos se atribuyen a Fondo MIVIVIENDA S.A. y se publican en el Portal Nacional de Datos Abiertos del Perú. [Conjunto oficial](https://www.datosabiertos.gob.pe/dataset/colocaciones-de-los-cr%C3%A9ditos-mivivienda) · [Procedencia y licencias de los datos](data/README.md#procedencia-y-licencias)

Databricks Connect se instala por separado y se distribuye bajo la licencia de Databricks. [Databricks Connect](https://pypi.org/project/databricks-connect/)

Para preparar cambios y ejecutar las pruebas locales, consulta las [guías de contribución](CONTRIBUTING.md).

Prueba de contribución externa mediante fork.

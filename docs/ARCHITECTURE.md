# Arquitectura

Cada snapshot corresponde a una versión de un archivo completo. Como el origen carece de una clave de negocio estable por crédito, la unidad de reemplazo es el snapshot. La identidad usada para conciliación y exclusiones es **ruta canónica relativa más SHA-256 del contenido**. Una versión nueva en la misma ruta puede publicarse si su huella pasa las validaciones y carece de una exclusión activa.

## Componentes y flujo de datos

El diagrama presenta las fuentes y rutas de ingesta, las capas Medallion en Databricks y los consumidores analíticos, distinguiendo los componentes ensayados de los no verificados.

![Arquitectura general de Fondo MIVIVIENDA Analytics](../.archify/image/fondo-mivivienda-analytics-arquitectura-general.png)

[Abrir diagrama interactivo de arquitectura general](../.archify/architecture-fondo-mivivienda-20261207-123513/fondo-mivivienda-analytics.html)

| Componente | Responsabilidad |
|---|---|
| [Diagnóstico de Drive](../notebooks/04_TEST_GOOGLE_DRIVE.ipynb) | Lista y lee los siete CSV con nombres de 2018 a 2024 y el maestro geográfico. Verifica metadatos, esquema, número de filas y huella. Es un diagnóstico interactivo. |
| [Monitor](../notebooks/05_MONITOR_GOOGLE_DRIVE.py), [fuente Drive](../notebooks/drive_fuente.py) y [sincronización](../notebooks/sincronizar_drive.py) | Listan metadatos antes de descargar. Reutilizan una huella acreditada cuando coinciden ID de archivo, versión y tamaño. El monitor simula decisiones o prepara objetos por SHA-256 y registra un lote para Medallion. |
| [Preparación y cierre](../notebooks/03_CONTROL_RETIROS.ipynb) | Promueve un lote Drive a `incoming` antes de SETUP o prepara un retiro autorizado. El cierre verifica la conciliación del retiro. |
| [SETUP](../notebooks/00_SETUP.ipynb) | Inicializa objetos, valida CSV, clasifica por cabecera y delimitador, verifica copias canónicas y registra el inventario. Gestiona respaldos y recuperación de publicaciones. |
| [Bronze y Silver](../notebooks/01_INGESTA_SILVER.ipynb) | Auto Loader lee las carpetas canónicas del Volume mediante checkpoints separados. Bronze consolida staging crudo validado. Silver publica snapshots tipados, aplica la homologación geográfica y escribe con `replaceWhere`. |
| [Gold](../notebooks/02_INGESTA_GOLD.ipynb) | Lee CDF de Silver, identifica los snapshots afectados y actualiza dimensiones y hechos. Registra la versión Silver consumida tras completar las escrituras. |
| [Verificación de publicación](../notebooks/publicacion_volume.py) y [control de retiros](../notebooks/retiros_snapshot.py) | Comparten las comprobaciones de integridad y los controles de exclusión, trazabilidad, precondiciones y reconciliación. |

El diagrama muestra el flujo desde la entrada y SETUP, a través de Bronze, Silver y Gold, hasta los recursos semánticos y la auditoría transversal.

![Procesamiento de datos mediante arquitectura Medallion](../.archify/image/procesamiento-de-datos-arquitectura-medallion.png)

[Abrir diagrama interactivo del procesamiento Medallion](../.archify/diagrams/03-procesamiento-medallion/procesamiento-medallion.html)

El estado de las publicaciones de Drive se registra en auditoría. El código guarda objetos de preparación identificados por huella en `_sincronizacion_drive` y SETUP conserva evidencia de recuperación en `_actualizaciones_setup`. Las tres carpetas canónicas de entrada son `creditos_comma`, `creditos_semicolon` y `ubigeo`, debajo de `data_input`. Auto Loader lee desde el Volume.

La carga inicial de COMPLETA parte de ocho archivos planos en `data/raw/`. Los archivos se cargan intactos en `incoming` del Volume. SETUP asigna las rutas canónicas por cabecera, delimitador y nombre del maestro. Silver homologa por UBIGEO y mantiene la geografía del crédito cuando falta coincidencia. El Bundle sincroniza código y DDL de los Jobs. [Lote histórico y contrato](../data/README.md) · [Carga inicial](EXECUTION.md#2-primera-ingesta-completa)

## Orquestación

```mermaid
flowchart TD
    M["monitor_drive · sondear_drive"] -->|"lote con cambios válidos"| P["medallion · preparar"]
    D["Ingesta manual o acción de control"] --> P
    P --> C{"continuar · ejecutar_pipeline = si"}
    C -->|Sí| S["setup"]
    S --> B["silver · incluye Bronze"]
    B --> G["gold"]
    P --> X["cerrar · ALL_DONE"]
    G --> X
```

- Medallion admite una ejecución concurrente y tiene cola habilitada. El parámetro `accion` controla si prepara ingesta o gestiona retiros. La condición permite omitir SETUP, Silver y Gold cuando la acción termina en preparación.
- El monitor tiene una ejecución concurrente, cola desactivada y un timeout de 1 800 segundos. El YAML establece un sondeo cada seis horas en `America/Lima`, pausado por defecto. El ID del Job Medallion se resuelve a partir del Bundle.
- Cada lote Drive usa su UUID como token de idempotencia de `run_now`. El monitor conserva el recibo del envío y busca el Run ID existente. Una ejecución posterior concilia el lote pendiente antes de preparar otro.

## Integridad, idempotencia y recuperación

1. **Archivos e inventario.** Se verifican tamaño y SHA-256. Una discrepancia sin resolver bloquea la publicación y conserva la evidencia necesaria para recuperarla. [Publicación segura](DECISIONS.md#publicación-y-recuperación-en-el-volume)
2. **Bronze.** La firma del inventario permite omitir una escritura cuando se acredita la misma entrada. El staging histórico conserva trazabilidad. [Firma de Bronze](DECISIONS.md#firma-del-inventario-bronze)
3. **Silver.** El commit Delta documenta las huellas publicadas. Los cambios de INEI y las promociones de esquema aprobadas tienen caminos de reproceso propios. [Evidencia Delta en Silver](DECISIONS.md#evidencia-delta-en-silver)
4. **Gold.** La marca de consumo de CDF avanza después de escribir dimensiones y hechos. Los retiros se concilian con las versiones y recuentos de las capas afectadas. [Consumo de CDF en Gold](DECISIONS.md#consumo-de-cdf-en-gold)

Las capas escriben en commits separados. Los registros de control preservan la evidencia de cada etapa para reanudar un retiro o conciliar un lote cuando una ejecución se interrumpe entre commits.

## Evidencia operativa

`auditoria.inventario_archivos_fuente` registra archivos y huellas. `auditoria.ejecuciones_etl` correlaciona etapas y lotes con `detalle.id_ejecucion_job`. `auditoria.schema_evolution` registra promociones. Las tablas `solicitudes_eliminacion` y `control_retiros_snapshot` acreditan las acciones y exclusiones de retiro. El [manual de operación](OPERATIONS.md) explica cómo consultar estas evidencias y qué recuperar ante fallos.

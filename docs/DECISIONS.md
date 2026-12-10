# Decisiones técnicas

## Publicación y recuperación en el Volume

SETUP valida clasificación, delimitador, tamaño y SHA-256. Una corrección debe conservar la clasificación y la ruta canónica. Para sustituir una versión, SETUP verifica la recepción en un temporal del driver, conserva el respaldo y la intención bajo `_actualizaciones_setup` y verifica la versión previa antes de publicar.

La publicación comprueba el tamaño y la huella en el montaje. Si hay una discrepancia o se pierde la respuesta de carga, contrasta los bytes mediante Files API. Una copia parcial o una discrepancia persistente bloquea el lote. El registro `VERIFICACION_VOLUMEN` permite comparar ruta, fase, huella esperada, lecturas, reintentos y decisión. En el inventario, `detalle` conserva la categoría del error, el código de servicio y el contexto que se pudo recuperar. Los detalles sensibles se filtran.

El reintento consulta la intención y verifica las versiones canónica y respaldada antes de continuar. Si ambas lecturas y la recepción acreditan la versión nueva, puede completar el evento `MODIFICADO` sin volver a copiar. Una copia parcial o ambigua exige resolver la discrepancia antes de continuar. Mantén estable `incoming`, conserva respaldos y checkpoints y espera la confirmación del inventario antes de ejecutar Silver. El Volume, Files API y el inventario Delta se coordinan mediante evidencia porque escriben en operaciones independientes. [Files API](https://docs.databricks.com/api/workspace/files/upload)

Una ausencia de `incoming` genera `ELIMINADO_ORIGEN / REPORTAR` y conserva la copia canónica. Una ausencia detectada en Drive genera `AUSENTE_EN_DRIVE` y conserva la versión publicada. Un flujo sin entradas válidas, un duplicado o una discrepancia de integridad puede bloquear el lote por su propia validación. Las bajas de datos se tramitan mediante el proceso autorizado de retiros. [Operación](OPERATIONS.md#control-de-retiros)

## Firma del inventario Bronze

Bronze calcula una firma ordenada sobre nombre, clasificación y SHA-256 de los archivos de créditos. La guarda en `userMetadata` del commit de la tabla consolidada. Con la misma firma omite el reemplazo consolidado. El staging y los checkpoints de Auto Loader mantienen su actividad y trazabilidad. Una firma ausente o un cambio acreditado obliga a consolidar. Durante una recomposición, Bronze verifica la copia canónica de nombres ya conocidos para recoger correcciones posteriores a la primera lectura de Auto Loader.

## Evidencia Delta en Silver

Silver compara el inventario validado de SETUP con la evidencia de la versión vigente en Delta. Cada commit de datos registra `version_evidencia_snapshots` y el mapa `evidencia_snapshots` por nombre de archivo con SHA-256, recuento y promociones aplicadas. La evidencia y el reemplazo completo por snapshot se publican en el mismo commit. Una escritura fallida conserva la última evidencia acreditada. [Metadatos de commit](https://docs.databricks.com/aws/en/tables/operations/custom-metadata)

Una coincidencia de nombre, huella y promociones permite omitir el reemplazo aunque el último inventario aún indique `NUEVO`. Silver verifica de nuevo los bytes canónicos alrededor de la materialización de staging y valida sus nombres y recuentos. Normaliza `PLAZOS` como entero solo cuando la fracción está compuesta por ceros. La validación ANSI conserva el rechazo de fracciones no enteras y valores fuera de rango.

Si cambia el maestro INEI, Silver vuelve a homologar los snapshots vigentes desde su geografía original. Cuando esa es la única causa del reproceso, conserva los IDs técnicos. La huella de INEI en el commit de créditos permite reintentar la publicación del maestro si esa escritura independiente falla. Una promoción de esquema aprobada selecciona su snapshot aunque los bytes del CSV sean idénticos. [Reemplazo selectivo en Delta](https://docs.databricks.com/aws/en/delta/selective-overwrite)

## Reconstrucción de evidencia en Silver

Una restauración, una escritura sin metadatos compatibles o la retención del historial pueden dejar snapshots sin evidencia verificable. Silver bloquea y enumera los nombres afectados. Confirma un inventario vigente y copias canónicas estables antes de autorizar una ejecución excepcional con `reconstruir_evidencia_silver=true`. Puede reasignar IDs técnicos a los snapshots reconstruidos y generar CDF. Después, revisa `DESCRIBE HISTORY` y `userMetadata` del commit, devuelve el indicador a `false` y verifica que el mismo lote omita otro reemplazo de datos. [Historial de Delta](https://docs.databricks.com/aws/en/tables/history)

## Consumo de CDF en Gold

Gold fija la misma versión de Silver para leer CDF y para recomponer los snapshots. Propaga bajas completas solo con evidencia en CDF y ausencia en esa versión fijada. Un lote mixto incluye bajas y reemplazos en el predicado acotado. Un lote de solo bajas aplica un `DELETE` por nombres acreditados. Gold verifica los recuentos por snapshot y registra el marcador de consumo después de escribir dimensiones y hechos. La dimensión geográfica puede actualizar descripciones conservando el identificador de UBIGEO.

Si se pierde la ventana de CDF o hay un marcador histórico adelantado, valida la versión de Silver antes de autorizar una reconstrucción con `reconstruir_gold=true`. Devuelve el indicador a `false` tras conciliar el modelo y la auditoría. Los commits separados y el staging compartido requieren una sola ejecución de Medallion por instalación. [Change Data Feed](https://docs.databricks.com/aws/en/tables/features/change-data-feed)

Los casos con apóstrofos en nombres dentro de los predicados de Silver y Gold tienen cobertura local del texto generado. Su interpretación por Spark y Delta se debe verificar en el piloto remoto. [Literales de texto de Databricks](https://docs.databricks.com/aws/en/sql/language-manual/data-types/string-type)

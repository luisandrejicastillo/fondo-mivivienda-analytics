# Auditoría documental y plan de integración de diagramas

**Fecha de revisión:** 10 de diciembre de 2026  
**Alcance:** README principal, todos los archivos Markdown bajo `docs/`, los cinco PNG indicados y sus cinco originales HTML. Se consultaron además las guías de recursos semánticos y Genie para contrastar las relaciones de consumo que muestran los diagramas.

## Resumen ejecutivo

El repositorio dispone de documentación con responsabilidades diferenciadas: el README presenta el proyecto; `ARCHITECTURE.md` describe sus componentes, flujo y controles; `EXECUTION.md` guía el despliegue y la reproducción; `OPERATIONS.md` trata auditoría, conciliación y recuperación; y el informe de reproducibilidad registra resultados de un Workspace de ensayo. Las guías de recursos semánticos y Genie complementan la documentación técnica con los procedimientos y límites de esos componentes.

Los cinco PNG existen en `.archify/image/` y se localizaron los cinco diagramas HTML correspondientes. Se recomienda no insertar los PNG en el README. Para evitar duplicación, cada imagen debería tener un único lugar canónico: los diagramas generales y Medallion en la guía de arquitectura; el flujo de ingesta en la guía de ejecución; el modelo Gold en la guía semántica; y el consumo analítico en la guía de Genie, con una advertencia visible sobre lo que no está verificado.

La principal cautela documental corresponde al diagrama de consumo: representa que Genie consulta `MV_COLOCACIONES`, pero la guía de Genie indica que sus ejemplos consultan la Metric View, funciones SQL especializadas o tablas Gold y que no existe una exportación completa que acredite la configuración actual del espacio. El diagrama debe leerse como arquitectura documentada o prevista, no como prueba de conexiones activas.

Esta auditoría compara los documentos y las imágenes disponibles. No valida notebooks, código de implementación, consultas ejecutadas ni el estado de un Workspace, Power BI o un espacio Genie.

## 1. Material revisado y estado del repositorio

### README principal

El [README.md](../README.md) contiene 14 secciones y resume el propósito, el problema, los objetivos, la arquitectura Medallion, el modelo Gold, los recursos semánticos, las experiencias de consumo, tecnologías, requisitos, reproducción, resultados y documentación.

Las referencias a los cinco diagramas HTML se distribuyen en las secciones 4–7, junto a la explicación del componente. El README también presenta enlaces WEBM en esas secciones y repite los nombres de las animaciones en una tabla de la sección 13. No incluye los PNG. Como documento de entrada, su estructura ya ofrece acceso a las guías técnicas sin necesidad de reproducir allí las imágenes.

### Archivos Markdown de `docs/`

Se encontraron diez documentos Markdown bajo `docs/` y sus subcarpetas; no se encontraron otros Markdown dentro de ese árbol.

| Documento | Propósito, estructura y temas principales |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Describe los componentes y el flujo de datos, la carga inicial, la orquestación, la idempotencia, la integridad, la recuperación y la evidencia operativa. Incluye una tabla de componentes, un diagrama Mermaid de orquestación y enlaces a decisiones y operación. |
| [CONFIGURATION.md](CONFIGURATION.md) | Distingue DEMO y COMPLETA y explica la preparación privada de la instalación, catálogo y Bundle, Workspace, Unity Catalog, Volumes, conexión OAuth a Drive, costos y parámetros. Es una guía de configuración, no una descripción gráfica del pipeline. |
| [CODEX_GUIDE.md](CODEX_GUIDE.md) | Define reglas para delegar tareas con Codex y ofrece prompts por etapas: entorno, configuración, despliegue, ingesta, casos de Drive y diagnóstico. Complementa `EXECUTION.md` y `OPERATIONS.md`; no es el documento canónico de arquitectura. |
| [DECISIONS.md](DECISIONS.md) | Registra decisiones técnicas de publicación y recuperación en Volume, firma de Bronze, evidencia y reconstrucción de Silver, y consumo de CDF en Gold. Explica comportamientos y criterios operativos específicos. |
| [DEMO.md](DEMO.md) | Documenta la simulación local con CSV sintéticos, comandos, resultados esperados y límites respecto de PySpark, Auto Loader y el Job de producción. Remite a arquitectura y contribución. |
| [EXECUTION.md](EXECUTION.md) | Guía reproducible de nueve etapas: requisitos, clonación, entorno local, configuración, despliegue, primera ingesta, cuatro casos funcionales de Drive, operación y solución de problemas. Contiene procedimientos y verificaciones paso a paso. |
| [INSTALLATION.md](INSTALLATION.md) | Cubre herramientas, clonación, Python 3.12, `uv`, dependencias y configuración de VS Code. Remite a DEMO o a las guías de configuración y ejecución. |
| [OPERATIONS.md](OPERATIONS.md) | Explica auditoría y consultas, estados de Jobs, modos del monitor, verificación de escenarios, conciliación, retiros, recuperación y errores frecuentes. Se enfoca en la evidencia necesaria para operar y diagnosticar. |
| [SECURITY.md](SECURITY.md) | Trata credenciales, acceso a datos y permisos por identidad: administración, Run as, operador, solicitante y auditor. Complementa configuración y ejecución. |
| [informe_reproducibilidad.md](informe_reproducibilidad.md) | Registra el alcance de una reconstrucción, resultados de ingesta, conteos por capa, pruebas y cuatro casos de Drive, limitaciones y conclusiones. Distingue evidencia de ensayo de disponibilidad productiva. |

### Documentación complementaria consultada

Además del inventario obligatorio, se leyeron [resources/semantic/README.md](../resources/semantic/README.md) y [resources/genie/README.md](../resources/genie/README.md). La primera identifica las cinco tablas Gold, el orden de preparación semántica, la Metric View y las funciones PN. La segunda describe el System Prompt, nueve ejemplos y la ausencia de `serialized_space` o de una exportación completa de Genie. Son destinos más específicos para los diagramas Gold y de consumo que las guías generales.

### Imágenes y versiones interactivas

Los cinco PNG especificados y los cinco HTML listados en la matriz de la sección 4 se encontraron en las rutas indicadas. Los HTML tienen títulos que corresponden a sus respectivos diagramas. En el momento de la revisión, `.archify/image/` aparecía como contenido sin seguimiento de Git. El estado local también mostraba cambios preexistentes ajenos a esta auditoría, incluidas eliminaciones de los cinco WEBM referenciados por el README; no se modificaron ni se restauraron.

## 2. Relación entre los documentos

- El README es el índice de presentación y enlaza a las guías de arquitectura, configuración, ejecución, operación, seguridad y reproducibilidad.
- `ARCHITECTURE.md` explica el flujo conceptual y el papel de los componentes; `DECISIONS.md` profundiza en mecanismos concretos de integridad, idempotencia y recuperación.
- `EXECUTION.md` convierte el diseño en pasos reproducibles. `OPERATIONS.md` desarrolla la lectura de auditoría, la conciliación y la recuperación que esos pasos requieren.
- `CONFIGURATION.md` e `INSTALLATION.md` preparan prerrequisitos diferentes: recursos y credenciales de Databricks frente al entorno local.
- `DEMO.md` delimita la simulación local, mientras que `EXECUTION.md` cubre COMPLETA en Databricks.
- `informe_reproducibilidad.md` aporta evidencia histórica de una ejecución; no sustituye las instrucciones normativas de `EXECUTION.md` ni la guía operativa.
- `CODEX_GUIDE.md` reutiliza las guías anteriores para tareas asistidas y añade controles de autorización y seguridad.
- `SECURITY.md` es transversal y se enlaza desde configuración, ejecución y operación.
- Las guías de `resources/semantic/` y `resources/genie/` documentan el consumo semántico y conversacional de forma más específica que los documentos generales.

## 3. Evaluación de los cinco diagramas

### 3.1 Arquitectura general

El PNG [fondo-mivivienda-analytics-arquitectura-general.png](../.archify/image/fondo-mivivienda-analytics-arquitectura-general.png) presenta el recorrido desde los CSV históricos y UBIGEO, junto con la ruta complementaria de Google Drive, hasta `incoming`, SETUP, Auto Loader, Bronze, Silver, Gold, Metric View, Power BI y Genie. También añade etiquetas sobre qué partes están implementadas, ensayadas, documentadas o no verificadas.

Es un mapa de alto nivel que complementa el inventario de componentes y el diagrama de orquestación Mermaid existentes en `ARCHITECTURE.md`. Conviene conservar las etiquetas de estado y no presentarlo como garantía de disponibilidad continua: la documentación limita los resultados a ensayos y declara que las conexiones de consumo no quedan acreditadas por el repositorio.

### 3.2 Ingesta y sincronización de archivos fuente

El PNG [ingesta-y-sincronización-de-archivos-fuente.png](../.archify/image/ingesta-y-sincronización-de-archivos-fuente.png) separa las fuentes, el sondeo de Drive, la decisión basada en integridad y SHA-256, la preparación de lotes, la recepción en `incoming` con SETUP, Auto Loader/Bronze y la auditoría. También representa rutas de ausencia, sin cambios y rechazo.

Es especialmente útil antes de los casos de Drive de `EXECUTION.md`: permite relacionar el sondeo y la decisión con los pasos posteriores, sin sustituir el procedimiento detallado. La guía y `OPERATIONS.md` documentan el horario pausado, el modo `simular`, la conexión de solo lectura y los escenarios ensayados; por ello, el gráfico debe conservar la distinción entre ejecución probada y operación productiva permanente.

### 3.3 Procesamiento Medallion

El PNG [procesamiento-de-datos-arquitectura-medallion.png](../.archify/image/procesamiento-de-datos-arquitectura-medallion.png) ordena el flujo en entrada/control, Bronze, Silver, Gold y semántica/auditoría. Muestra SETUP, los flujos de Auto Loader, snapshots, homologación UBIGEO, CDF y las dependencias desde Gold hacia Metric View y auditoría.

Su función es explicar el movimiento de datos entre capas. Complementa la tabla de componentes de `ARCHITECTURE.md`; no debería duplicarse en ejecución u operación. Las etiquetas del diagrama sobre ejecución de Metric View deben leerse junto con la guía semántica, que especifica que su preparación es manual y que la estructura local de notebooks no demuestra su ejecución en Databricks.

### 3.4 Modelo dimensional Gold

El PNG [modelo-dimensional-gold-fondo-mivivienda.png](../.archify/image/modelo-dimensional-gold-fondo-mivivienda.png) muestra la tabla `fact_creditos`, las dimensiones `dim_fecha`, `dim_producto`, `dim_ifi` y `dim_ubicacion`, sus campos y relaciones. La leyenda indica claves lógicas y aclara que no equivalen a constraints físicos.

La imagen aporta detalle de estructura que el README resume nombrando la tabla de hechos y las cuatro dimensiones. Es pertinente junto a la preparación semántica porque `00_SETUP` valida precisamente las cinco tablas Gold antes de crear los recursos semánticos. Los nombres se contrastaron con el README y la guía semántica; la correspondencia completa de tipos, columnas y cardinalidades con el esquema ejecutado no se validó contra código ni contra un Workspace.

### 3.5 Consumo analítico

El PNG [Consumo analítico de Fondo MIVIVIENDA.png](../.archify/image/Consumo%20anal%C3%ADtico%20de%20Fondo%20MIVIVIENDA.png) presenta Gold como origen de Power BI y la Metric View `MV_COLOCACIONES` como acceso de Genie. El diagrama resume una relación funcional de consumo, no la configuración exportada de esas plataformas.

La guía de Genie dice que el System Prompt permite seleccionar entre la Metric View, funciones SQL especializadas y tablas Gold; los ejemplos también se distribuyen entre Metric View y funciones. Además, aclara que no hay `serialized_space` ni una exportación completa que demuestre qué está incorporado en un espacio concreto. Por tanto, la afirmación «Genie consulta la Metric View» no debe interpretarse como ruta exclusiva ni como conexión actualmente verificada. La guía semántica también indica que las funciones SQL consultan Gold directamente y no dependen técnicamente de la Metric View.

## 4. Matriz de correspondencia e integración recomendada

La recomendación asigna un único documento canónico a cada PNG. Los destinos de los diagramas dimensional y de consumo son guías técnicas existentes fuera de `docs/`, revisadas por su relación directa con el contenido representado.

| Diagrama PNG | Qué explica | Documento y sección existente recomendados | HTML interactivo correspondiente | Valor y criterio de no duplicación |
|---|---|---|---|---|
| [`fondo-mivivienda-analytics-arquitectura-general.png`](../.archify/image/fondo-mivivienda-analytics-arquitectura-general.png) | Fuentes, ruta opcional de Drive, pipeline, recursos semánticos y consumo. | [docs/ARCHITECTURE.md](ARCHITECTURE.md), `## Componentes y flujo de datos`, inmediatamente después del párrafo introductorio y antes de la tabla de componentes. | [fondo-mivivienda-analytics.html](../.archify/architecture-fondo-mivivienda-20261207-123513/fondo-mivivienda-analytics.html) | Orienta al lector antes del detalle por componente. Mantener el Mermaid de `## Orquestación` para la secuencia de Jobs; no replicar el PNG en el README. |
| [`ingesta-y-sincronización-de-archivos-fuente.png`](../.archify/image/ingesta-y-sincronizaci%C3%B3n-de-archivos-fuente.png) | Fuentes, sondeo, decisión, lote, recepción, SETUP, ingesta y auditoría, incluidos caminos alternativos. | [docs/EXECUTION.md](EXECUTION.md), `## Etapa 7. Reproducir los cuatro casos funcionales`, después del párrafo inicial y antes de `### Preparar la línea base de Drive`. | [ingesta-sincronizacion.html](../.archify/diagrams/02-ingesta-sincronizacion/ingesta-sincronizacion.html) | Da contexto visual a los cuatro casos que se operan en esa etapa. La carga inicial ya está explicada en Etapa 6; el diagrama no reemplaza sus comandos ni verificaciones. |
| [`procesamiento-de-datos-arquitectura-medallion.png`](../.archify/image/procesamiento-de-datos-arquitectura-medallion.png) | Proceso desde SETUP hasta Gold, con Auto Loader, Bronze, Silver, CDF y auditoría. | [docs/ARCHITECTURE.md](ARCHITECTURE.md), `## Componentes y flujo de datos`, después de la tabla de componentes y antes del texto que desarrolla el registro de Drive y las rutas canónicas. | [procesamiento-medallion.html](../.archify/diagrams/03-procesamiento-medallion/procesamiento-medallion.html) | Detalla el flujo de capas después del mapa general y del inventario de responsabilidades. No duplicarlo en `EXECUTION.md`; esa guía puede enlazar a la sección de arquitectura. |
| [`modelo-dimensional-gold-fondo-mivivienda.png`](../.archify/image/modelo-dimensional-gold-fondo-mivivienda.png) | Hechos, dimensiones, atributos y relaciones del esquema estrella Gold. | [resources/semantic/README.md](../resources/semantic/README.md), entre `## Ubicación oficial` y `## Orden de ejecución`. | [modelo-dimensional-gold.html](../.archify/diagrams/04-modelo-dimensional/modelo-dimensional-gold.html) | Explica las tablas Gold que los notebooks semánticos validan y utilizan. Mantenerlo aquí evita duplicar el modelo en la guía de operación. |
| [`Consumo analítico de Fondo MIVIVIENDA.png`](../.archify/image/Consumo%20anal%C3%ADtico%20de%20Fondo%20MIVIVIENDA.png) | Relación entre Gold, Power BI, la Metric View y Genie. | [resources/genie/README.md](../resources/genie/README.md), `## Relación con la configuración del espacio Genie`, después de la explicación de que no existe una exportación completa. | [consumo-analitico-final.html](../.archify/diagrams/05-consumo-analitico/consumo-analitico-final.html) | Acompaña el contexto de la experiencia conversacional. Debe llevar una nota de que la relación representada no demuestra conexión activa y de que los ejemplos Genie usan más de una ruta de consulta. |

En cada destino, la presentación recomendada es insertar el PNG con texto alternativo descriptivo y colocar a continuación un enlace explícito a la versión HTML. Por ejemplo, desde `docs/ARCHITECTURE.md`: `![Arquitectura general](../.archify/image/fondo-mivivienda-analytics-arquitectura-general.png)` y `[Abrir versión interactiva (HTML)](../.archify/architecture-fondo-mivivienda-20261207-123513/fondo-mivivienda-analytics.html)`. Para las imágenes en `docs/`, la ruta desde el documento hasta `.archify/` sube un nivel (`../.archify/`). Para las guías en `resources/semantic/` y `resources/genie/`, sube dos niveles (`../../.archify/`). Los espacios y caracteres acentuados del nombre del PNG de consumo deben codificarse en el destino Markdown; el nombre del archivo no se cambia.

## 5. Recomendaciones para el README principal

1. No insertar los cinco PNG en el README. Mantener allí la narrativa de presentación, el propósito, el resumen Medallion y los enlaces a las guías.
2. Conservar, si se considera útil, un enlace conciso desde la sección temática hacia el documento técnico canónico; no repetir la imagen, su descripción detallada ni su HTML en varias secciones.
3. Evitar el inventario repetido de animaciones de la sección 13 si ya se mantienen enlaces junto a los temas en las secciones 4–7. En el README basta una orientación breve a la documentación y los recursos visuales.
4. Mantener la diferencia entre el flujo principal de archivos incorporados manualmente a `incoming` y la ruta complementaria de Google Drive. El README ya establece esa distinción.
5. Si se conservan referencias WEBM, revisar su disponibilidad antes de publicar: en el estado local inspeccionado, Git reportaba los cinco archivos de `.archify/gif/` como eliminados, aunque el README aún los enlaza. Este punto es previo y separado de la integración de los PNG.

## 6. Hallazgos y límites documentales relevantes

- La documentación diferencia la DEMO local de la ejecución COMPLETA en Databricks, y separa el pipeline de la preparación manual de recursos semánticos, Power BI y Genie.
- `ARCHITECTURE.md` ya incluye un Mermaid de orquestación. El diagrama general y el de Medallion aportan vistas distintas; no deberían sustituir el flujo de Jobs ni repetirse en otros documentos.
- La mayoría de las guías y el informe de reproducibilidad describen ensayos y procedimientos. Sus resultados no acreditan el estado operativo actual de un Workspace.
- La imagen de consumo sugiere un uso concreto de la Metric View por Genie. La documentación local permite también funciones SQL y tablas Gold, y no contiene la exportación completa de Genie. Antes de implementar, confirmar si se desea representar una configuración vigente o una arquitectura objetivo; en este último caso, rotularla como tal.
- El diagrama Gold presenta detalles de columnas y claves que no están íntegramente descritos en los documentos examinados. Antes de publicación definitiva, contrastar el PNG con la definición versionada del esquema y conservar la leyenda de que PK/FK son lógicas si no existen constraints físicos.
- La ubicación oficial de los cinco notebooks semánticos está en `resources/semantic/workspaces/publicacion/`; la guía advierte que su presencia en el repositorio no demuestra ejecución remota.
- La evaluación no verificó el código fuente, las definiciones físicas de tablas, la conexión real de Power BI, la configuración publicada de Genie ni el estado actual de servicios Databricks. Cualquier afirmación sobre esos puntos debe quedar como no verificada hasta contar con evidencia correspondiente.

## 7. Orden recomendado para implementar posteriormente

1. Acordar si el diagrama de consumo describe arquitectura objetivo o conexiones activas y corregir/rotular su alcance, en particular la ruta de Genie.
2. Confirmar el modelo Gold y las etiquetas de estado de los diagramas contra el esquema versionado y la evidencia documental disponible; no afirmar estado productivo por las etiquetas de una imagen.
3. Integrar el diagrama general en `ARCHITECTURE.md` y el diagrama Medallion en la misma sección, manteniendo el Mermaid de orquestación como vista complementaria.
4. Integrar el diagrama de ingesta en la etapa de escenarios de `EXECUTION.md`, con su enlace HTML y sin duplicarlo en `OPERATIONS.md`.
5. Integrar el modelo Gold en `resources/semantic/README.md` y el diagrama de consumo en `resources/genie/README.md`, cada uno junto a su contexto y salvedades.
6. Revisar todas las rutas relativas desde el documento de destino, codificar espacios y acentos en enlaces Markdown y confirmar que PNG y HTML estén incorporados al control de versiones cuando se autorice esa etapa.
7. Actualizar después el README solo con los enlaces de navegación necesarios y revisar que no repita imágenes ni catálogos de diagramas ya disponibles en los documentos técnicos.

Esta propuesta no inserta imágenes ni modifica los documentos existentes. Su implementación requiere una tarea posterior.

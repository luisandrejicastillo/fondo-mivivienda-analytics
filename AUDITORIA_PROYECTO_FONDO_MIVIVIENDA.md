# Revisión y propuesta de mejora del README — Fondo MIVIVIENDA Analytics

**Alcance:** evaluación documental y técnica del README principal y propuesta editorial para revisión.  
**Estado:** propuesta; no se modificaron el README ni otros recursos del proyecto.

## Versiones vigentes y aprobadas para revisión: introducción, problema y objetivo general

Esta actualización contiene las versiones vigentes y aprobadas para revisión de las tres primeras secciones del README. El diagnóstico general, la estructura recomendada y las referencias documentales se conservan más abajo; para estas tres secciones prevalece el contenido de esta actualización.

### A. Evaluación breve del contenido actual

- **Introducción:** se conserva la propuesta vigente sin cambios sustantivos; presenta la solución integral y diferencia el pipeline automatizado de la preparación y configuración manual en las plataformas.
- **Problema que aborda:** la nueva versión conserva los retos de los archivos históricos y precisa la necesidad de integrar y transformar los datos para su análisis posterior.
- **Objetivo general:** la nueva versión vincula la transformación y organización con el modelo dimensional, los recursos analíticos y semánticos, y el análisis mediante las dos experiencias de consumo.

### B. Propuesta final en Markdown

```markdown
# Fondo MIVIVIENDA Analytics

Fondo MIVIVIENDA Analytics transforma los reportes históricos de colocaciones de créditos hipotecarios del Fondo MIVIVIENDA, correspondientes al periodo 2018–2024, en información estructurada para analizar el financiamiento habitacional en el Perú. El repositorio reúne el pipeline de ingeniería de datos y los recursos que sustentan las experiencias analíticas y de consumo del proyecto.

El pipeline automatizado y reproducible se implementa en Databricks con arquitectura Medallion. Aplica controles de integridad, identifica cambios y versiones de archivos, procesa snapshots y mantiene la trazabilidad de las publicaciones. El modelo dimensional Gold organiza los datos y sirve como base común del análisis.

Sobre Gold, el proyecto prepara recursos semánticos en el catálogo Unity Catalog `creditos_uc_ejemplo`: catálogos de negocio, la Metric View `MV_COLOCACIONES` y funciones SQL analíticas PN-01 a PN-24. Estos recursos permiten explorar las colocaciones en un dashboard de Power BI y mediante consultas en lenguaje natural en Databricks Genie. La preparación y validación de los recursos semánticos en Databricks, así como el desarrollo del dashboard y la configuración del espacio Genie, se realizan manualmente en sus respectivas plataformas; el repositorio no automatiza su despliegue.

## Problema que aborda

Los reportes históricos de colocaciones presentan distintos formatos y delimitadores, y no disponen de una clave de negocio estable. Por ello, cuando los archivos se incorporan, modifican o retiran, es necesario contar con mecanismos que permitan reconocer los cambios entre publicaciones, conservar la trazabilidad de las versiones y homologar la información geográfica. Estas condiciones hacen necesario un proceso de integración y transformación que permita disponer de datos estructurados y consistentes para su posterior análisis.

## Objetivo general

Transformar y organizar los reportes históricos de colocaciones en un modelo dimensional íntegro y trazable, que proporcione una base común para preparar recursos analíticos y semánticos y facilite el análisis de la evolución, distribución y condiciones del financiamiento habitacional mediante Power BI y Databricks Genie.
```

### C. Justificación de los cambios

- La introducción presenta una sola solución y sigue la secuencia de fuentes, ingeniería, modelo dimensional, semántica y consumo.
- Se mantiene el alcance histórico 2018–2024, respaldado por la documentación de datos, sin sugerir procesamiento en tiempo real.
- Los controles de integridad, cambios, snapshots y trazabilidad quedan en la descripción del pipeline, en vez de repetirse en las tres secciones.
- El problema conserva los retos originales de los archivos y explica por qué afectan la integración y el análisis, sin detallar mecanismos de implementación.
- El objetivo conecta la transformación con Gold, la preparación de recursos semánticos y su consumo, sin enumerar herramientas como si fueran tareas.
- Se declara expresamente que la automatización corresponde al pipeline y que la preparación semántica, Power BI y Genie requieren trabajo manual en sus plataformas.
- Se usa el catálogo oficial `creditos_uc_ejemplo` y se conserva la referencia a `MV_COLOCACIONES` y PN-01 a PN-24.

### D. Documentación que respalda la propuesta

- [README de datos](data/README.md): periodo 2018–2024, archivos de colocaciones, catálogo UBIGEO y formatos de origen.
- [Arquitectura](docs/ARCHITECTURE.md): validación, snapshots, integridad, trazabilidad, Bronze/Silver/Gold y orquestación.
- [DEMO local](docs/DEMO.md) y [guía de ejecución](docs/EXECUTION.md): límites entre validación local, ejecución del pipeline y recursos que requieren Databricks.
- [Informe de reproducibilidad](docs/informe_reproducibilidad.md): resultados históricos de la ingesta y pruebas documentadas en un Workspace de ensayo.
- [Guía de recursos semánticos](resources/semantic/README.md): catálogo `creditos_uc_ejemplo`, tablas Gold, Metric View y funciones PN-01–PN-24; también aclara que la presencia de notebooks no acredita su ejecución en Databricks.
- [Notebooks semánticos](resources/semantic/workspaces/publicacion/): definiciones de catálogo de negocio, Metric View y funciones SQL.
- [Guía de recursos Genie](resources/genie/README.md), [System Prompt](resources/genie/system_prompt_genie_mivivienda.md) y [ejemplos de consultas](resources/genie/examples/): selección y uso de las fuentes semánticas en lenguaje natural. La guía advierte que no se versiona una exportación completa del espacio.
- [Captura de Power BI](docs/evidence/powerbi/Panorama%20General.jpeg) y [captura de Genie](docs/evidence/genie/01_consulta_ifi_01.jpeg): evidencia visual de las experiencias, no prueba de un despliegue automatizado. Los archivos de evidencia están disponibles localmente y su incorporación al control de versiones es una decisión posterior.

## Propuesta de sección 4: Arquitectura general de la solución

Esta propuesta desarrolla la arquitectura de extremo a extremo sin volver a redactar las secciones iniciales aprobadas ni sustituir las guías especializadas.

### A. Diagnóstico del diagrama general

El diagrama [Fondo MIVIVIENDA Analytics — arquitectura general](.archify/architecture-fondo-mivivienda-20261207-123513/fondo-mivivienda-analytics.html) representa las fuentes históricas, el camino de ingesta y sincronización, las capas Medallion, el modelo dimensional Gold, la Metric View y las experiencias de consumo. La secuencia de SETUP, Auto Loader, Bronze, Silver y Gold coincide con [la guía de arquitectura](docs/ARCHITECTURE.md); el modelo Gold con una tabla de hechos y cuatro dimensiones coincide con la documentación del modelo y con la guía de [recursos semánticos](resources/semantic/README.md).

**Conexiones respaldadas por la documentación:**

- Los archivos históricos se cargan manualmente al Volume `incoming` en la primera ingesta.
- El Job Medallion orquesta SETUP y las etapas de ingeniería. Auto Loader alimenta Bronze, Silver publica snapshots tipados y Gold procesa los cambios de Silver mediante CDF.
- `MV_COLOCACIONES` está definida sobre las tablas de Gold. Las funciones SQL PN01–PN24 consultan Gold directamente y no dependen técnicamente de la Metric View.

Como ruta complementaria, el monitor de Google Drive lista metadatos, identifica versiones y cambios y puede preparar lotes para Medallion. Esta ruta se probó en un Workspace de ensayo y su horario está pausado por defecto.

**Etiquetas y relaciones que requieren precisión:**

- En el diagrama general, las conexiones de Gold hacia Power BI y de Gold/Metric View hacia Genie están calificadas como diseñadas o previstas y no verificadas/no vinculadas. Es correcto no presentarlas como conexiones activas comprobadas por los recursos versionados. El diagrama adicional de consumo muestra las relaciones como conexiones directas sin esa salvedad; conviene alinear ambos diagramas para que no parezca que la relación de ejecución está verificada.
- El nodo Power BI indica “reporte/conexión no verificados”. El contexto del proyecto y las capturas respaldan que existe un dashboard desarrollado manualmente; lo que no se acredita en el repositorio es su conexión activa con Gold. No se encontró un PBIX/PBIP ni documentación técnica específica del modelo o conexión de Power BI.
- El nodo Genie describe el espacio como no vinculado y con estado actual no verificado. Esto refleja que el repositorio contiene el prompt y ejemplos, pero no una exportación completa `serialized_space`; el contexto del proyecto indica que el espacio fue configurado y probado manualmente. El contenido local no permite verificar qué objetos están actualmente asociados al espacio.
- La Metric View aparece como definida en un notebook, con ejecución no verificada. La guía semántica confirma que los notebooks no prueban por sí solos la ejecución actual. Los estados de Databricks deberían diferenciar el trabajo manual realizado de la falta de evidencia versionada sobre la configuración vigente del Workspace.
- El dibujo no muestra los catálogos de negocio ni las funciones PN01–PN24 y no identifica el catálogo oficial `creditos_uc_ejemplo`. El texto complementario debe cubrir esos componentes sin añadirlos como conexiones implícitas al diagrama.
- Las etiquetas “implementado/probado” corresponden a componentes y validaciones documentadas, varias históricas; no deben interpretarse como garantía de operación productiva o estado actual. La guía de reproducibilidad acota las pruebas a un Workspace de ensayo.

El HTML del diagrama general y las capturas de Power BI están sin seguimiento en Git. Por tanto, aunque la ruta sirve para revisar el artefacto localmente, el enlace no estará disponible para lectores de GitHub hasta que esos recursos se incorporen al repositorio.

### B. Propuesta de la sección 4 en Markdown

```markdown
## Arquitectura general de la solución

La solución integra la preparación de datos y su consumo analítico mediante un flujo que va desde los archivos históricos hasta el modelo dimensional y los recursos semánticos. El diagrama general existente de Archify resume visualmente sus componentes y los límites entre las etapas.

1. **Fuentes de datos.** El alcance comprende siete archivos históricos de colocaciones, correspondientes a 2018–2024, y un maestro geográfico UBIGEO. Para la primera carga, los archivos se incorporan manualmente al Volume `incoming` de Databricks.
2. **Ingeniería de datos.** En Databricks, SETUP clasifica y valida los archivos; Auto Loader y los procesos de las capas Medallion gestionan la ingesta y transformación. Bronze conserva la entrada trazable, Silver publica los datos tipados y homologados, y Gold procesa los cambios de Silver. Las validaciones, las huellas, la auditoría y los controles de publicación respaldan la trazabilidad del pipeline.
3. **Modelo dimensional Gold.** La capa Gold organiza la información en una tabla de hechos y dimensiones de fecha, IFI, producto y ubicación. Este modelo proporciona una base estructurada y común para el análisis.
4. **Analítica y capa semántica.** En el catálogo oficial `creditos_uc_ejemplo`, los recursos semánticos documentan medidas, dimensiones y reglas de negocio. `MV_COLOCACIONES` se define sobre las tablas Gold, mientras que las funciones SQL PN01–PN24 consultan Gold directamente. Estos recursos complementan el modelo con definiciones y consultas reutilizables; su preparación y validación se realizan manualmente en Databricks.
5. **Experiencias de consumo.** Power BI ofrece un dashboard para explorar visualmente indicadores y tendencias. Databricks Genie ofrece consultas analíticas en lenguaje natural. El dashboard se desarrolló y configuró manualmente; el espacio Genie se configuró y probó manualmente en sus respectivas plataformas. El repositorio no automatiza su publicación. Los recursos versionados describen la preparación de estas experiencias, pero no acreditan por sí solos sus conexiones activas en el Workspace.

Como ruta complementaria, el monitor de Google Drive permite detectar cambios y preparar lotes para Medallion. Fue ensayado en un Workspace y su horario está pausado por defecto.

La DEMO local comprueba partes acotadas del flujo con fixtures; no sustituye la ejecución del pipeline Medallion en Databricks ni automatiza la publicación de los recursos semánticos, Power BI o Genie.
```

### C. Justificación

- Continúa la narrativa de las tres secciones iniciales aprobadas: presenta el recorrido desde los reportes históricos hasta el análisis y el consumo, sin modificar su redacción.
- Mantiene la primera carga manual y menciona el monitor de Drive solo como una ruta complementaria ensayada, con el horario pausado por defecto.
- Describe la función de Gold y de cada tipo de recurso semántico con las relaciones que respaldan sus guías.
- Presenta ambas herramientas como experiencias de consumo y diferencia su trabajo manual —desarrollo y configuración del dashboard; configuración y pruebas del espacio Genie—, sin atribuirles despliegue automatizado ni afirmar conexiones activas que no se pueden verificar en los recursos locales.
- Mantiene la sección breve y deja los detalles de ejecución, modelo dimensional y semántica a sus guías específicas.

### D. Observaciones pendientes

- La propuesta del README no enlaza el HTML Archify porque aún no está versionado. Queda pendiente decidir si se incorpora al repositorio para poder enlazarlo desde GitHub; no se modificó ni movió.
- Si se autoriza actualizar diagramas, conviene alinear las etiquetas de estado y las conexiones de Power BI y Genie entre el diagrama general y el diagrama de consumo. No se modificó ningún diagrama en esta tarea.
- Para afirmar en el README que una conexión concreta está activa actualmente, hace falta evidencia o confirmación de la configuración vigente en Databricks/Power BI; los archivos revisados no bastan para acreditarla.

## Propuesta de sección 5: Ingeniería de datos — arquitectura Medallion

### A. Diagnóstico del contenido actual

El README ya explica el flujo Medallion, la validación de SETUP, Auto Loader, los checkpoints, los snapshots Silver y el uso de Delta CDF en Gold. Conviene conservar esa base y organizarla por etapas, precisando cómo se conectan sus operaciones con la evidencia de integridad y auditoría.

La representación actual muestra Google Drive como una ruta principal hacia `incoming` y la describe como parte del monitor de cambios. Sin embargo, la carga histórica puede ejecutarse desde los archivos del repositorio mediante una carga inicial manual; el monitor es complementario, sus escenarios fueron ensayados y su horario está pausado por defecto. Debe quedar claro que no es requisito para ejecutar Medallion.

Faltan detalles necesarios para explicar la implementación real: la clasificación por cabecera y delimitador; la diferencia entre Auto Loader para los flujos de Bronze y el reprocesamiento batch de un archivo corregido; la comparación de SHA-256 por snapshot y la evidencia guardada en los commits Silver; la publicación atómica con `replaceWhere`; el consumo acotado de CDF en Gold; y el contenido de los registros de auditoría. El README también debe separar la DEMO local de la ejecución del pipeline en Databricks y presentar los resultados de COMPLETA como validaciones históricas en un Workspace de ensayo, no como operación productiva permanente.

El código no denomina literalmente al mecanismo **Snapshot Diffing**. La funcionalidad equivalente sí está implementada: Silver compara la huella SHA-256 de cada archivo del inventario validado con la evidencia de snapshots publicada en Delta. La propuesta utiliza “comparación de snapshots (Snapshot Diffing)” como descripción del mecanismo, no como nombre de un componente adicional.

### B. Propuesta final en Markdown

```markdown
## Ingeniería de datos: arquitectura Medallion

El pipeline de ingeniería procesa en Databricks los reportes históricos de colocaciones de 2018–2024, desde la recepción de los archivos hasta la publicación del modelo dimensional en Gold. La carga inicial parte de archivos incorporados manualmente al Volume `incoming`; la ruta de Google Drive es complementaria y no es un requisito para ejecutar Medallion.

### Recepción y clasificación de archivos

El conjunto de entrada contiene siete CSV de colocaciones y el maestro geográfico UBIGEO. Los archivos de créditos usan coma o punto y coma como delimitador; el maestro UBIGEO usa punto y coma.

El notebook `00_SETUP` valida los archivos recibidos, los clasifica según sus cabeceras y delimitadores y los asigna a las rutas canónicas de créditos y UBIGEO. También verifica tamaño e integridad SHA-256, registra el inventario y bloquea los archivos que no cumplen el contrato de entrada. La utilidad local `scripts/validar_datos_historicos.py` permite comprobar previamente los ocho archivos contra `data/SHA256SUMS`; esta validación no sustituye la de SETUP.

### Bronze: ingesta y conservación trazable

Auto Loader lee las tres carpetas clasificadas del Volume —`creditos_comma`, `creditos_semicolon` y `ubigeo`— mediante flujos y checkpoints separados. Bronze conserva staging por flujo y una tabla consolidada de créditos con los valores de origen y sus metadatos de archivo e ingesta.

Auto Loader gestiona la detección incremental en los flujos de entrada, pero la consolidación Bronze no se limita a actualizar únicamente el archivo modificado. Una firma ordenada del inventario permite omitir la escritura consolidada cuando la entrada no cambió; si cambia, Bronze recompone la tabla a partir del staging y de las copias canónicas de los archivos ya conocidos. Para una corrección con el mismo nombre, verifica la copia canónica y la vuelve a leer, sin depender exclusivamente del checkpoint.

### Silver: transformación y comparación de snapshots

Silver procesa snapshots completos por archivo. Limpia y tipifica los campos, descarta filas completamente vacías y homologa la geografía con el maestro UBIGEO. Si un código no encuentra coincidencia, conserva la geografía de origen y registra el estado de homologación. Las validaciones de esquema y tipado bloquean la etapa ante errores; no se describe aquí una cuarentena general de filas rechazadas.

La comparación por snapshot —descrita aquí como Snapshot Diffing, no como nombre de un componente del código— contrasta el SHA-256 del inventario validado con el mapa `evidencia_snapshots` del commit vigente en Silver. Los archivos nuevos o con una huella distinta se procesan completos; también pueden requerir reproceso una promoción de esquema aprobada o un cambio del maestro INEI. Si falta evidencia verificable para snapshots previamente publicados, Silver bloquea la ejecución salvo que se autorice una reconstrucción tras validar el inventario. La lógica opera por archivo/snapshot, no mediante comparación o `MERGE` de filas individuales.

Silver prepara y valida los snapshots seleccionados antes de reemplazarlos con `replaceWhere` en una transacción Delta. El mismo commit registra evidencia de la publicación —ruta, huella, recuento y promociones aplicadas— para comparar futuras ejecuciones y respaldar los reintentos.

### Gold: actualización incremental del modelo dimensional

Gold lee el Change Data Feed (CDF) de Silver desde la última versión consumida hasta una versión fija. El CDF identifica los snapshots afectados; Gold procesa sus registros vigentes, actualiza las dimensiones y reemplaza en `fact_creditos` las filas de los archivos afectados. No realiza un `MERGE` por una clave de crédito de origen.

Después de publicar, Gold valida los recuentos por snapshot y registra la versión de Silver consumida. Los retiros siguen un flujo controlado y autorizado: la ausencia de un archivo en Drive, por sí sola, no elimina datos publicados.

### Auditoría y orquestación

El Job `medallion`, definido en `resources/medallion.job.yml`, coordina la preparación y el control, SETUP, la tarea Silver —que ejecuta la ingesta Bronze y la transformación Silver—, Gold y el cierre. Una condición permite omitir las etapas de datos cuando la acción solo prepara una operación de control. El pipeline también puede iniciarse sin el monitor de Drive, por ejemplo, para la carga inicial.

`auditoria.inventario_archivos_fuente` registra nombre y clasificación del archivo, rutas, tamaños, huellas SHA-256, estado detectado y acción. `auditoria.ejecuciones_etl` registra por etapa la ejecución, capa, tabla, operación, estado, filas, versión Delta, tiempos y detalle. `auditoria.schema_evolution` respalda el control de promociones de esquema. Los commits Delta y sus metadatos conservan evidencia adicional de los snapshots publicados y de la versión de Silver consumida por Gold.

### Alcance de las validaciones

La DEMO local utiliza archivos sintéticos para comprobar contratos de entrada y planificación; no ejecuta Auto Loader ni construye el modelo dimensional en Databricks. La modalidad COMPLETA comprende la ejecución del pipeline en Databricks y los escenarios funcionales documentados en el informe de reproducibilidad. Sus resultados corresponden a pruebas históricas en un Workspace de ensayo, no a una garantía de operación productiva permanente.

Como mecanismo complementario, el monitor de Google Drive permite detectar cambios y preparar lotes para Medallion. Se probó en un Workspace de ensayo y su programación permanece pausada por defecto. No es necesario para ejecutar el pipeline mediante la carga directa de archivos al Volume `incoming`.
```

### C. Justificación

- Reorganiza el contenido actual por etapas ejecutables —recepción, Bronze, Silver y Gold— y conserva la terminología del repositorio.
- Distingue la ingesta incremental de Auto Loader del reprocesamiento de snapshots completos y explica Snapshot Diffing como comparación de huellas respaldada por evidencia Delta.
- Explica el rol de SHA-256 tanto en integridad de archivos como en la selección de snapshots, sin atribuir al pipeline una comparación de filas individuales.
- Describe la actualización de Gold mediante CDF y el avance del marcador después de validar la publicación.
- Incorpora auditoría y orquestación a partir de los Jobs y tablas reales, sin convertir la guía en un recorrido celda por celda.
- Presenta Drive y la DEMO como rutas complementarias con sus límites; no los confunde con un requisito de ejecución ni con una operación permanente.

### D. Referencias documentales

- [README principal](README.md): diagrama y descripción Medallion existentes que se propone conservar y precisar.
- [Arquitectura](docs/ARCHITECTURE.md): componentes SETUP, Auto Loader, Bronze, Silver y Gold; control por huellas, CDF, auditoría y orquestación.
- [Decisiones técnicas](docs/DECISIONS.md): firma del inventario Bronze, evidencia Delta de snapshots Silver, recuperación y consumo de CDF en Gold.
- [Guía de ejecución](docs/EXECUTION.md): validación y carga inicial manual, despliegue del Bundle, ejecución de Medallion y escenarios de prueba.
- [DEMO local](docs/DEMO.md): alcance de las validaciones locales y etapas que requieren el runtime de Databricks.
- [Informe de reproducibilidad](docs/informe_reproducibilidad.md): ejecución de COMPLETA, primera ingesta y casos comprobados en un Workspace de ensayo, con sus límites.
- [Datos de entrada](data/README.md): ocho archivos históricos, delimitadores, cobertura 2018–2024, maestro UBIGEO, recuentos y validación SHA-256.
- [SETUP](notebooks/00_SETUP.ipynb): aprovisionamiento, recepción, clasificación, validación, inventario y recuperación de publicaciones.
- [Bronze y Silver](notebooks/01_INGESTA_SILVER.ipynb): Auto Loader y checkpoints, consolidación Bronze, comparación de snapshots, transformaciones, homologación, validaciones y commits Silver.
- [Gold](notebooks/02_INGESTA_GOLD.ipynb): consumo de CDF, actualización de hechos y dimensiones, validación y marcador de versión consumida.
- [Control de retiros](notebooks/03_CONTROL_RETIROS.ipynb) y [utilidades de retiros y auditoría](notebooks/retiros_snapshot.py): exclusiones autorizadas, identidad de ruta y SHA-256, evidencia de capas y registros de ejecución.
- [Publicación en Volume](notebooks/publicacion_volume.py): verificación de tamaño y SHA-256 al leer y publicar archivos.
- [Validación previa del lote](scripts/validar_datos_historicos.py): comprobación local de los ocho CSV contra `data/SHA256SUMS`.
- [Historial de ingesta](scripts/historial_ingesta.py): recuperación de eventos y evidencias desde la bitácora y los historiales Delta.
- [Job Medallion](resources/medallion.job.yml): dependencias y orden de las tareas del pipeline.
- [Job del monitor de Drive](resources/monitor_drive.job.yml): ruta complementaria, con horario configurado en estado pausado por defecto.
- [Código del monitor de Drive](notebooks/05_MONITOR_GOOGLE_DRIVE.py), [lectura de Drive](notebooks/drive_fuente.py) y [sincronización](notebooks/sincronizar_drive.py): detección y preparación de lotes de la ruta complementaria.

### E. Observaciones pendientes

- No hay decisiones pendientes para incorporar esta propuesta. Una afirmación futura sobre operación vigente o permanente requeriría evidencia de ejecuciones posteriores; el informe de reproducibilidad solo respalda las pruebas documentadas en un Workspace de ensayo.

## Propuesta de sección 6: Analítica y capa semántica

### Propuesta final en Markdown

```markdown
## 6. Analítica y capa semántica
La capa analítica del proyecto se construye sobre el modelo dimensional Gold y se complementa con recursos semánticos organizados en Databricks Unity Catalog. Su propósito es proporcionar una estructura común para interpretar las colocaciones de créditos hipotecarios, reutilizar definiciones de negocio y facilitar las consultas analíticas.

### Modelo dimensional Gold
La capa Gold utiliza un modelo dimensional de tipo estrella compuesto por la tabla de hechos `fact_creditos` y cuatro dimensiones: `dim_fecha`, `dim_ifi`, `dim_producto` y `dim_ubicacion`.

Esta estructura permite analizar las colocaciones desde perspectivas temporales, institucionales, comerciales y geográficas, y constituye la base de los recursos analíticos del proyecto.

### Organización de los recursos semánticos
Los recursos se distribuyen en tres esquemas del catálogo `creditos_uc_ejemplo`:

Esquema | Contenido

`gold` | Modelo dimensional y Metric View `MV_COLOCACIONES`.

`semantic` | Catálogos de medidas, dimensiones, reglas de negocio, funciones PN y glosario de productos.

`ai_lab` | Funciones SQL analíticas PN01–PN24.
El esquema `semantic` contiene cinco tablas de documentación de negocio: `catalogo_medidas`, `catalogo_dimensiones`, `catalogo_reglas_negocio`, `catalogo_funciones_pn` y `glosario_productos`. Estos recursos organizan las definiciones utilizadas para interpretar los indicadores y conceptos del proyecto.

### Metric View: MV_COLOCACIONES
La Metric View `creditos_uc_ejemplo.gold.MV_COLOCACIONES` se define sobre la tabla de hechos y las cuatro dimensiones Gold.

Este recurso proporciona una capa de definición semántica para trabajar con dimensiones y medidas analíticas, favoreciendo la reutilización de criterios de negocio en las consultas de colocaciones.

### Funciones SQL analíticas PN01–PN24
El proyecto incorpora 24 funciones SQL que encapsulan consultas analíticas sobre el modelo dimensional Gold.

Estas funciones se definen en el esquema `creditos_uc_ejemplo.ai_lab` y consultan directamente las tablas Gold, sin depender técnicamente de `MV_COLOCACIONES`.

De esta manera, la Metric View y las funciones SQL constituyen recursos complementarios para facilitar el análisis de las colocaciones.

### Preparación y documentación
Los cuatro notebooks de preparación semántica se encuentran versionados en `resources/semantic/workspaces/publicacion/`, con el siguiente orden de ejecución documentado:

`00_SETUP_METRIC_VIEWS_FONDO_MIVIVIENDA` → `01_SEMANTICA_NEGOCIO_FONDO_MIVIVIENDA` → `02_CREACION_MV_COLOCACIONES` → `Fondo_Mivivienda_Funciones_PN01_PN24`.

La preparación y publicación de estos recursos se realiza manualmente en Databricks y no forma parte del despliegue automatizado del pipeline Medallion.

Los procedimientos operativos, las ubicaciones oficiales y las consideraciones de ejecución se detallan en `resources/semantic/README.md`.
```

## Propuesta de sección 7: Experiencias de consumo

### Propuesta final en Markdown

```markdown
## 7. Experiencias de consumo
El proyecto contempla dos experiencias de consumo que permiten explorar la información de colocaciones desde perspectivas complementarias: un dashboard interactivo en Power BI y consultas analíticas en lenguaje natural mediante Databricks Genie.

### Dashboard de Power BI
El dashboard de Power BI proporciona una interfaz visual para explorar los resultados del modelo dimensional y analizar el comportamiento de las colocaciones de créditos hipotecarios.

Esta experiencia permite presentar la información mediante indicadores y visualizaciones orientados a facilitar la interpretación de los resultados. Su desarrollo se realizó manualmente en Power BI y no forma parte del despliegue automatizado del pipeline de Databricks.

### Consultas analíticas con Databricks Genie
Databricks Genie ofrece una experiencia de consulta en lenguaje natural para facilitar la exploración analítica de las colocaciones sin requerir que el usuario formule directamente consultas SQL.

El proyecto documenta los recursos utilizados para orientar esta experiencia, entre ellos las instrucciones del agente (*System Prompt*) y ejemplos de consultas. Su preparación y configuración se realizan manualmente en Databricks.

Los recursos disponibles en el repositorio documentan las instrucciones y ejemplos de uso, pero no incluyen una exportación completa de la configuración del espacio Genie.

### Alcance de las experiencias
Power BI y Databricks Genie complementan el modelo dimensional y los recursos semánticos del proyecto mediante dos formas de interacción: exploración visual y consultas en lenguaje natural.

Ambas experiencias se desarrollan y configuran manualmente en sus respectivas plataformas. El repositorio documenta parte de sus recursos y evidencias, pero no automatiza su despliegue ni acredita por sí solo el estado actual de sus conexiones.
```

## Propuesta de sección 8: Tecnologías

### Propuesta final en Markdown

```markdown
## 8. Tecnologías
El proyecto utiliza herramientas de ingeniería de datos, almacenamiento, gobierno y análisis para implementar el pipeline Medallion y habilitar las experiencias de consumo.

| Categoría | Tecnologías | Uso en el proyecto |
|---|---|---|
| Plataforma de datos y orquestación | Databricks, Lakeflow Jobs | Ejecución y orquestación del pipeline de ingeniería. |
| Procesamiento | Python 3.12, PySpark | Transformación, validación y automatización de procesos. |
| Almacenamiento y gobierno | Delta Lake, Unity Catalog | Persistencia de datos, gestión de versiones y organización de recursos. |
| Ingesta y cambios | Databricks Auto Loader, Delta CDF | Detección de archivos y procesamiento de cambios entre capas. |
| Despliegue del pipeline | Databricks CLI, Declarative Automation Bundles | Preparación y despliegue de los recursos versionados del pipeline. |
| Conexión a archivos | Google Drive con OAuth | Acceso de lectura usado por la ruta complementaria del monitor de cambios. |
| Entorno local y control de versiones | Git, `uv` | Versionamiento del proyecto y gestión del entorno local de Python. |
| Herramientas adicionales | Databricks Connect | Componente de Databricks que se instala por separado. |
| Consultas y semántica | SQL, Metric Views | Consultas analíticas, definición semántica y funciones PN01–PN24. |
| Visualización | Power BI | Exploración visual mediante dashboard. |
| Analítica conversacional | Databricks Genie | Consultas analíticas en lenguaje natural. |

Los recursos semánticos y las experiencias de consumo se preparan manualmente en sus respectivas plataformas; no forman parte del despliegue automatizado del pipeline. El dashboard de Power BI se desarrolla manualmente y Genie se configura manualmente en Databricks.
```

## Propuesta de sección 9: Estructura del repositorio

### Propuesta final en Markdown

```markdown
## 9. Estructura del repositorio
El repositorio organiza los datos de referencia, notebooks de ingeniería, documentación técnica y recursos analíticos del proyecto. La siguiente estructura permite identificar los principales componentes y localizar la documentación correspondiente.

| Ruta | Descripción |
|---|---|
| `data/` | Datos históricos de colocaciones, maestro geográfico UBIGEO y documentación de los archivos de entrada. |
| `notebooks/` | Notebooks de preparación, ingesta y procesamiento de las capas Bronze, Silver y Gold, además de procesos complementarios. |
| `scripts/` | Utilidades Python para validación de datos e inspección del historial de ingesta. |
| `docs/` | Documentación de arquitectura, ejecución, DEMO, reproducibilidad y evidencias del proyecto. |
| `resources/` | Definiciones de Jobs y recursos utilizados para la ejecución y configuración del proyecto. |
| `resources/semantic/` | Guía y notebooks para preparar los catálogos de negocio, la Metric View y las funciones SQL analíticas. |
| `resources/genie/` | Guía de recursos, instrucciones del agente y ejemplos de consultas para Databricks Genie. |
| `.archify/` | Diagramas HTML que representan la arquitectura general, ingesta y sincronización, procesamiento Medallion, modelo dimensional Gold y consumo analítico. |
| `README.md` | Documento principal de presentación y orientación del repositorio. |

Los recursos semánticos y de Genie cuentan con documentación específica en sus respectivos directorios. Para conocer sus procedimientos y consideraciones de uso, se recomienda consultar sus archivos README.

Los diagramas Archify y las capturas de Power BI y Genie complementan la documentación visual del proyecto. Su disponibilidad en GitHub depende de que sean incorporados al control de versiones.
```

## Propuesta de sección 10: Requisitos previos

### Propuesta final en Markdown

```markdown
## 10. Requisitos previos

- **DEMO local:** requiere Python 3.12. Puedes utilizar `uv` para seleccionar el intérprete y preparar el entorno local. No requiere conexión a Databricks ni acceso a Google Drive. [Instalación local](docs/INSTALLATION.md)
- **COMPLETA:** requiere `uv`, Databricks CLI, un Workspace con Unity Catalog habilitado, cómputo compatible y acceso a un SQL Warehouse para el aprovisionamiento y las consultas del proyecto. Debes contar también con los permisos necesarios para ejecutar los Jobs y acceder a los recursos utilizados por el pipeline.
- **Monitor de Google Drive (complementario):** si deseas ensayar esta ruta de sincronización, necesitas una conexión OAuth de solo lectura a las carpetas de Drive autorizadas. Este requisito no es necesario para ejecutar Medallion mediante la carga directa de archivos al Volume `incoming`.

Verifica las capacidades y restricciones de la edición de Databricks que utilices antes de ejecutar la modalidad COMPLETA. [Configuración](docs/CONFIGURATION.md) · [Límites de Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations)

La preparación de los recursos semánticos, el dashboard de Power BI y la configuración de Databricks Genie se realiza manualmente en sus respectivas plataformas y no forma parte de los requisitos de ejecución del pipeline.
```

## Propuesta de sección 11: Modalidades de reproducción

### Propuesta final en Markdown

````markdown
## 11. Modalidades de reproducción
El proyecto ofrece dos modalidades de reproducción con alcances distintos: una DEMO local para revisar el comportamiento básico de validación y planificación, y una ejecución COMPLETA en Databricks para procesar los datos históricos mediante el pipeline Medallion.

### DEMO local
La DEMO permite ejecutar una simulación local utilizando ocho archivos CSV sintéticos. Mediante herramientas estándar de Python, valida los archivos de entrada, calcula sus huellas y simula las decisiones de publicación ante distintos escenarios.

Desde la raíz del repositorio, ejecuta:

```
python -B scripts/demo_local.py
```

Esta modalidad no requiere Databricks, no ejecuta Auto Loader y no construye las capas Bronze, Silver y Gold. Su propósito es ofrecer una reproducción acotada de ciertos controles del proyecto.

Consulta la [guía de la DEMO local](docs/DEMO.md) para conocer su alcance.

### Ejecución COMPLETA en Databricks
La modalidad COMPLETA permite desplegar y ejecutar el pipeline Medallion en un Workspace de Databricks mediante los recursos del proyecto.

El alcance histórico comprende siete archivos CSV de colocaciones, correspondientes al periodo 2018–2024, y el maestro geográfico UBIGEO, ubicados en `data/raw/`. La carga inicial se incorpora al Volume `incoming` para iniciar el procesamiento. Posteriormente, los cambios en los archivos pueden ensayarse mediante el monitor complementario de Google Drive.

Esta modalidad ejecuta los procesos de preparación, ingesta y transformación hasta la publicación del modelo dimensional Gold. No incluye el despliegue automatizado de los recursos semánticos, el dashboard de Power BI ni la configuración del espacio Genie, que se preparan manualmente en sus respectivas plataformas.

Consulta la [guía de ejecución](docs/EXECUTION.md) y la [documentación de los datos de entrada](data/README.md) para conocer el procedimiento y los archivos requeridos.
````

## Propuesta de sección 12: Estado y resultados comprobados

### Propuesta final en Markdown

```markdown
## 12. Estado y resultados comprobados
Las validaciones documentadas del proyecto se realizaron en un Workspace de ensayo de Databricks. Los resultados representan ejecuciones y escenarios comprobados durante esas pruebas, no una garantía de operación productiva permanente ni una confirmación del estado operativo actual.

### Resultados de la primera ingesta histórica
Durante la primera ingesta se obtuvieron los siguientes resultados:

| Indicador | Resultado |
|---|---:|
| Filas físicas registradas en Bronze | 83 122 |
| Filas vacías descartadas en Silver | 6 186 |
| Registros válidos publicados en Silver y Gold | 76 936 |

Las filas completamente vacías se conservaron en Bronze como parte de la información de origen y fueron descartadas durante la transformación en Silver. Los registros válidos continuaron hacia Gold para conformar el modelo dimensional.

### Escenarios funcionales comprobados
Se documentaron cuatro escenarios para evaluar el comportamiento del pipeline ante cambios en los archivos de entrada:

1. **Alta de archivo:** detección e incorporación de un nuevo archivo al procesamiento.
2. **Modificación de archivo:** identificación de cambios mediante su huella y reprocesamiento del snapshot correspondiente.
3. **Sin cambios:** reconocimiento de que los archivos mantienen sus versiones y omisión del reprocesamiento innecesario.
4. **Retiro lógico:** tratamiento controlado de archivos retirados mediante el mecanismo de autorización correspondiente.

Estos escenarios permiten documentar el comportamiento del pipeline frente a distintas situaciones del ciclo de vida de los archivos fuente.

### Informe de reproducibilidad
El detalle de las ejecuciones, los resultados obtenidos y las evidencias de los escenarios se encuentra en el [informe de reproducibilidad](docs/informe_reproducibilidad.md).

Los resultados deben interpretarse dentro del alcance histórico de las pruebas realizadas en el Workspace de ensayo.
```

## Propuesta de sección 13: Documentación y evidencias

### Propuesta final en Markdown

```markdown
## 13. Documentación y evidencias
El repositorio incluye documentación técnica y recursos visuales que permiten comprender la arquitectura, reproducir las ejecuciones y consultar las decisiones de diseño del proyecto.

### Documentación técnica

| Recurso | Descripción |
|---|---|
| `docs/INSTALLATION.md` | Preparación del entorno local. |
| `docs/CONFIGURATION.md` | Configuración de Databricks y conexiones complementarias. |
| `docs/EXECUTION.md` | Despliegue y ejecución del pipeline completo. |
| `docs/DEMO.md` | Ejecución de la demostración local. |
| `docs/ARCHITECTURE.md` | Arquitectura y componentes del proyecto. |
| `docs/DECISIONS.md` | Decisiones y criterios técnicos adoptados. |
| `docs/OPERATIONS.md` | Operación y seguimiento del pipeline. |
| `docs/SECURITY.md` | Consideraciones de seguridad, credenciales y accesos. |
| `docs/informe_reproducibilidad.md` | Resultados y escenarios de prueba documentados. |
| `resources/semantic/README.md` | Organización y publicación de los recursos semánticos. |
| `resources/genie/` | Instrucciones y ejemplos para la configuración del espacio Genie. |

### Diagramas de arquitectura
El proyecto cuenta con cinco diagramas elaborados en Archify, organizados según el flujo y los componentes de la solución:

1. Arquitectura general del proyecto.
2. Ingesta y sincronización de archivos.
3. Procesamiento mediante arquitectura Medallion.
4. Modelo dimensional de la capa Gold.
5. Consumo analítico.

Los diagramas se encuentran en formato HTML y permiten consultar visualmente los componentes y sus relaciones.

### Evidencias visuales
El repositorio incluye capturas de referencia del dashboard desarrollado en Power BI y de las consultas realizadas mediante Databricks Genie. Estas evidencias complementan la documentación y muestran las interfaces de consumo analítico.

**Disponibilidad de los recursos:** los diagramas HTML y las capturas visuales deben incorporarse al control de versiones para que sus enlaces y referencias estén disponibles desde GitHub.
```

---

## A. Diagnóstico del README actual

Este diagnóstico corresponde a la evaluación general del README de base. Para las tres secciones iniciales, las versiones aprobadas para revisión son las incluidas al inicio de este informe y prevalecen sobre cualquier recomendación editorial anterior que difiera de ellas.

El README documenta con buen nivel de detalle la ingeniería de datos. El problema principal no es falta de contenido técnico, sino que la narrativa se detiene en Gold y no presenta con la misma claridad la capa semántica y las experiencias de consumo.

La [guía de arquitectura](docs/ARCHITECTURE.md) describe SETUP, Auto Loader, snapshots, Delta CDF y auditoría. La [guía DEMO](docs/DEMO.md) explica qué se prueba localmente y qué requiere Databricks. El [README de datos](data/README.md) respalda el periodo 2018–2024 y los archivos de colocaciones y UBIGEO.

| Sección actual | Evaluación y decisión recomendada |
|---|---|
| Introducción | Describe correctamente el pipeline, los CSV y UBIGEO, pero reduce el proyecto a Medallion. Ampliarla para presentar la solución completa: datos, ingeniería, modelo, semántica y consumo. |
| Problema que aborda | Está bien fundamentada: distintos delimitadores, falta de clave estable, cambios de archivos y necesidad de trazabilidad. Conservarla. |
| Objetivo general | Resume controles de integridad, versiones e incrementalidad. Conservarlo, diferenciando ese objetivo técnico del valor analítico que habilita. |
| Arquitectura y flujo Medallion | El Mermaid explica bien el flujo de ingeniería, pero no la solución completa. Conservar el detalle y ubicarlo bajo una arquitectura general que también muestre semántica y consumo. |
| Tecnologías | Es útil para entender el stack de datos. Complementar con Power BI y Genie, aclarando que no se despliegan desde el repositorio. |
| Estructura del repositorio | Resume bien notebooks, recursos y pruebas, pero no destaca `resources/semantic/`, `resources/genie/` ni las evidencias visuales. Ampliar la tabla. |
| Requisitos previos | Es concreta y separa DEMO de COMPLETA. Conservarla; aclarar que los requisitos de Databricks corresponden al pipeline y que no automatizan Power BI o Genie. |
| Modalidades de reproducción | Distingue correctamente la DEMO local de la ejecución en Databricks. Conservarla y explicitar que la publicación de recursos semánticos y la configuración de consumo son manuales. |
| Estado actual | Es importante, pero puede leerse como estado operativo presente. Presentarlo como validación histórica en Workspace de ensayo, con referencia y fecha del [informe de reproducibilidad](docs/informe_reproducibilidad.md). |
| Primera ingesta histórica | Aporta cifras valiosas y comprobables. Conservar los recuentos y el contexto histórico de la validación, según el informe de reproducibilidad. |
| Casos de uso comprobados | Los cuatro escenarios son evidencia concreta del pipeline. Conservarlos, indicando que fueron ensayos históricos con archivos de prueba y no una afirmación de operación productiva permanente. |
| Documentación | La tabla actual cubre guías técnicas, pero deja fuera los recursos semánticos y Genie. Ampliarla y distinguir guías de capturas y diagramas. |
| Licencia y contribución | Está desarrollada y es útil. Conservarla sin cambios sustantivos. |

### Analítica y consumo que conviene incorporar

Para la capa semántica hay cuatro notebooks y una guía en [recursos semánticos](resources/semantic/README.md): se documentan el catálogo `creditos_uc_ejemplo`, las tablas Gold, `MV_COLOCACIONES` y las funciones PN01–PN24. La propia guía advierte que los notebooks versionados no prueban por sí solos su ejecución actual. Los notebooks de [catálogo semántico](resources/semantic/workspaces/publicacion/01_SEMANTICA_NEGOCIO_FONDO_MIVIVIENDA.ipynb), [Metric View](resources/semantic/workspaces/publicacion/02_CREACION_MV_COLOCACIONES.ipynb) y [funciones SQL](resources/semantic/workspaces/publicacion/Fondo_Mivivienda_Funciones_PN01_PN24.ipynb) respaldan la existencia de las definiciones en el repositorio.

Para Genie, el [README de recursos](resources/genie/README.md), el [System Prompt](resources/genie/system_prompt_genie_mivivienda.md) y los ejemplos documentan instrucciones y consultas. No contienen una exportación completa del espacio. El contexto del proyecto indica que Genie se configuró manualmente; la documentación disponible no acredita por sí sola que esos archivos estén sincronizados con un espacio vigente.

La narrativa debe distinguir la automatización del pipeline de ingeniería del trabajo manual en las plataformas. Los recursos de Databricks, el dashboard Power BI y el espacio Genie no deben describirse como un despliegue end-to-end automatizado.

## B. Estructura recomendada

Mantendría todas las secciones existentes y agregaría las que faltan. La estructura sugerida sería:

1. **Introducción** — propósito, alcance histórico y resumen de la solución.
2. **Problema que aborda** — conservar la explicación de los formatos, las versiones y la falta de clave estable.
3. **Objetivo general** — conservar y precisar el resultado buscado.
4. **Arquitectura general de la solución** — diagrama de alto nivel desde las fuentes hasta el consumo.
5. **Ingeniería de datos: arquitectura Medallion** — flujo actual, validaciones, snapshots y orquestación.
6. **Analítica y capa semántica** — modelo Gold, catálogo `creditos_uc_ejemplo`, Metric View, catálogos y funciones SQL; aclarar que su preparación y validación se realiza manualmente en Databricks.
7. **Experiencias de consumo** — Power BI y Genie, indicando que su desarrollo y configuración se realizan manualmente.
8. **Tecnologías** — conservar la lista actual y agregar las herramientas de consumo.
9. **Estructura del repositorio** — ampliar la tabla con `resources/semantic/`, `resources/genie/` y las evidencias cuando estén disponibles en el repositorio.
10. **Requisitos previos** — conservar, especificando qué corresponde a DEMO y a COMPLETA.
11. **Modalidades de reproducción** — conservar ambas modalidades y su alcance.
12. **Estado y resultados comprobados** — agrupar el estado actual, la primera ingesta y los cuatro casos, manteniendo su contexto histórico. Si se conservan los encabezados actuales, presentarlos como subsecciones.
13. **Documentación y evidencias** — guías especializadas, diagramas y capturas, en subsecciones distintas.
14. **Licencia y contribución** — conservar.

Esta organización preserva el README desarrollado; no requiere reescribirlo desde cero. El cambio principal es añadir la arquitectura de extremo a extremo y dar visibilidad a semántica y consumo.

## C. Introducción revisada — propuesta base anterior

Las versiones vigentes para las tres primeras secciones están en **“Versiones vigentes y aprobadas para revisión: introducción, problema y objetivo general”** al inicio de este archivo. Se conserva este análisis previo como antecedente superado.

Propuesta para sustituir la descripción inicial actual, manteniendo después las secciones específicas de problema y objetivo:

```markdown
# Fondo MIVIVIENDA Analytics

Fondo MIVIVIENDA Analytics transforma los reportes históricos de colocaciones de créditos hipotecarios del Fondo MIVIVIENDA en información estructurada para analizar el financiamiento habitacional en el Perú. El conjunto comprende archivos de colocaciones de 2018 a 2024 y el maestro geográfico UBIGEO.

El pipeline de ingeniería de datos se implementa en Databricks y procesa los archivos mediante las capas Bronze, Silver y Gold. Incluye controles de integridad, identificación de versiones y cambios, procesamiento por snapshots y trazabilidad de las publicaciones. El modelo dimensional de Gold constituye la base común para el análisis y las definiciones de negocio.

Sobre ese modelo, el proyecto prepara recursos semánticos en el catálogo Unity Catalog `creditos_uc_ejemplo`: catálogos de negocio, la Metric View `MV_COLOCACIONES` y las funciones SQL analíticas PN-01 a PN-24. La información se explora mediante un dashboard de Power BI y un espacio Databricks Genie para consultas en lenguaje natural. El pipeline dispone de recursos automatizados y reproducibles; la preparación y validación de los recursos analíticos en Databricks, así como el desarrollo del dashboard y la configuración de Genie, se realizan manualmente en sus respectivas plataformas. El repositorio facilita ese trabajo, pero no automatiza el despliegue de las experiencias de consumo.
```

El texto mantiene el periodo histórico, evita sugerir tiempo real y presenta Power BI y Genie como parte de una misma solución. Tampoco afirma que las experiencias de consumo se publiquen desde el pipeline.

## D. Propuesta de integración de diagramas y evidencias

### Diagramas

Los cinco diagramas están disponibles localmente bajo `.archify/`, pero no aparecen como archivos versionados en el estado actual del repositorio. Para incluirlos en el README publicado en GitHub primero tendrían que incorporarse al control de versiones; sus enlaces no serían útiles en un clon o en la página del repositorio mientras sigan siendo archivos locales sin seguimiento.

Se recomienda presentarlos como un índice compacto, no como una sucesión de imágenes grandes:

- [Arquitectura general](.archify/architecture-fondo-mivivienda-20261207-123513/fondo-mivivienda-analytics.html) — fuentes, pipeline, Gold, semántica y destinos.
- [Ingesta y sincronización](.archify/diagrams/02-ingesta-sincronizacion/ingesta-sincronizacion.html) — recepción, detección de cambios y controles.
- [Procesamiento Medallion](.archify/diagrams/03-procesamiento-medallion/procesamiento-medallion.html) — flujo por capas.
- [Modelo dimensional Gold](.archify/diagrams/04-modelo-dimensional/modelo-dimensional-gold.html) — hechos, dimensiones y grano.
- [Consumo analítico](.archify/diagrams/05-consumo-analitico/consumo-analitico-final.html) — Power BI, Metric View y Genie.

El diagrama de consumo describe Power BI de forma más categórica que el general, que señala que la conexión no está acreditada. Antes de publicar ambos, convendría alinear las etiquetas de estado. Además, los HTML Archify pueden no mostrarse como diagramas interactivos dentro del visor de GitHub; los enlaces permiten conservar acceso a los originales, mientras que una representación estática podría valorarse después si se desea visualizarla inline.

### Capturas de las experiencias

Las capturas deben ir en una sección distinta de los diagramas: ilustran las experiencias, no la arquitectura ni la validación del pipeline. Hay tres capturas de Power BI y cuatro de Genie en [evidencias Power BI](docs/evidence/powerbi/) y [evidencias Genie](docs/evidence/genie/). Esos archivos también están sin seguimiento en Git, por lo que primero tendrían que incorporarse para que las imágenes aparezcan en GitHub.

Una presentación moderada podría mostrar una captura representativa por experiencia y enlazar las restantes:

```markdown
### Power BI
![Vista general del dashboard](docs/evidence/powerbi/Panorama%20General.jpeg)

### Databricks Genie
![Consulta analítica en Genie](docs/evidence/genie/01_consulta_ifi_01.jpeg)
```

Las imágenes deben describirse como evidencia visual de las experiencias, no como respaldo autónomo de cifras, conexión o configuración vigente.

## E. Contenido que debe conservarse

No conviene perder:

- La explicación de los delimitadores, la ausencia de clave de negocio estable y la necesidad de versionado y trazabilidad.
- Los detalles técnicos de SETUP, Bronze, Silver, Gold, checkpoints, CDF y auditoría de la [guía de arquitectura](docs/ARCHITECTURE.md).
- Las modalidades **DEMO local** y **COMPLETA**, que tienen alcances diferentes según la [guía DEMO](docs/DEMO.md) y la [guía de ejecución](docs/EXECUTION.md).
- Los resultados históricos de la primera ingesta: 83 122 filas físicas en Bronze, 6 186 filas vacías conservadas en Bronze y descartadas en Silver, y 76 936 registros válidos en Silver y Gold, con el contexto histórico documentado en el [informe de reproducibilidad](docs/informe_reproducibilidad.md).
- Los cuatro casos comprobados —alta, modificación, ausencia de cambios y retiro lógico— con su alcance de ensayo, según el [informe de reproducibilidad](docs/informe_reproducibilidad.md).
- La separación entre definiciones semánticas compartidas y consumo: Genie debe utilizar los recursos gobernados por Analytics, no duplicar métricas o reglas.
- La aclaración de que los resultados corresponden a ejecuciones documentadas en un Workspace de ensayo y no demuestran, por sí solos, el estado operativo actual.

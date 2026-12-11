# Fondo MIVIVIENDA Analytics

## 1. Introducción

Fondo MIVIVIENDA Analytics transforma los reportes históricos de colocaciones de créditos hipotecarios del Fondo MIVIVIENDA, correspondientes al periodo 2018–2024, en información estructurada para analizar el financiamiento habitacional en el Perú. El repositorio reúne el pipeline de ingeniería de datos y los recursos que sustentan las experiencias analíticas y de consumo del proyecto.

El pipeline automatizado y reproducible se implementa en Databricks mediante una arquitectura Medallion. Aplica controles de integridad, identifica cambios y versiones de archivos, procesa snapshots y mantiene la trazabilidad de las publicaciones. El modelo dimensional de la capa Gold consolida la información depurada y proporciona una base analítica estructurada para su explotación.

La estrategia de ingesta responde a la naturaleza de las fuentes, cuya actualización se organiza por periodos mensuales. Por ello, se adopta un procesamiento incremental por lotes. Esta decisión permite iniciar con una infraestructura de bajo costo operativo, aprovechando servicios y modalidades de disponibilidad gratuita, sin incorporar complejidad ni recursos de procesamiento continuo que no son necesarios para el escenario actual. Asimismo, permite plantear una evolución progresiva de la arquitectura conforme aumenten el volumen de datos, la frecuencia de actualización o los requerimientos operativos.

Google Drive se utiliza como repositorio compartido para centralizar y organizar los archivos fuente, facilitando su disponibilidad para los procesos de ingesta y su gestión. Esta estrategia complementa el enfoque de bajo costo y permite mantener una solución accesible y escalable para el desarrollo del proyecto.

A partir de Gold se desarrollan dos líneas complementarias de consumo analítico. La primera utiliza el modelo dimensional para construir un dashboard en Power BI, orientado a explorar indicadores, tendencias y características de las colocaciones de créditos hipotecarios. La segunda incorpora recursos semánticos en Unity Catalog (creditos_uc_ejemplo), entre ellos catálogos de negocio, la Metric View MV_COLOCACIONES y funciones SQL analíticas PN-01 a PN-24, que amplían las posibilidades de consulta y análisis, incluyendo su utilización mediante Databricks Genie.

El pipeline de ingeniería de datos es automatizado y reproducible. En cambio, la preparación y validación de los recursos semánticos en Databricks, el desarrollo del dashboard en Power BI y la configuración del espacio Genie se realizan manualmente en sus respectivas plataformas; el repositorio documenta estos componentes, pero no automatiza su despliegue.

## 2. Problema que aborda

Los reportes históricos de colocaciones presentan distintos formatos y delimitadores, y no disponen de una clave de negocio estable. Por ello, cuando los archivos se incorporan, modifican o retiran, es necesario contar con mecanismos que permitan reconocer los cambios entre publicaciones, conservar la trazabilidad de las versiones y homologar la información geográfica. Estas condiciones hacen necesario un proceso de integración y transformación que permita disponer de datos estructurados y consistentes para su posterior análisis.

## 3. Objetivo general

Transformar y organizar los reportes históricos de colocaciones en un modelo dimensional íntegro y trazable, que proporcione una base común para preparar recursos analíticos y semánticos y facilite el análisis de la evolución, distribución y condiciones del financiamiento habitacional mediante Power BI y Databricks Genie.

## 4. Arquitectura general de la solución

La solución integra la preparación de datos y su consumo analítico mediante un flujo que va desde los archivos históricos hasta el modelo dimensional y los recursos semánticos.

[Arquitectura general del proyecto](.archify/architecture-fondo-mivivienda-20261207-123513/fondo-mivivienda-analytics.html)

1. **Fuentes de datos.** El alcance comprende siete archivos históricos de colocaciones, correspondientes a 2018–2024, y un maestro geográfico UBIGEO. Para la primera carga, los archivos se incorporan manualmente al Volume `incoming` de Databricks.
2. **Ingeniería de datos.** En Databricks, SETUP clasifica y valida los archivos; Auto Loader y los procesos de las capas Medallion gestionan la ingesta y transformación. Bronze conserva la entrada trazable, Silver publica los datos tipados y homologados, y Gold procesa los cambios de Silver.
3. **Modelo dimensional Gold.** La capa Gold organiza la información en una tabla de hechos y dimensiones de fecha, IFI, producto y ubicación. Este modelo proporciona una base estructurada y común para el análisis.
4. **Analítica y capa semántica.** En el catálogo `creditos_uc_ejemplo`, los recursos semánticos documentan medidas, dimensiones y reglas de negocio. `MV_COLOCACIONES` se define sobre las tablas Gold, mientras que las funciones SQL PN01–PN24 consultan Gold directamente. Su preparación y validación se realizan manualmente en Databricks.
5. **Experiencias de consumo.** Power BI ofrece un dashboard para explorar visualmente indicadores y tendencias. Databricks Genie permite realizar consultas analíticas en lenguaje natural. Ambas experiencias se preparan manualmente en sus respectivas plataformas.

Como ruta complementaria, el monitor de Google Drive permite detectar cambios y preparar lotes para Medallion. Fue ensayado en un Workspace de Databricks y su programación permanece pausada por defecto.

## 5. Ingeniería de datos: arquitectura Medallion

El pipeline procesa los reportes históricos desde la recepción de archivos hasta la publicación del modelo dimensional Gold. La carga inicial parte de archivos incorporados manualmente al Volume `incoming`; la ruta de Google Drive es complementaria y no es un requisito para ejecutar Medallion.

[Ingesta y sincronización de archivos](.archify/diagrams/02-ingesta-sincronizacion/ingesta-sincronizacion.html)

[Procesamiento mediante arquitectura Medallion](.archify/diagrams/03-procesamiento-medallion/procesamiento-medallion.html)

### Recepción y clasificación

El notebook `00_SETUP` valida los archivos recibidos, los clasifica según sus cabeceras y delimitadores y los asigna a las rutas canónicas de créditos y UBIGEO. También verifica tamaño e integridad SHA-256, registra el inventario y bloquea los archivos que no cumplen el contrato de entrada.

### Bronze: ingesta y conservación trazable

Auto Loader detecta incrementalmente los archivos de entrada mediante flujos y checkpoints separados. Bronze conserva los datos de origen y sus metadatos de archivo e ingesta.

Cuando cambia el inventario, el proceso de consolidación recompone la información a partir del staging y de las copias canónicas de los archivos conocidos. Esto permite gestionar archivos nuevos y corregidos sin depender exclusivamente de los checkpoints.

### Silver: transformación y comparación de snapshots

Silver procesa snapshots completos por archivo. Limpia y tipifica los campos, descarta filas completamente vacías y homologa la geografía con el maestro UBIGEO. Si un código no encuentra coincidencia, conserva la geografía de origen y registra el estado de homologación.

La comparación de snapshots utiliza huellas SHA-256 y evidencia de publicaciones anteriores para identificar archivos nuevos o modificados y seleccionar los que requieren reprocesamiento. Los snapshots validados se publican mediante reemplazos controlados en Delta Lake.

### Gold: actualización incremental

Gold consume el Change Data Feed (CDF) de Silver desde la última versión procesada. Identifica los snapshots afectados y actualiza las dimensiones y la tabla de hechos correspondientes. Después de validar la publicación, registra la versión de Silver consumida.

### Auditoría y orquestación

El Job `medallion`, definido en `resources/medallion.job.yml`, coordina las etapas del pipeline. Las tablas de auditoría registran el inventario de archivos, las ejecuciones por etapa y la evolución del esquema.

Los retiros de archivos siguen un procedimiento controlado y autorizado. La ausencia de un archivo en Drive, por sí sola, no elimina datos publicados.

Para conocer los componentes, controles, decisiones técnicas y procedimientos de recuperación, consulta la [guía de arquitectura](docs/ARCHITECTURE.md), las [decisiones técnicas](docs/DECISIONS.md) y la [guía de operación](docs/OPERATIONS.md).

## 6. Analítica y capa semántica

La capa analítica se construye sobre el modelo dimensional Gold y se complementa con recursos semánticos organizados en Databricks Unity Catalog.

[Modelo dimensional de la capa Gold](.archify/diagrams/04-modelo-dimensional/modelo-dimensional-gold.html)

### Modelo dimensional Gold

La capa Gold utiliza un modelo dimensional de tipo estrella compuesto por la tabla de hechos `fact_creditos` y cuatro dimensiones:

- `dim_fecha`
- `dim_ifi`
- `dim_producto`
- `dim_ubicacion`

Esta estructura permite analizar las colocaciones desde perspectivas temporales, institucionales, comerciales y geográficas.

### Organización de los recursos semánticos

Los recursos se distribuyen en tres esquemas del catálogo `creditos_uc_ejemplo`:

| Esquema | Contenido |
|---|---|
| `gold` | Modelo dimensional y Metric View `MV_COLOCACIONES`. |
| `semantic` | Catálogos de medidas, dimensiones, reglas de negocio, funciones PN y glosario de productos. |
| `ai_lab` | Funciones SQL analíticas PN01–PN24. |

El esquema `semantic` contiene cinco tablas de documentación de negocio: `catalogo_medidas`, `catalogo_dimensiones`, `catalogo_reglas_negocio`, `catalogo_funciones_pn` y `glosario_productos`.

### Metric View y funciones SQL

La Metric View `creditos_uc_ejemplo.gold.MV_COLOCACIONES` se define sobre la tabla de hechos y las cuatro dimensiones Gold. Proporciona una capa de definición semántica para trabajar con dimensiones y medidas analíticas.

El proyecto incorpora también 24 funciones SQL analíticas, definidas en `creditos_uc_ejemplo.ai_lab`. Estas funciones consultan directamente las tablas Gold, sin depender técnicamente de `MV_COLOCACIONES`.

La preparación y publicación de los recursos semánticos se realiza manualmente en Databricks y no forma parte del despliegue automatizado del pipeline Medallion.

Consulta la [guía de recursos semánticos](resources/semantic/README.md) para conocer su organización y procedimiento de preparación.

## 7. Experiencias de consumo

El proyecto contempla dos experiencias de consumo complementarias: un dashboard interactivo en Power BI y consultas analíticas en lenguaje natural mediante Databricks Genie.

[Consumo analítico](.archify/diagrams/05-consumo-analitico/consumo-analitico-final.html)

### Dashboard de Power BI

El dashboard proporciona una interfaz visual para explorar los resultados del modelo dimensional y analizar el comportamiento de las colocaciones de créditos hipotecarios mediante indicadores y visualizaciones.

Su desarrollo se realizó manualmente en Power BI y no forma parte del despliegue automatizado del pipeline de Databricks.

### Consultas analíticas con Databricks Genie

Databricks Genie ofrece una experiencia de consulta en lenguaje natural para facilitar la exploración analítica de las colocaciones sin requerir que el usuario formule directamente consultas SQL.

El repositorio documenta recursos utilizados para orientar esta experiencia, entre ellos las instrucciones del agente (*System Prompt*) y ejemplos de consultas. Su preparación y configuración se realizan manualmente en Databricks.

Los recursos disponibles no incluyen una exportación completa de la configuración del espacio Genie.

## 8. Tecnologías

| Categoría | Tecnologías | Uso en el proyecto |
|---|---|---|
| Plataforma y orquestación | Databricks, Lakeflow Jobs | Ejecución y orquestación del pipeline. |
| Procesamiento | Python 3.12, PySpark | Transformación y validación de datos. |
| Almacenamiento y gobierno | Delta Lake, Unity Catalog | Persistencia, versiones y organización de recursos. |
| Ingesta y cambios | Auto Loader, Delta CDF | Detección de archivos y procesamiento de cambios. |
| Despliegue | Databricks CLI, Declarative Automation Bundles | Despliegue de recursos versionados del pipeline. |
| Conexión a archivos | Google Drive con OAuth | Ruta complementaria del monitor de cambios. |
| Entorno local | Git, `uv` | Control de versiones y gestión del entorno Python. |
| Consultas y semántica | SQL, Metric Views | Consultas analíticas y definiciones semánticas. |
| Visualización | Power BI | Exploración mediante dashboard. |
| Analítica conversacional | Databricks Genie | Consultas en lenguaje natural. |

Databricks Connect se instala por separado. Los recursos semánticos y las experiencias de consumo se preparan manualmente en sus respectivas plataformas.

## 9. Estructura del repositorio

| Ruta | Descripción |
|---|---|
| `data/` | Datos históricos de colocaciones, maestro geográfico UBIGEO y documentación de los archivos de entrada. |
| `notebooks/` | Notebooks de preparación, ingesta y procesamiento Bronze, Silver y Gold, además de procesos complementarios. |
| `scripts/` | Utilidades Python para validación de datos e inspección del historial de ingesta. |
| `docs/` | Documentación de arquitectura, ejecución, DEMO, reproducibilidad y evidencias. |
| `resources/` | Definiciones de Jobs y recursos utilizados para la ejecución y configuración del proyecto. |
| `resources/semantic/` | Guía y notebooks para preparar los catálogos de negocio, la Metric View y las funciones SQL analíticas. |
| `resources/genie/` | Guía de recursos, instrucciones del agente y ejemplos de consultas para Databricks Genie. |
| `.archify/` | Diagramas HTML interactivos de arquitectura, ingesta, procesamiento Medallion, modelo dimensional y consumo analítico. |
| `README.md` | Documento principal de presentación y orientación del repositorio. |

## 10. Requisitos previos

- **DEMO local:** requiere Python 3.12. Puedes utilizar `uv` para seleccionar el intérprete y preparar el entorno local. No requiere conexión a Databricks ni acceso a Google Drive. [Instalación local](docs/INSTALLATION.md).
- **COMPLETA:** requiere `uv`, Databricks CLI, un Workspace con Unity Catalog habilitado, cómputo compatible y acceso a un SQL Warehouse para el aprovisionamiento y las consultas del proyecto. También se necesitan los permisos correspondientes para ejecutar los Jobs y acceder a los recursos del pipeline.
- **Monitor de Google Drive (complementario):** si deseas ensayar esta ruta, necesitas una conexión OAuth de solo lectura a las carpetas de Drive autorizadas. No es necesaria para ejecutar Medallion mediante la carga directa de archivos al Volume `incoming`.

Verifica las capacidades y restricciones de la edición de Databricks que utilices antes de ejecutar la modalidad COMPLETA. Consulta la [configuración](docs/CONFIGURATION.md) y los [límites de Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations).

La preparación de los recursos semánticos, el dashboard de Power BI y la configuración de Databricks Genie se realiza manualmente y no forma parte de los requisitos de ejecución del pipeline.

## 11. Modalidades de reproducción

El proyecto ofrece dos modalidades de reproducción con alcances distintos: una DEMO local para revisar el comportamiento básico de validación y planificación, y una ejecución COMPLETA en Databricks para procesar los datos históricos mediante el pipeline Medallion.

### DEMO local

La DEMO permite ejecutar una simulación local utilizando ocho archivos CSV sintéticos. Mediante herramientas estándar de Python, valida los archivos de entrada, calcula sus huellas y simula las decisiones de publicación ante distintos escenarios.

Desde la raíz del repositorio, ejecuta:

```bash
python -B scripts/demo_local.py
```

Esta modalidad no requiere Databricks, no ejecuta Auto Loader y no construye las capas Bronze, Silver y Gold. Su propósito es ofrecer una reproducción acotada de ciertos controles del proyecto.

Consulta la [guía de la DEMO local](docs/DEMO.md).

### Ejecución COMPLETA en Databricks

La modalidad COMPLETA permite desplegar y ejecutar el pipeline Medallion en un Workspace de Databricks mediante los recursos del proyecto.

El alcance histórico comprende siete archivos CSV de colocaciones, correspondientes al periodo 2018–2024, y el maestro geográfico UBIGEO, ubicados en `data/raw/`. La carga inicial se incorpora al Volume `incoming` para iniciar el procesamiento. Posteriormente, los cambios en los archivos pueden ensayarse mediante el monitor complementario de Google Drive.

Esta modalidad ejecuta los procesos de preparación, ingesta y transformación hasta la publicación del modelo dimensional Gold. No incluye el despliegue automatizado de los recursos semánticos, el dashboard de Power BI ni la configuración del espacio Genie, que se preparan manualmente en sus respectivas plataformas.

Consulta la [guía de ejecución](docs/EXECUTION.md) y la [documentación de los datos de entrada](data/README.md).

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

El detalle de las ejecuciones, los resultados y las evidencias se encuentra en el [informe de reproducibilidad](docs/informe_reproducibilidad.md).

Los resultados deben interpretarse dentro del alcance histórico de las pruebas realizadas en el Workspace de ensayo.

## 13. Documentación y evidencias

El repositorio incluye documentación técnica y recursos visuales que permiten comprender la arquitectura, reproducir las ejecuciones y consultar las decisiones de diseño del proyecto.

### Documentación técnica

| Recurso | Descripción |
|---|---|
| [Instalación](docs/INSTALLATION.md) | Preparación del entorno local. |
| [Configuración](docs/CONFIGURATION.md) | Configuración de Databricks y conexiones complementarias. |
| [Ejecución](docs/EXECUTION.md) | Despliegue y ejecución del pipeline completo. |
| [DEMO](docs/DEMO.md) | Ejecución de la demostración local. |
| [Arquitectura](docs/ARCHITECTURE.md) | Arquitectura y componentes del proyecto. |
| [Decisiones técnicas](docs/DECISIONS.md) | Decisiones y criterios técnicos adoptados. |
| [Operación](docs/OPERATIONS.md) | Operación y seguimiento del pipeline. |
| [Seguridad](docs/SECURITY.md) | Consideraciones de seguridad, credenciales y accesos. |
| [Informe de reproducibilidad](docs/informe_reproducibilidad.md) | Resultados y escenarios de prueba documentados. |
| [Recursos semánticos](resources/semantic/README.md) | Organización y publicación de los recursos semánticos. |
| [Recursos Genie](resources/genie/README.md) | Instrucciones y ejemplos para la configuración del espacio Genie. |

### Diagramas de arquitectura

El proyecto cuenta con cinco diagramas elaborados en Archify. Los enlaces a sus versiones HTML interactivas se encuentran en las secciones 4, 5, 6 y 7, junto a la descripción del componente correspondiente.

### Evidencias visuales

Las capturas de referencia complementan la documentación y muestran las experiencias de consumo analítico.

**Power BI**

![Vista general del dashboard](docs/evidence/powerbi/Entidades.jpeg)

**Databricks Genie**

![Consulta analítica en Genie](docs/evidence/genie/01_consulta_ifi_1.jpeg)

![Consulta analítica en Genie](docs/evidence/genie/01_consulta_ifi_2.jpeg)

![Consulta analítica en Genie](docs/evidence/genie/01_consulta_ifi_3.jpeg)

![Consulta analítica en Genie](docs/evidence/genie/01_consulta_ifi_4.jpeg)

Los diagramas HTML y las capturas visuales deben incorporarse al control de versiones para que sus enlaces y recursos estén disponibles desde GitHub.

## 14. Licencia y contribución

El código y la documentación originales de Luis Andre Jiménez Castillo se distribuyen bajo la licencia [MIT](LICENSE). Los CSV históricos de créditos se atribuyen a Fondo MIVIVIENDA S.A. y se publican en el Portal Nacional de Datos Abiertos del Perú. [Conjunto oficial](https://www.datosabiertos.gob.pe/dataset/colocaciones-de-los-cr%C3%A9ditos-mivivienda) · [Procedencia y licencias de los datos](data/README.md#procedencia-y-licencias).

Databricks Connect se instala por separado y se distribuye bajo la licencia de Databricks. [Databricks Connect](https://pypi.org/project/databricks-connect/).

Para preparar cambios y ejecutar las pruebas locales, consulta las [guías de contribución](CONTRIBUTING.md).

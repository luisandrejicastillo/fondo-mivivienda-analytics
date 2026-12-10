# Recursos semánticos de Fondo MIVIVIENDA

## Ubicación oficial

La única ubicación oficial de trabajo para los cuatro notebooks destinados al Workspace de publicación es `resources/semantic/workspaces/publicacion/`. Las copias anteriores bajo `functions/notebooks/` y `metric_views/notebooks/` se retiran para evitar mantener versiones divergentes.

El diagrama presenta las cinco tablas del modelo dimensional Gold, sus atributos y sus relaciones lógicas. Las claves PK/FK ilustran la lógica del modelo y no implican constraints físicos.

![Modelo dimensional Gold de Fondo MIVIVIENDA](../../.archify/image/modelo-dimensional-gold-fondo-mivivienda.png)

[Abrir diagrama interactivo del modelo dimensional Gold](../../.archify/diagrams/04-modelo-dimensional/modelo-dimensional-gold.html)

## Orden de ejecución

El flujo documentado es **00 → 01 → 02 → funciones**:

1. **`00_SETUP_METRIC_VIEWS_FONDO_MIVIVIENDA`**: usa `creditos_uc_ejemplo.gold`, crea el esquema `semantic` si falta y valida las cinco tablas Gold (`fact_creditos`, `dim_fecha`, `dim_ifi`, `dim_producto` y `dim_ubicacion`). No crea la Metric View.
2. **`01_SEMANTICA_NEGOCIO_FONDO_MIVIVIENDA`**: construye y persiste cinco tablas de documentación en `creditos_uc_ejemplo.semantic`: `catalogo_medidas`, `catalogo_dimensiones`, `catalogo_reglas_negocio`, `catalogo_funciones_pn` y `glosario_productos`. Las vuelve a escribir con `overwrite` y `overwriteSchema` al ejecutarse.
3. **`02_CREACION_MV_COLOCACIONES`**: crea o reemplaza la Metric View `creditos_uc_ejemplo.gold.MV_COLOCACIONES`, basada en la tabla de hechos y las cuatro dimensiones Gold.
4. **`Fondo_Mivivienda_Funciones_PN01_PN24`**: crea el esquema `creditos_uc_ejemplo.ai_lab` si falta y define las 24 funciones SQL PN01–PN24; sus consultas usan las tablas Gold.

El esquema `semantic` contiene documentación de negocio; la Metric View reside en `gold` y las funciones en `ai_lab`. El orden anterior conserva el procedimiento de trabajo acordado. Las funciones consultan Gold y no dependen técnicamente de la Metric View.

## Notas de operación

- Comprueba que existan las cinco tablas de `creditos_uc_ejemplo.gold` antes de empezar.
- Los notebooks contienen DDL `CREATE SCHEMA IF NOT EXISTS`, `CREATE OR REPLACE VIEW` y `CREATE OR REPLACE FUNCTION`. La tabla de cinco catálogos de documentación se escribe en modo overwrite.
- El esquema `semantic` se usa para las tablas de referencia de negocio; no es el destino de `MV_COLOCACIONES`.
- Las copias conservan metadatos y resultados históricos del export recuperado. Esos resultados no se actualizaron al adaptar las referencias del catálogo.
- La estructura local de estos notebooks no implica que se hayan ejecutado en Databricks.
- Estos archivos no incluyen `serialized_space` ni constituyen una exportación completa de la configuración del agente Genie.

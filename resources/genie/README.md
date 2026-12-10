# Recursos de Databricks Genie

Esta carpeta contiene dos tipos de recursos locales para el espacio Genie de
Fondo MIVIVIENDA: el System Prompt y nueve ejemplos de consultas. La guía se
limita a esos componentes y describe los archivos versionados en el repositorio.

## System Prompt

[`system_prompt_genie_mivivienda.md`](system_prompt_genie_mivivienda.md) contiene
las instrucciones de comportamiento para el asistente de análisis. Define su
rol y audiencia, cómo seleccionar entre la Metric View `MV_COLOCACIONES`, las
funciones SQL `fn_pn01`–`fn_pn24` y las tablas Gold, y las reglas de negocio,
calidad, presentación e interpretación que debe respetar.

Entre sus reglas se encuentran responder en español claro, distinguir registros
de colocación de créditos únicos, expresar correctamente unidades y porcentajes,
no inventar ni extrapolar datos, comunicar límites de los indicadores y separar
los resultados observados de las hipótesis. También establece criterios para
periodos ambiguos, rankings, comparaciones y visualizaciones.

## Ejemplos de consultas

Los nueve archivos Markdown de [`examples/`](examples/) ilustran preguntas de
negocio y consultas SQL asociadas. Cada archivo tiene tres partes:

1. **Pregunta del usuario:** la solicitud en lenguaje natural.
2. **Consulta SQL:** una consulta de referencia que muestra el uso de la Metric
   View o de una función SQL especializada.
3. **Usage Guidance:** orientación sobre cuándo usar el ejemplo y cómo
   interpretar o presentar sus resultados.

| Archivo | Tema del ejemplo |
| --- | --- |
| `01_ranking_ifi_monto_financiado.md` | Ranking de IFI por monto financiado. |
| `02_evolucion_mensual_colocaciones.md` | Indicadores mensuales de colocaciones mediante una función SQL. |
| `03_comparacion_condiciones_financiamiento_ifi.md` | Comparación de condiciones financieras por IFI. |
| `04_top5_ifi_monto_financiado.md` | Top 5 de IFI por monto financiado. |
| `05_evolucion_mensual_registros_monto.md` | Registros y montos por mes mediante una función SQL. |
| `06_distribucion_colocaciones_por_producto.md` | Participación de productos mediante una función SQL. |
| `07_comparacion_interanual_colocaciones.md` | Comparación interanual mediante una función SQL. |
| `08_validacion_integridad_referencial.md` | Validación referencial mediante una función SQL. |
| `09_ranking_departamentos_monto_financiado.md` | Ranking geográfico por monto financiado. |

Los ejemplos 1, 3, 4 y 9 consultan la Metric View `MV_COLOCACIONES`; los
ejemplos 2, 5, 6, 7 y 8 muestran funciones SQL especializadas.

## Relación con la configuración del espacio Genie

El System Prompt es el contenido fuente destinado a las instrucciones del
espacio, y los ejemplos proporcionan pares de pregunta y consulta SQL con su
orientación de uso. Para que el espacio los utilice, su contenido debe estar
incorporado en la configuración correspondiente de Genie.

El repositorio contiene estos archivos fuente, pero no contiene un
`serialized_space` que demuestre su vinculación con un espacio concreto ni una
exportación completa de su configuración. Por tanto, esta documentación no
afirma que los recursos estén actualmente cargados o sincronizados en
Databricks.

El diagrama muestra la ruta de consumo entre Gold, la Metric View y Genie.

![Consumo analítico de Fondo MIVIVIENDA](<../../.archify/image/Consumo analítico de Fondo MIVIVIENDA.png>)

[Abrir diagrama interactivo de consumo analítico](<../../.archify/diagrams/05-consumo-analitico/consumo-analitico-final.html>)

Los recursos del repositorio documentan tres rutas alternativas de consulta
para Genie: la Metric View `MV_COLOCACIONES`, las funciones SQL `fn_pn01`–`fn_pn24`
y las tablas Gold. El PNG solo representa visualmente la ruta de la Metric View;
las otras dos no aparecen en el diagrama. Las funciones SQL consultan Gold
directamente y no dependen de la Metric View. Estas rutas documentadas no
demuestran que las conexiones estén activas en la configuración actual del
espacio Genie.

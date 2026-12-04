# Ejemplo 05: Evolución mensual de colocaciones y monto financiado

## Pregunta del usuario

¿Cómo evolucionaron las colocaciones hipotecarias durante 2024? Muéstrame por cada mes la cantidad de registros de colocación y el monto total financiado. Utiliza los nombres completos de los meses en español, identifica los meses de mayor y menor actividad y presenta gráficos de evolución mensual.

## Consulta SQL

```sql
WITH datos_json AS (
    SELECT
        `creditos_uc_ejemplo`.`ai_lab`.`fn_pn07_evolucion_mensual_indicadores`(
            '2024',
            NULL,
            NULL,
            NULL
        ) AS resultado
),
datos_expandidos AS (
    SELECT
        EXPLODE(
            FROM_JSON(
                resultado,
                'array<struct<
                    anio:int,
                    mes:int,
                    nombre_mes:string,
                    total_creditos:bigint,
                    monto_financiado:decimal(18,2),
                    valor_promedio_vivienda:decimal(22,6),
                    ltv_promedio:decimal(8,4)
                >>'
            )
        ) AS dato
    FROM datos_json
)
SELECT
    dato.mes,
    dato.nombre_mes,
    dato.total_creditos AS registros_colocacion,
    dato.monto_financiado,
    dato.valor_promedio_vivienda,
    dato.ltv_promedio
FROM datos_expandidos
ORDER BY dato.mes ASC;
```

## Usage Guidance

Utiliza este ejemplo cuando el usuario solicite la evolución mensual de las colocaciones hipotecarias y necesite identificar los meses de mayor y menor actividad.

Prioriza la función SQL `fn_pn07_evolucion_mensual_indicadores`, que devuelve los indicadores mensuales en formato JSON. Interpreta y expande el resultado para presentar una fila por mes.

Conserva el orden cronológico utilizando el número de mes y muestra el nombre completo del mes en español. No reemplaces esta lógica por una consulta directa a las tablas físicas cuando la función resuelva la solicitud.

Los registros representan colocaciones registradas; los montos están expresados en soles. Puedes utilizar los resultados para generar gráficos y conclusiones descriptivas sin atribuir causas que los datos no demuestren.

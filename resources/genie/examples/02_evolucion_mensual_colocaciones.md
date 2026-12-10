# Ejemplo 02: Evolución mensual de colocaciones hipotecarias

## Pregunta del usuario

¿Cómo evolucionaron las colocaciones hipotecarias durante 2024? Muestra por cada mes la cantidad de registros, el monto financiado, el valor promedio de vivienda y el LTV promedio. Identifica los meses con mayor y menor cantidad de registros. Presenta los meses con sus nombres completos y en orden cronológico.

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

Utilizar este ejemplo cuando el usuario solicite evolución mensual de colocaciones hipotecarias. Priorizar la función SQL `fn_pn07_evolucion_mensual_indicadores` para obtener los indicadores mensuales. La función devuelve un JSON que debe expandirse para presentar los resultados como registros tabulares. Mostrar siempre los nombres completos de los meses y respetar el orden cronológico. Los montos están expresados en soles peruanos (S/) y el LTV se devuelve como proporción decimal, que debe presentarse como porcentaje.

# Ejemplo 06: Distribución de registros de colocación por producto

## Pregunta del usuario

Durante 2024, ¿cómo se distribuyeron los registros de colocación entre los diferentes productos del Fondo MIVIVIENDA? Muestra para cada producto la cantidad de registros, el monto total financiado y su participación porcentual en el total de registros. Ordena los productos de mayor a menor participación e identifica cuál concentra la mayor actividad.

## Consulta SQL

```sql
WITH datos_json AS (
    SELECT
        `creditos_uc_ejemplo`.`ai_lab`.`fn_pn06_participacion_por_producto`(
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
                    producto:string,
                    total_registros:bigint,
                    monto_financiado:decimal(18,2),
                    participacion_creditos_pct:decimal(10,2)
                >>'
            )
        ) AS dato
    FROM datos_json
)
SELECT
    dato.producto,
    dato.total_registros,
    dato.monto_financiado,
    dato.participacion_creditos_pct
FROM datos_expandidos
ORDER BY dato.participacion_creditos_pct DESC;
```

## Usage Guidance

Utiliza este ejemplo cuando el usuario solicite analizar la distribución o participación de los productos de financiamiento.

Prioriza la función SQL `fn_pn06_participacion_por_producto`, que calcula la participación porcentual de cada producto sobre el total de registros de colocación del contexto filtrado.

La participación se calcula mediante el número de registros de cada producto dividido entre el total de registros de todos los productos incluidos en el análisis.

No confundas la participación por cantidad de registros con la participación por monto financiado. Son indicadores diferentes y deben identificarse claramente.

Cuando se solicite participación por monto, utiliza una lógica de cálculo apropiada para ese indicador.

Ordena los resultados de mayor a menor participación y presenta los porcentajes con el símbolo %. Los conteos representan registros de colocación, no créditos únicos.

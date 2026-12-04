# Ejemplo 07: Comparación interanual de colocaciones hipotecarias

## Pregunta del usuario

Compara las colocaciones hipotecarias del Fondo MIVIVIENDA entre 2023 y 2024. Muestra la cantidad de registros, el monto total financiado, el valor promedio de vivienda y el LTV promedio de 2024. Calcula también la variación porcentual interanual de la cantidad de registros y del monto financiado respecto a 2023. Explica brevemente los cambios observados.

## Consulta SQL

```sql
WITH datos_json AS (
    SELECT
        `creditos_uc_ejemplo`.`ai_lab`.`fn_pn10_comparacion_interanual`(
            '2024',
            NULL,
            NULL,
            NULL
        ) AS resultado
),
datos_expandidos AS (
    SELECT
        FROM_JSON(
            resultado,
            'array<struct<
                anio:int,
                total_creditos:bigint,
                monto_financiado:decimal(18,2),
                valor_promedio_vivienda:decimal(22,6),
                ltv_promedio:decimal(8,4),
                variacion_creditos_pct:decimal(12,4),
                variacion_monto_pct:decimal(12,4)
            >>'
        ) AS datos
    FROM datos_json
)
SELECT EXPLODE(datos) AS dato
FROM datos_expandidos;
```

## Usage Guidance

Utiliza este ejemplo cuando el usuario solicite comparar las colocaciones de un año con el año inmediatamente anterior.

Prioriza la función SQL `fn_pn10_comparacion_interanual`, que calcula los indicadores del año solicitado y sus variaciones porcentuales respecto al año anterior.

La función recibe el año de análisis y permite aplicar filtros por IFI, producto y departamento. Para esta consulta se utiliza 2024 y se compara con 2023.

Interpreta las variaciones de cantidad de registros y monto financiado como porcentajes relativos. No confundas estas variaciones con diferencias absolutas ni puntos porcentuales.

Los montos están expresados en soles, el LTV se almacena como proporción decimal y los conteos representan registros de colocación.

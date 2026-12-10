# Ejemplo 09: Ranking de departamentos por monto financiado

## Pregunta del usuario

Durante 2024, ¿qué departamentos concentraron la mayor actividad de colocaciones hipotecarias? Muestra el ranking de los 10 departamentos con mayor monto financiado, incluyendo cantidad de registros, monto financiado, promedio por registro, TEA promedio y LTV promedio. Ordena de mayor a menor monto financiado.

## Consulta SQL

```sql
SELECT
    `departamento`,
    MEASURE(`cantidad_registros`) AS `registros_colocacion`,
    MEASURE(`monto_financiado`) AS `monto_financiado`,
    MEASURE(`monto_promedio_credito`) AS `monto_promedio_credito`,
    MEASURE(`tea_promedio`) AS `tea_promedio`,
    MEASURE(`ltv_promedio`) AS `ltv_promedio`
FROM `creditos_uc_ejemplo`.`gold`.`MV_COLOCACIONES`
WHERE `anio` = 2024
GROUP BY ALL
ORDER BY `monto_financiado` DESC
LIMIT 10;
```

## Usage Guidance

Utiliza preferentemente `MV_COLOCACIONES` para análisis geográficos agregados por departamento. Agrupa por la dimensión `departamento` y utiliza las medidas definidas en la Vista Métrica. Ordena según el indicador solicitado y respeta los filtros temporales y geográficos.

No confundas cantidad de registros de colocación con cantidad de créditos únicos. Los montos están expresados en soles, la TEA en porcentaje y el LTV como proporción porcentual.

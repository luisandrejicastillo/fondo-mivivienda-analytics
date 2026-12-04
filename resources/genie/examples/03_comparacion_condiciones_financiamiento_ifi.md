# Ejemplo 03: Comparación de condiciones de financiamiento por IFI

## Pregunta del usuario

Durante 2024, compara las condiciones de financiamiento de las instituciones financieras. Muestra para cada IFI la cantidad de registros de colocación, el monto total financiado, el monto promedio por registro, la TEA promedio y el plazo promedio en meses. Ordena las instituciones de menor a mayor según su TEA promedio e identifica las cinco con las tasas más bajas.

## Consulta SQL

```sql
SELECT
    `ifi`,
    MEASURE(`cantidad_registros`) AS registros,
    MEASURE(`monto_financiado`) AS monto_financiado,
    MEASURE(`monto_promedio_credito`) AS monto_promedio,
    MEASURE(`tea_promedio`) AS tea_promedio,
    MEASURE(`plazo_promedio`) AS plazo_promedio
FROM `creditos_uc_ejemplo`.`gold`.`MV_COLOCACIONES`
WHERE `anio` = 2024
GROUP BY ALL
ORDER BY `tea_promedio` ASC;
```

## Usage Guidance

Utilizar este ejemplo para consultas que comparen condiciones financieras entre instituciones financieras (IFI), incluyendo TEA, plazo promedio, monto promedio y monto total financiado. Priorizar `MV_COLOCACIONES` y sus medidas semánticas. No reconstruir las métricas desde las tablas Gold cuando la Metric View contiene los campos necesarios.

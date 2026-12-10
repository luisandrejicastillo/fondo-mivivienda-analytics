# Ejemplo 01: Ranking de IFI por monto financiado

## Pregunta del usuario

Durante 2024, ¿cuáles fueron las cinco instituciones financieras con mayor monto financiado? Muestra la cantidad de registros, el monto total financiado, el monto promedio por registro y la TEA promedio. Ordena los resultados de mayor a menor monto financiado.

## Consulta SQL

```sql
SELECT
    `ifi`,
    MEASURE(`cantidad_registros`) AS `registros_colocacion`,
    MEASURE(`monto_financiado`) AS `monto_financiado`,
    MEASURE(`monto_promedio_credito`) AS `monto_promedio_credito`,
    MEASURE(`tea_promedio`) AS `tea_promedio`
FROM `creditos_uc_ejemplo`.`gold`.`MV_COLOCACIONES`
WHERE `anio` = 2024
GROUP BY ALL
ORDER BY `monto_financiado` DESC
LIMIT 5;
```

## Usage Guidance

Utilizar este ejemplo cuando el usuario solicite rankings, comparaciones o indicadores de financiamiento por institución financiera (IFI). Priorizar la Metric View `MV_COLOCACIONES` y sus medidas semánticas. No consultar directamente las tablas Gold cuando la Metric View proporcione las dimensiones y medidas necesarias. Los montos se expresan en soles peruanos (S/) y la TEA en porcentaje.

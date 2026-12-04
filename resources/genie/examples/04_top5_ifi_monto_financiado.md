# Ejemplo 04: Top 5 de IFI por monto financiado

## Pregunta del usuario

Durante 2024, ¿cuáles fueron las cinco instituciones financieras con mayor monto financiado? Para cada una, muestra la cantidad de registros de colocación, el monto total financiado, el monto promedio por registro y la TEA promedio. Ordena de mayor a menor según el monto financiado.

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

Utiliza este ejemplo cuando el usuario solicite rankings de instituciones financieras según el monto financiado. La consulta debe utilizar la Metric View `MV_COLOCACIONES` y sus medidas definidas, agrupando por IFI y ordenando los resultados de mayor a menor monto financiado. Respeta el periodo solicitado y muestra las unidades correspondientes.

# Ejemplo 08: Validación de integridad referencial

## Pregunta del usuario

¿Existen problemas de integridad referencial entre la tabla de hechos y las dimensiones? Revisa si hay registros de colocación que no tengan correspondencia en las dimensiones de fecha, IFI, producto o ubicación. Presenta los resultados de la validación y señala cualquier inconsistencia encontrada.

## Consulta SQL

```sql
SELECT
    creditos_uc_ejemplo.ai_lab.fn_pn12_integridad_referencial(
        NULL, NULL, NULL, NULL
    ) AS resultado;
```

## Usage Guidance

Utiliza `fn_pn12_integridad_referencial` cuando el usuario solicite revisar la integridad referencial entre la tabla de hechos y sus dimensiones.

Presenta los resultados devueltos por la función sin inventar inconsistencias ni asumir que existen errores. Diferencia los registros válidos de los registros sin correspondencia y explica las limitaciones de la validación cuando corresponda.

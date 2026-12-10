# Contribuir

## Preparar el entorno

Sigue la [instalación local](docs/INSTALLATION.md) y trabaja desde la raíz del repositorio. Los cambios de código y documentación pueden revisarse con los fixtures y sin autenticación a Databricks.

```powershell
git switch -c mejora/descripcion-corta
uv sync --locked --python 3.12
```

## Pruebas locales

```powershell
uv run --locked python -B -m unittest discover -s tests -v
```

Las suites de Drive usan los CSV ficticios de `tests/fixtures/drive_sintetico/` y simulan el conector y las llamadas remotas. La integración Delta local se omite si faltan `deltalake` o `pyarrow`. Para incluirla sin cambiar `pyproject.toml` ni `uv.lock`, añade esas dependencias a una ejecución de `uv`. Las versiones siguientes son las usadas en la validación de saneamiento.

La prueba del lote histórico comprueba las huellas, las rutas canónicas, los recuentos y la unicidad de los códigos del maestro UBIGEO. Los escenarios de cambios y reintentos siguen usando fixtures sintéticos. [Datos de entrada](data/README.md)

```powershell
uv run --locked --with deltalake==1.7.0 --with pyarrow==21.0.0 python -B -m unittest discover -s tests -v
```

Si cambias rutas de recursos o referencias a Unity Catalog, actualiza las pruebas de `test_modalidades.py`. Comprueban que la DEMO arranca sin credenciales ni red y que COMPLETA genera referencias coherentes a un Workspace ficticio. Una validación autenticada se realiza en un Workspace aislado y puede crear la ruta de archivos. [Validación del Bundle](docs/EXECUTION.md#1-validar-y-desplegar-el-bundle)

## Convenciones y revisión

1. Mantén los cambios centrados en un comportamiento. Actualiza la guía correspondiente cuando cambien los parámetros o pasos de operación.
2. Conserva los contratos de archivos, la identidad por ruta y SHA-256 y las correlaciones de auditoría. Si cambias una ruta de importación, revisa también la lista de sincronización del Bundle.
3. Usa datos ficticios para regresiones. Conserva los bytes del fixture cuando la prueba dependa de una huella. Limpia salidas de notebooks y revisa el diff por datos y credenciales antes de crear un commit.
4. Describe el problema, el impacto, las pruebas ejecutadas y cualquier pendiente de validación remota en la solicitud de cambios. Identifica los cambios que requieren migración o recuperación antes de aprobarlos.

La documentación vigente está enlazada desde el [README](README.md). Las [decisiones técnicas](docs/DECISIONS.md) explican las garantías que deben conservarse al modificar el pipeline.

## Propuestas de mejora y evolución del proyecto

Antes de implementar una mejora, identifica el comportamiento actual en el código y en las [decisiones técnicas](docs/DECISIONS.md). Reprodúcelo con fixtures o en un Workspace aislado y registra las condiciones iniciales y el resultado. Presenta la propuesta por escrito para revisión con estos elementos.

1. **Problema o comportamiento actual.** Indica dónde ocurre y en qué condiciones.
2. **Evidencia reproducible.** Incluye pasos, entradas, versiones y resultados que permitan repetir la observación. Usa datos sintéticos o evidencia anonimizada.
3. **Propuesta de mejora.** Describe el cambio, su alcance y los contratos afectados.
4. **Justificación técnica.** Explica por qué esperas que el cambio resuelva el comportamiento observado y cómo encaja en la arquitectura.
5. **Beneficio esperado.** Define una métrica y su referencia, como lecturas, duración, costo o pasos manuales.
6. **Impacto.** Indica qué cambiaría en Bronze, Silver, Gold, control, Jobs o infraestructura, según corresponda.
7. **Riesgos y compatibilidad.** Revisa idempotencia, recuperación, datos existentes, permisos y compatibilidad con la arquitectura y la operación.
8. **Pruebas y criterios de aceptación.** Especifica los escenarios, las comprobaciones de regresión y los resultados medibles que permitirían aceptar el cambio.

Las siguientes son oportunidades de evolución que un colaborador puede evaluar para preparar una propuesta.

| Oportunidad | Qué evaluar antes de proponer un cambio |
|---|---|
| **Optimización de Bronze** | En altas y modificaciones, Bronze vuelve a leer los siete CSV históricos de créditos para reconstruir la tabla consolidada. Mide lecturas, escrituras y tiempos para evaluar si se pueden reducir y mejorar la escalabilidad. Define cómo demostrar la integridad del snapshot, la idempotencia, la continuidad de Auto Loader y sus checkpoints, y la conservación de la auditoría. |
| **Eficiencia del procesamiento incremental** | Mide el trabajo de Silver y Gold por snapshot y versión. Identifica operaciones repetidas y define cómo verificar la trazabilidad, la consistencia entre capas y el comportamiento ante reintentos. |
| **Control del alcance de lotes del monitor** | Reproduce el sondeo, el envío y la conciliación cuando aparecen cambios entre corridas. Determina qué evidencia permitiría comprobar que el lote contiene únicamente las rutas y huellas previstas. |
| **Calidad de datos** | Identifica reglas de negocio y casos de homologación que convendría validar antes de promover datos. Aporta ejemplos de filas aceptadas y rechazadas y mide el efecto sobre los registros válidos. |
| **Observabilidad y auditoría** | Revisa si los eventos actuales permiten correlacionar Jobs, tareas, fallos y tiempos. Identifica qué evidencia adicional ayudaría a distinguir un fallo de ejecución de uno de publicación o conciliación. |
| **Automatización de la reproducción** | Repite la instalación desde un clon limpio y mide los pasos manuales y errores de configuración. Identifica qué pasos son repetibles y cuáles requieren OAuth, permisos o una acción del operador. |

Usa la [guía de ejecución](docs/EXECUTION.md) como referencia para reproducir los cuatro escenarios comprobados y aplicar los controles de [seguridad](docs/SECURITY.md) al compartir evidencias.

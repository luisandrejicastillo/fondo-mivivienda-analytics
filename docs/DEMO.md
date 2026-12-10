# DEMO local

La DEMO usa Python 3.12 y los ocho CSV ficticios de `tests/fixtures/drive_sintetico/`. Ejecuta código local de validación y planificación con la biblioteca estándar de Python. Puedes abrir el proyecto en VS Code y seguir este recorrido sin instalar Databricks CLI, activar un horario, autenticarte ni crear recursos externos. [Datos históricos de COMPLETA](../data/README.md#completa)

## Ejecutar

Desde la raíz del proyecto, si `python --version` indica Python 3.12:

```powershell
python -B scripts/demo_local.py
```

Si instalaste Python con las instrucciones de [Instalación](INSTALLATION.md), usa `uv` para seleccionar el intérprete y preparar el entorno mínimo:

```powershell
uv sync --locked --no-dev --python 3.12
uv run --locked --no-dev python -B scripts/demo_local.py
```

La salida JSON muestra los ocho CSV, sus 24 filas de prueba, cabeceras normalizadas, delimitadores, rutas canónicas y huellas SHA-256. La primera planificación devuelve `PREPARAR`. La segunda alimenta el planificador con la misma huella, como si ya estuviera conciliada, y devuelve `NO_HACER_NADA` para cada archivo.

## Qué parte del pipeline puedes comprobar

| Etapa | En local |
|---|---|
| Entrada y Bronze | La DEMO usa el validador compartido de CSV y calcula la firma del inventario de créditos con la función que usa Bronze. |
| Silver | Los fixtures y las suites comprueban esquema y selección por huella. Las transformaciones PySpark de los notebooks y Auto Loader requieren su runtime de Databricks. |
| Gold | La prueba Delta local reproduce un retiro y su propagación mediante CDF en tres tablas temporales. La construcción del modelo dimensional de producción se ejecuta en el Job Medallion. |

Para ejecutar las suites de regresión instala el grupo de desarrollo y sigue [Pruebas locales](../CONTRIBUTING.md#pruebas-locales), incluida la variante con Delta local. Las suites que simulan Databricks preparan sus propias respuestas. Consulta el [diagrama del flujo y la orquestación](ARCHITECTURE.md) para ver cómo se integran estas funciones en el Workspace.

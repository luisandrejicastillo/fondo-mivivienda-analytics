# Instalación local

Estos pasos preparan el entorno en VS Code. Para ejecutar únicamente el recorrido con la biblioteca estándar, puedes partir de Python 3.12 y la guía [DEMO local](DEMO.md). El aprovisionamiento y la ejecución en Databricks se describen en [Configuración](CONFIGURATION.md) y [Ejecución](EXECUTION.md).

## Herramientas

| Herramienta | Uso |
|---|---|
| Git | Clonar y contribuir. [Descargar Git](https://git-scm.com/downloads) |
| VS Code | Editor y terminal. Instala la extensión Python. La extensión Databricks es opcional para explorar el Workspace y editar notebooks. [Descargar VS Code](https://code.visualstudio.com/download) |
| Python 3.12 | Versión de intérprete admitida por `pyproject.toml`. Puedes instalarla con `uv` o con el instalador oficial. [Descargar Python](https://www.python.org/downloads/) |
| `uv` | Instalación del entorno local a partir de `uv.lock`. [Instalar uv](https://docs.astral.sh/uv/getting-started/installation/) |
| Databricks CLI | Para COMPLETA. Autenticación, validación, despliegue y ejecución del Bundle. Se comprobó la ayuda y la validación simulada con v1.27.0. [Instalar Databricks CLI](https://docs.databricks.com/aws/en/dev-tools/cli/install) |

En Windows, puedes instalar la CLI con WinGet. Reabre la terminal después de instalarla.

```powershell
winget install Databricks.DatabricksCLI
databricks --version
uv --version
```

## Clonar y preparar Python

En PowerShell, introduce la URL del repositorio que quieres clonar, o abre la copia local si ya la tienes.

```powershell
$RepoUrl = Read-Host 'URL del repositorio'
git clone $RepoUrl fondo-mivivienda-analytics
Set-Location fondo-mivivienda-analytics
uv python install 3.12 --no-bin
uv sync --locked --python 3.12
uv run --locked python --version
```

La opción `--no-bin` evita instalar un alias global de Python. En VS Code, abre la raíz del proyecto y selecciona el intérprete de `.venv` mediante **Python: Select Interpreter**. Usa `uv run` desde la terminal para seleccionar el intérprete del entorno incluso si el comando global `python` apunta a otra versión. `uv sync` instala el grupo de desarrollo, que declara Databricks Connect `~=18.2.0`. Los notebooks de producción usan `spark`, `dbutils` y servicios del runtime de Databricks. Para comprobar el código local sin un Workspace, usa los comandos de [pruebas](../CONTRIBUTING.md#pruebas-locales).

## Configuración de VS Code

Al abrir la raíz del repositorio en VS Code, [`.vscode/settings.json`](../.vscode/settings.json) proporciona una configuración común para leer y editar notebooks en archivos `.py`. La ventana interactiva de Jupyter reconoce `# COMMAND ----------`, el separador de bloques de código de Databricks, y marcadores habituales de Jupyter como `# %%`. La configuración es exclusiva del editor. El pipeline y la ejecución de notebooks en Databricks funcionan sin ella.

Continúa con la [DEMO local](DEMO.md) o prepara un perfil y Workspace propios para [COMPLETA](CONFIGURATION.md).

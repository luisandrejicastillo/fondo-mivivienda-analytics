$ErrorActionPreference = "Stop"

# Importa los cuatro notebooks semánticos al Workspace de publicación.
# No ejecuta notebooks ni crea tablas, funciones o Metric Views.

$profile = "mivivienda-publicacion"
$destination = "/Workspace/Users/andresitoc831@gmail.com/Genie_MIVIVIENDA"
$sourceDirectory = Join-Path $PSScriptRoot "resources/semantic/workspaces/publicacion"

$notebooks = @(
    "00_SETUP_METRIC_VIEWS_FONDO_MIVIVIENDA.ipynb",
    "01_SEMANTICA_NEGOCIO_FONDO_MIVIVIENDA.ipynb",
    "02_CREACION_MV_COLOCACIONES.ipynb",
    "Fondo_Mivivienda_Funciones_PN01_PN24.ipynb"
)

if (-not (Get-Command databricks -ErrorAction SilentlyContinue)) {
    throw "No se encontró Databricks CLI en PATH."
}

$missing = @()
foreach ($notebook in $notebooks) {
    $localPath = Join-Path $sourceDirectory $notebook
    if (-not (Test-Path -LiteralPath $localPath -PathType Leaf)) {
        $missing += $localPath
    }
}

if ($missing.Count -gt 0) {
    Write-Host "No se encontraron estos notebooks:" -ForegroundColor Red
    $missing | ForEach-Object { Write-Host " - $_" }
    throw "Importación cancelada. No se ha importado ningún notebook."
}

Write-Host "Destino: $destination" -ForegroundColor Cyan
Write-Host "Perfil:  $profile" -ForegroundColor Cyan
Write-Host ""

foreach ($notebook in $notebooks) {
    $localPath = Join-Path $sourceDirectory $notebook
    $remoteName = [System.IO.Path]::GetFileNameWithoutExtension($notebook)
    $remotePath = "$destination/$remoteName"

    Write-Host "Importando: $notebook" -ForegroundColor Yellow

    & databricks workspace import $remotePath `
        --file $localPath `
        --format JUPYTER `
        --language PYTHON `
        --overwrite `
        --profile $profile

    if ($LASTEXITCODE -ne 0) {
        throw "Falló la importación de '$notebook'. Código de salida: $LASTEXITCODE"
    }

    Write-Host "Correcto: $remotePath" -ForegroundColor Green
}

Write-Host ""
Write-Host "Importación completada: $($notebooks.Count) notebooks." -ForegroundColor Green
Write-Host "No se ejecutó ningún notebook ni se modificaron tablas, funciones o Metric Views." -ForegroundColor Cyan

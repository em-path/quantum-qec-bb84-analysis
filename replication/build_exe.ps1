# Construye el ejecutable Windows de replica con PyInstaller.
# Uso (desde la raiz del repositorio):
#   powershell -ExecutionPolicy Bypass -File replication\build_exe.ps1
# Salida:
#   dist\qec-bb84-replica-win64.exe
#   dist\SHA256SUMS.txt

param(
    [string]$Python = "C:\Users\neosa\AppData\Local\Python\pythoncore-3.14-64\python.exe",
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $repo

if (-not (Test-Path -LiteralPath $Python)) {
    $Python = "python"
}
Write-Host "Python usado: $Python"
& $Python --version
if ($LASTEXITCODE -ne 0) { throw "No se encontro un interprete Python valido." }

if (-not $SkipInstall) {
    Write-Host "Instalando/verificando PyInstaller..."
    & $Python -m pip install --quiet --upgrade pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "Fallo la instalacion de PyInstaller." }
}

Write-Host "Compilando ejecutable (PyInstaller)..."
& $Python -m PyInstaller --noconfirm --clean replication\qec_bb84_replica.spec
if ($LASTEXITCODE -ne 0) { throw "Fallo la construccion con PyInstaller." }

$exe = Join-Path $repo "dist\qec-bb84-replica-win64.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "No se genero el ejecutable esperado: $exe"
}

$hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLower()
$sums = Join-Path $repo "dist\SHA256SUMS.txt"
Set-Content -LiteralPath $sums -Value "$hash  qec-bb84-replica-win64.exe" -Encoding ascii

$sizeMB = [math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 2)
Write-Host ""
Write-Host "Ejecutable generado: $exe" -ForegroundColor Green
Write-Host "Tamano: $sizeMB MB"
Write-Host "SHA-256: $hash"
Write-Host "Archivo de sumas: $sums"

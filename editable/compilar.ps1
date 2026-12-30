# Compila los tres documentos editables del PIA en el orden correcto.
# Uso (desde la carpeta editable/):
#   powershell -ExecutionPolicy Bypass -File .\compilar.ps1
# Genera articulo_ieee.pdf, reporte-final.pdf y presentacion_final.pdf en esta
# carpeta y copia los tres a ../pdf/.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

function Invoke-Pass {
    param(
        [string]$Engine,
        [string]$File,
        [int]$Pass
    )
    $log = Join-Path $PSScriptRoot ($File + ".pass" + $Pass + ".log")
    & $Engine -interaction=nonstopmode -halt-on-error $File *> $log
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR al compilar $File con $Engine (pasada $Pass)." -ForegroundColor Red
        Write-Host "Revisar $log"
        exit 1
    }
    Remove-Item $log -ErrorAction SilentlyContinue
}

function Build-Document {
    param(
        [string]$Engine,
        [string]$File,
        [string]$Label
    )
    $base = [System.IO.Path]::GetFileNameWithoutExtension($File)
    if (-not (Get-Command $Engine -ErrorAction SilentlyContinue)) {
        Write-Host "No se encontro el motor '$Engine' en el PATH." -ForegroundColor Red
        exit 1
    }
    Write-Host "Compilando $Label ($Engine, 2 pasadas)..."
    Invoke-Pass -Engine $Engine -File $File -Pass 1
    Invoke-Pass -Engine $Engine -File $File -Pass 2
    if (-not (Test-Path (Join-Path $PSScriptRoot ($base + ".pdf")))) {
        Write-Host "No se genero $base.pdf. Revisar $base.log" -ForegroundColor Red
        exit 1
    }
    Write-Host "  OK: $base.pdf" -ForegroundColor Green
}

# 1) Articulo primero: el informe lo incrusta como Anexo B.
Build-Document -Engine "pdflatex" -File "articulo_ieee.tex" -Label "articulo IEEE"
# 2) Informe final (requiere Arial + XeLaTeX).
Build-Document -Engine "xelatex" -File "reporte-final.tex" -Label "informe final"
# 3) Presentacion Beamer.
Build-Document -Engine "pdflatex" -File "presentacion_final.tex" -Label "presentacion"

$pdfDir = Join-Path (Split-Path $PSScriptRoot -Parent) "pdf"
New-Item -ItemType Directory -Force -Path $pdfDir | Out-Null
foreach ($name in @("articulo_ieee.pdf", "reporte-final.pdf", "presentacion_final.pdf")) {
    Copy-Item (Join-Path $PSScriptRoot $name) (Join-Path $pdfDir $name) -Force
}

Write-Host ""
Write-Host "Compilacion completada. PDFs copiados a ..\pdf\" -ForegroundColor Green
Write-Host "  $pdfDir\articulo_ieee.pdf"
Write-Host "  $pdfDir\reporte-final.pdf"
Write-Host "  $pdfDir\presentacion_final.pdf"

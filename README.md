# PIA QEC en BB84 — Corrección de errores cuánticos y tasa de clave segura

Proyecto de investigación aplicada de la Maestría en Ciberseguridad (UTM):
**corrección de errores cuánticos (QEC) y tasa de clave segura en el protocolo
BB84 bajo canales ruidosos**.

El repositorio reúne los entregables finales, las fuentes editables de los
documentos, el código de simulación, los datos, las figuras y el paquete de
réplica experimental para ejecutar los experimentos en otras computadoras.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/em-path/quantum-qec-bb84-analysis/blob/main/replication/colab_replica.ipynb)

## Entregables finales

- [Informe final del PIA (113 páginas)](pdf/reporte-final.pdf)
- [Artículo académico en formato IEEE (6 páginas)](pdf/articulo_ieee.pdf)
- [Presentación de defensa en Beamer (19 diapositivas)](pdf/presentacion_final.pdf)

## Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `pdf/` | Únicos PDFs finales: informe, artículo IEEE y presentación. |
| `editable/` | Fuentes LaTeX editables de los tres documentos con sus figuras (`editable/figs/`), módulos incrustados (`editable/src/`), `compilar.ps1` y `LEEME.txt`. |
| `replication/` | Réplica experimental: ejecutable de Windows, CLI, cuaderno de Colab, comparador de resultados y carpetas de corridas. |
| `src/` | Módulos de simulación: canal depolarizante, BB84, código de repetición QEC y pipeline integrado. |
| `scripts/` | Barrido de parámetros y generación de figuras. |
| `data/` | Resultados históricos (`final_results.csv`, `optimal_n.csv`) y referencia determinista sembrada (`reference_seed2026_N10000.csv`). |
| `figs/` | Figuras PNG del proyecto (300 DPI). |
| `control_experiment/` | Scripts del experimento de control (QEC frente a redundancia/votación mayoritaria). |
| `requirements.txt` | Dependencias de Python (QuTiP 5.x, NumPy, SciPy, Matplotlib, pandas, seaborn). |

## Réplica en otras computadoras

La carpeta [`replication/`](replication) permite repetir el barrido de las
64 combinaciones `(p, n)`, reproducir las figuras principales y comparar los
resultados contra el histórico guardado.

### Opción 1: ejecutable para Windows (sin instalar Python)

1. Descargar el ejecutable del Release `v1.5.0`:

   <https://github.com/em-path/quantum-qec-bb84-analysis/releases/download/v1.5.0/qec-bb84-replica-win64.exe>

2. Verificar su integridad con `SHA256SUMS.txt` del mismo Release:

   ```powershell
   Get-FileHash .\qec-bb84-replica-win64.exe -Algorithm SHA256
   ```

3. Ejecutar desde PowerShell en una carpeta de trabajo:

   ```powershell
   .\qec-bb84-replica-win64.exe --perfil completo --seed 2026 --figuras principales --alias-maquina win-2 --salida-dir replication\results --zip
   ```

   El perfil `rapido` (`N=1000`, ~2 min) sirve como prueba de humo; el perfil
   `completo` (`N=10000`, ~15–30 min según CPU) es la corrida formal.

### Opción 2: Google Colab

Abrir el cuaderno con la insignia superior o directamente en:

<https://colab.research.google.com/github/em-path/quantum-qec-bb84-analysis/blob/main/replication/colab_replica.ipynb>

El cuaderno clona el repositorio, instala `requirements.txt`, ejecuta la
corrida con `PERFIL="completo"`, `SEED=2026`, muestra la comparación y las
figuras, y permite descargar la carpeta de la corrida en ZIP.

### Opción 3: Python local

```powershell
python -m pip install -r requirements.txt
python replication/replicate.py --perfil completo --seed 2026 --figuras principales --alias-maquina win-local --salida-dir replication/results --zip
```

### Qué produce cada corrida

Cada ejecución crea una carpeta identificable:

```text
replication/results/<run_id>/
  resultados.csv          barrido de 64 celdas (p, n)
  metadatos.json          run_id, fecha/hora UTC, máquina, SO, versiones, seed, N y duración
  figuras/                figuras PNG reproducidas (sin fecha impresa en la imagen)
  figuras_manifiesto.json / .txt   fecha UTC, run_id, hashes y comparación por figura
  comparacion.txt / .json          veredicto frente al histórico y referencia sembrada
```

`<run_id>` = `AAAAMMDD-HHMMSS_<alias>_seed<seed>_N<N>` en UTC. Las figuras
llevan en sus metadatos PNG `Creation Time`, `Run ID` y `Source CSV SHA-256`;
las fechas y hashes también se consultan en los manifiestos.

**Nota sobre comparación:** el histórico `data/final_results.csv` se generó
sin semilla registrada; la comparación contra él es estadística (`|z| <= 3` en
las 64 celdas). La corrida completa con `seed=2026` y `N=10000` además se
compara exactamente contra `data/reference_seed2026_N10000.csv`, que permite
verificar coincidencia bit a bit entre las tres máquinas.

Instrucciones completas: [`replication/LEEME.txt`](replication/LEEME.txt).

## Editar y compilar los documentos

Las fuentes están en [`editable/`](editable) y son autocontenidas: las figuras
se resuelven dentro de `editable/figs/` y los listados de código dentro de
`editable/src/`. Para recompilar los tres documentos en Windows:

```powershell
cd editable
powershell -ExecutionPolicy Bypass -File .\compilar.ps1
```

El script compila en orden:

1. `articulo_ieee.tex` con `pdflatex` (el informe lo incrusta como Anexo B).
2. `reporte-final.tex` con `xelatex` (requiere la fuente Arial instalada).
3. `presentacion_final.tex` con `pdflatex`.

Los PDFs resultantes se copian a `pdf/`. Requisitos, compilación manual y
solución de problemas: [`editable/LEEME.txt`](editable/LEEME.txt).

## Resumen del experimento

- Parámetros: `p = 0.00, 0.02, ..., 0.30` (16 valores) × `n = 1, 3, 5, 7`
  (4 tamaños) = 64 celdas; `N = 10,000` bits lógicos por celda.
- Métricas: QBER, tasa bruta `R = max(0, 1 - 2 H2(QBER))` (cota de
  Shor-Preskill) y tasa efectiva `R_efectiva = R / n`.
- Modelo: canal depolarizante independiente por qubit, código de repetición
  con síndrome y votación mayoritaria.
- Código óptimo por nivel de ruido: `n=1` hasta `p=0.10`; `n=3` para
  `p=0.12–0.18`; `n=5` para `p=0.20–0.26`; `n=7` para `p=0.28–0.30`.
- Experimento de control: para el código de repetición de 3 qubits, la
  corrección por síndrome y la votación mayoritaria son equivalentes; la
  reducción de QBER proviene de la redundancia estructurada y el aporte del
  estudio es el compromiso entre protección y sobrecarga (`1/n`).

## Requisitos

- Python 3.10 o superior (probado con Python 3.14)
- QuTiP 5.x, NumPy, SciPy, Matplotlib, pandas y seaborn
- Para compilar los documentos: TeX Live 2026 (o MiKTeX) con `xelatex` y
  `pdflatex`; fuente Arial para el informe

## Referencias

- Bennett, C. H., & Brassard, G. (1984). *Quantum cryptography: Public key
  distribution and coin tossing*.
- Nielsen, M. A., & Chuang, I. L. (2010). *Quantum Computation and Quantum
  Information*.
- Shor, P. W., & Preskill, J. (2000). *Simple proof of security of the BB84
  quantum key distribution protocol*.
- Gottesman, D. (1997). *Stabilizer codes and quantum error correction*.

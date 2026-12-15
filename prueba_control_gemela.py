#!/usr/bin/env python3
"""
prueba_control_gemela.py - Compatibilidad con el nombre histórico del
experimento de control pareado ("gemelo").

Delega en control_experiment/twin_control_experiment.py conservando los
argumentos de línea de comandos. Sin argumentos, ejecuta la configuración
reportada en el PIA: N=2000, p=0.15, n=3 y semilla compartida 2026.
"""

from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "control_experiment" / "twin_control_experiment.py"
sys.argv[0] = str(SCRIPT)
runpy.run_path(str(SCRIPT), run_name="__main__")

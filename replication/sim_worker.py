"""Trabajador de una celda (p, n) para la replica paralela determinista.

Cada celda fija su propia semilla derivada de la semilla maestra y de los
indices (p, n). El resultado de cada celda no depende del orden de ejecucion
ni del numero de procesos, por lo que es reproducible entre maquinas.
"""

from __future__ import annotations

import numpy as np


def run_cell(task):
    p, n, N, cell_seed = task
    from src.simulation import simulate_bb84_with_qec

    np.random.seed(int(cell_seed))
    result = simulate_bb84_with_qec(N=int(N), p=float(p), n=int(n))
    return float(p), int(n), result

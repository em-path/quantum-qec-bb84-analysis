"""
Figuras matemáticas para la defensa del PIA (QEC en BB84).

Produce:
    - figs/bloch_sphere.png   -> Esfera de Bloch con un estado de superposición
    - figs/density_matrix.png -> Matriz de densidad 2x2 de un qubit decoherente

Uso (desde la raíz del repositorio):
    python scripts/generate_presentation_figs.py

Requiere: qutip 5.x, matplotlib, numpy.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # Permite generar las figuras sin entorno gráfico

import matplotlib.pyplot as plt
import numpy as np
import qutip

# ============================================================
# CONFIGURACIÓN ACADÉMICA
# ============================================================

ROOT = Path(__file__).resolve().parents[1]
RUTA_FIGS = ROOT / "figs"
RUTA_FIGS.mkdir(exist_ok=True)

DPI = 300

plt.rcParams.update({
    "font.size": 12,
    "axes.labelsize": 13,
    "axes.titlesize": 14,
    "savefig.bbox": "tight",
    "mathtext.fontset": "dejavusans",
})

AZUL = "#1f4e79"
GRIS = "#7f7f7f"


# ============================================================
# FIGURA 1: ESFERA DE BLOCH
# ============================================================

def generar_esfera_bloch() -> Path:
    """Esfera de Bloch con el estado |+> = (|0> + |1>)/sqrt(2)."""
    # Estado de superposición sobre el ecuador de la esfera
    psi = (qutip.basis(2, 0) + qutip.basis(2, 1)).unit()

    b = qutip.Bloch(fig=plt.figure(figsize=(4.8, 4.8)))
    b.add_states(psi)

    # Estilo: esfera tenue para que el vector sea el protagonista
    b.sphere_alpha = 0.10
    b.frame_alpha = 0.35
    b.frame_width = 1.3
    b.vector_color = [AZUL]
    b.point_color = [AZUL]
    b.vector_width = 5
    b.font_size = 18

    b.render()

    # Fondo transparente (la diapositiva aporta el color de fondo)
    b.fig.patch.set_alpha(0.0)
    for ax in b.fig.axes:
        ax.patch.set_alpha(0.0)

    ruta = RUTA_FIGS / "bloch_sphere.png"
    b.fig.savefig(ruta, dpi=DPI, transparent=True, pad_inches=0.05)
    plt.close(b.fig)
    return ruta


# ============================================================
# FIGURA 2: MATRIZ DE DENSIDAD 2x2
# ============================================================

def generar_matriz_densidad() -> Path:
    """Matriz de densidad 2x2 con poblaciones desiguales y coherencias parciales.

    rho = [[0.80, 0.30], [0.30, 0.20]]  (autovalores 0.9 y 0.1).
    """
    rho = qutip.Qobj(
        np.array([[0.80, 0.30], [0.30, 0.20]], dtype=complex),
        dims=[[2], [2]],
    )

    real = np.real(rho.full())
    imag = np.imag(rho.full())

    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    im = ax.imshow(real, cmap="viridis", vmin=0.0, vmax=1.0)

    # Anotación numérica de cada elemento (se muestra Re(rho_ij))
    for i in range(2):
        for j in range(2):
            valor = real[i, j]
            color = "white" if valor < 0.55 else "black"
            etiqueta = f"{valor:.2f}"
            if abs(imag[i, j]) > 1e-9:
                etiqueta = f"{valor:.2f}\n{imag[i, j]:+.2f}i"
            ax.text(j, i, etiqueta, ha="center", va="center",
                    color=color, fontsize=16, fontweight="bold")

    ax.set_xticks([0, 1], [r"$|0\rangle$", r"$|1\rangle$"])
    ax.set_yticks([0, 1], [r"$|0\rangle$", r"$|1\rangle$"])
    ax.set_xlabel("Estado medido")
    ax.set_ylabel("Estado preparado")
    ax.set_title(r"Matriz de densidad $\rho$ de un qubit")
    ax.tick_params(length=0)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label(r"$\mathrm{Re}(\rho_{ij})$")

    ruta = RUTA_FIGS / "density_matrix.png"
    fig.savefig(ruta, dpi=DPI, facecolor="white")
    plt.close(fig)
    return ruta


# ============================================================
# EJECUCIÓN
# ============================================================

if __name__ == "__main__":
    r1 = generar_esfera_bloch()
    print(f"Guardada: {r1.relative_to(ROOT)}")

    r2 = generar_matriz_densidad()
    print(f"Guardada: {r2.relative_to(ROOT)}")

    print("Figuras matemáticas generadas correctamente.")

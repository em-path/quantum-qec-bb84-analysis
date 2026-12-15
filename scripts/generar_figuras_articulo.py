"""Genera figuras legibles para el artículo IEEE a partir del CSV de resultados."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "resultados_finales.csv"
if not CSV.exists():
    CSV = ROOT / "data" / "final_results.csv"
OUT = ROOT / "figs"
OUT.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 7.5,
    "axes.labelsize": 8,
    "axes.titlesize": 8,
    "legend.fontsize": 6.2,
    "xtick.labelsize": 6.8,
    "ytick.labelsize": 6.8,
    "axes.linewidth": 0.7,
    "lines.linewidth": 1.3,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

df = pd.read_csv(CSV)
colors = {1: "#c62828", 3: "#1565c0", 5: "#2e7d32", 7: "#6a1b9a"}
markers = {1: "o", 3: "s", 5: "^", 7: "D"}

# Fig. 1: QBER vs p, tamaño de columna IEEE
fig, ax = plt.subplots(figsize=(3.45, 2.55))
for n in [1, 3, 5, 7]:
    sub = df[df["n"] == n].sort_values("p")
    ax.plot(sub["p"], sub["qber"], marker=markers[n], color=colors[n],
            markersize=3.3, label=f"$n={n}$")
ax.axhline(0.11, color="black", linestyle="--", linewidth=0.9)
ax.set_xlabel("Probabilidad de error por qubit, $p$")
ax.set_ylabel("QBER")
ax.grid(True, alpha=0.25, linewidth=0.5)
ax.set_xlim(-0.005, 0.305)
ax.legend(loc="upper left", ncol=1, framealpha=0.9, handlelength=1.4)
fig.tight_layout(pad=0.3)
fig.savefig(OUT / "articulo_qber.png")
plt.close(fig)

# Fig. 2: tasa efectiva vs p, tamaño de columna IEEE
fig, ax = plt.subplots(figsize=(3.45, 2.55))
for n in [1, 3, 5, 7]:
    sub = df[df["n"] == n].sort_values("p")
    ax.plot(sub["p"], sub["tasa_efectiva"], marker=markers[n], color=colors[n],
            markersize=3.3, label=f"$n={n}$")
ax.axvspan(0.10, 0.18, color="orange", alpha=0.14, linewidth=0)
ax.set_xlabel("Probabilidad de error por qubit, $p$")
ax.set_ylabel("$R_{\\mathrm{efectiva}}$")
ax.grid(True, alpha=0.25, linewidth=0.5)
ax.set_xlim(-0.005, 0.305)
ax.set_ylim(-0.02, 1.04)
ax.legend(loc="upper right", framealpha=0.9, handlelength=1.4)
fig.tight_layout(pad=0.3)
fig.savefig(OUT / "articulo_tasa.png")
plt.close(fig)

# Fig. 3: mapa de calor (figura de doble columna IEEE)
piv = df.pivot(index="n", columns="p", values="tasa_efectiva").reindex([1, 3, 5, 7])
fig, ax = plt.subplots(figsize=(7.05, 3.15))
im = ax.imshow(piv.values, aspect="auto", cmap="viridis", vmin=0, vmax=1.0)
ax.set_xticks(np.arange(len(piv.columns)))
ax.set_xticklabels([f"{p:.2f}".rstrip("0").rstrip(".") if p not in (0.0, 0.1, 0.2, 0.3)
                    else f"{p:.1f}" for p in piv.columns], rotation=0)
ax.set_yticks(np.arange(len(piv.index)))
ax.set_yticklabels([str(n) for n in piv.index])
ax.set_xlabel("Probabilidad de error por qubit, $p$")
ax.set_ylabel("Tamaño del código, $n$")
for i in range(piv.shape[0]):
    for j in range(piv.shape[1]):
        val = piv.values[i, j]
        color = "black" if val > 0.55 else "white"
        ax.text(j, i, f"{val:.3f}", ha="center", va="center",
                fontsize=6.1, color=color)
cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
cbar.set_label("$R_{\\mathrm{efectiva}}$", fontsize=8)
cbar.ax.tick_params(labelsize=6.8)
fig.tight_layout(pad=0.3)
fig.savefig(OUT / "articulo_mapa.png")
plt.close(fig)

print("Figuras IEEE generadas en", OUT)

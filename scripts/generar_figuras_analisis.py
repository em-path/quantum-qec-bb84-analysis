"""Genera figuras de validación analítica e incertidumbre a partir del CSV final."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from math import comb

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data" / "resultados_finales.csv"
if not CSV.exists():
    CSV = ROOT / "data" / "final_results.csv"
OUT = ROOT / "figs"
OUT.mkdir(exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 10,
    "axes.labelsize": 11,
    "axes.titlesize": 12,
    "legend.fontsize": 9,
    "grid.alpha": 0.3,
})

df = pd.read_csv(CSV)
ns = [1, 3, 5, 7]
colors = {1: "#d62728", 3: "#1f77b4", 5: "#2ca02c", 7: "#9467bd"}
markers = {1: "o", 3: "s", 5: "^", 7: "D"}


def fallo(n, q):
    return sum(comb(n, k) * (q ** k) * ((1 - q) ** (n - k))
               for k in range((n + 1) // 2, n + 1))


def h2(x):
    x = np.clip(x, 1e-12, 1 - 1e-12)
    return -x * np.log2(x) - (1 - x) * np.log2(1 - x)


def se_qber(row):
    q, m = row["qber"], row["n_cribado"]
    return np.sqrt(max(q * (1 - q), 0.0) / m)


# Figura de validación analítica: panel (a) n=1 y panel (b) n>1
fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))
p_dense = np.linspace(0, 0.30, 200)

ax = axes[0]
sub = df[df["n"] == 1].sort_values("p")
yerr = sub.apply(se_qber, axis=1).values * 1.96
ax.errorbar(sub["p"], sub["qber"], yerr=yerr, fmt="o", color=colors[1],
            markersize=5, capsize=2, label="Simulado ($n=1$, IC 95\\%)")
ax.plot(p_dense, 2 * p_dense / 3, "k--", linewidth=1.6,
        label="Teórico: QBER $=2p/3$")
ax.set_xlabel("Probabilidad de error por qubit, $p$")
ax.set_ylabel("QBER")
ax.set_title("(a) Validación de BB84 sin QEC")
ax.grid(True)
ax.legend(loc="upper left")

ax = axes[1]
for n in [3, 5, 7]:
    sub = df[df["n"] == n].sort_values("p")
    qerr = sub.apply(se_qber, axis=1).values * 1.96
    ax.errorbar(sub["p"], sub["qber"], yerr=qerr, fmt=markers[n] + "-",
                color=colors[n], markersize=5, capsize=2,
                label=f"Simulado ($n={n}$)")
    theory = [max(fallo(n, 2 * p / 3), 1e-6) for p in p_dense]
    ax.plot(p_dense, theory, "--", color=colors[n], alpha=0.65,
            linewidth=1.2, label=f"Teoría mayoría ($n={n}$)")
ax.set_yscale("log")
ax.set_ylim(5e-5, 0.25)
ax.set_xlabel("Probabilidad de error por qubit, $p$")
ax.set_ylabel("QBER residual")
ax.set_title("(b) Códigos de repetición $n=3,5,7$")
ax.grid(True, which="both", alpha=0.25)
ax.legend(loc="lower right", fontsize=7)

fig.tight_layout()
fig.savefig(OUT / "validacion_modelo_analitico.png")
plt.close(fig)

# Figura de incertidumbre de la tasa efectiva (propagación binomial, IC 95 %)
fig, ax = plt.subplots(figsize=(7.2, 4.6))
for n in ns:
    sub = df[df["n"] == n].sort_values("p")
    r = sub["tasa_efectiva"].values
    q = sub["qber"].values
    m = sub["n_cribado"].values
    se = np.sqrt(np.maximum(q * (1 - q), 0.0) / m)
    lo = np.maximum(q - 1.96 * se, 1e-9)
    hi = np.minimum(q + 1.96 * se, 0.5)
    r_lo = np.maximum(1 - 2 * h2(lo), 0.0) / n
    r_hi = np.maximum(1 - 2 * h2(hi), 0.0) / n
    # Si q es cero, el intervalo inferior/superior se aproxima con q = 1.96*se
    mask0 = q == 0
    if mask0.any():
        q_hi = 1.96 * se[mask0]
        r_hi[mask0] = np.maximum(1 - 2 * h2(q_hi), 0.0) / n
        r_lo[mask0] = r[mask0]
    ax.plot(sub["p"], r, marker=markers[n], color=colors[n],
            linewidth=1.6, markersize=4.5, label=f"$n={n}$")
    ax.fill_between(sub["p"], r_lo, r_hi, color=colors[n], alpha=0.14)
ax.set_xlabel("Probabilidad de error por qubit, $p$")
ax.set_ylabel("Tasa de clave efectiva estimada $R_{\\mathrm{efectiva}}$")
ax.set_title("Tasa efectiva con bandas de incertidumbre binomial (IC 95\\%)")
ax.grid(True)
ax.legend(loc="upper right")
fig.tight_layout()
fig.savefig(OUT / "incertidumbre_tasa_efectiva.png")
plt.close(fig)

print("Figuras generadas en", OUT)

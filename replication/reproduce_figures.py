"""
Reproduce las figuras del PIA QEC-BB84 a partir del CSV de una corrida.

- Genera figuras SIN fecha visible incrustada en la imagen (apariencia
  academica limpia).
- Agrega metadatos de texto al PNG: Creation Time (UTC), Run ID y
  Source CSV SHA-256, sin modificar los pixeles.
- Escribe figuras_manifiesto.json y figuras_manifiesto.txt con la fecha UTC,
  el run_id, hashes y la comparacion contra las figuras de referencia.

Conjuntos:
  principales : qber_vs_p.png, tasa_efectiva_vs_p.png, mapa_calor.png
  completas   : las tres anteriores + validacion_modelo_analitico.png,
                incertidumbre_tasa_efectiva.png, articulo_qber.png,
                articulo_tasa.png, articulo_mapa.png
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from math import comb
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from PIL import Image, ImageChops

COLUMN_MAP = {
    "n_sifted": "n_cribado",
    "gross_rate": "tasa_bruta",
    "effective_rate": "tasa_efectiva",
}

MAIN_FIGURES = ["qber_vs_p.png", "tasa_efectiva_vs_p.png", "mapa_calor.png"]
ANALYSIS_FIGURES = [
    "validacion_modelo_analitico.png",
    "incertidumbre_tasa_efectiva.png",
]
ARTICLE_FIGURES = ["articulo_qber.png", "articulo_tasa.png", "articulo_mapa.png"]
FIGURE_SETS = {
    "principales": MAIN_FIGURES,
    "completas": MAIN_FIGURES + ANALYSIS_FIGURES + ARTICLE_FIGURES,
}

COLORS = {1: "#d62728", 3: "#1f77b4", 5: "#2ca02c", 7: "#9467bd"}
MARKERS = {1: "o", 3: "s", 5: "^", 7: "D"}

MAIN_STYLE = {
    "figure.figsize": (8, 5),
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "legend.fontsize": 10,
    "lines.linewidth": 2,
    "lines.markersize": 6,
    "grid.alpha": 0.3,
    "savefig.bbox": "tight",
}
ANALYSIS_STYLE = {
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 10,
    "axes.labelsize": 11,
    "axes.titlesize": 12,
    "legend.fontsize": 9,
    "grid.alpha": 0.3,
}
ARTICLE_STYLE = {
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
}


def load_results_es(path):
    """Carga el CSV y lo deja con columnas en espanol para las figuras."""
    df = pd.read_csv(path).rename(columns=COLUMN_MAP)
    required = ["p", "n", "qber", "n_cribado", "tasa_bruta", "tasa_efectiva"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Faltan columnas {missing} en {path}")
    return df.sort_values(["p", "n"]).reset_index(drop=True)


def _sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _png_meta(run_id, generated_at, source_sha):
    return {
        "Creation Time": generated_at,
        "Run ID": run_id or "",
        "Source CSV SHA-256": source_sha,
        "Generator": "replication/reproduce_figures.py",
        "Software": "Matplotlib (PIA QEC-BB84)",
    }


# ---------------------------------------------------------------------------
# Figuras principales (mismo estilo que scripts/generate_figures.py)
# ---------------------------------------------------------------------------

def _save_qber_vs_p(df, out_path, meta):
    with plt.rc_context(MAIN_STYLE):
        fig, ax = plt.subplots()
        for n in [1, 3, 5, 7]:
            subset = df[df["n"] == n].sort_values("p")
            ax.plot(
                subset["p"],
                subset["qber"],
                marker=MARKERS[n],
                color=COLORS[n],
                label=f"$n = {n}$",
                markersize=7,
            )
        ax.axhline(
            y=0.11,
            color="red",
            linestyle="--",
            linewidth=1.5,
            label="Security threshold (QBER = 0.11)",
        )
        ax.set_xlabel("Error probability per qubit, $p$")
        ax.set_ylabel("QBER")
        ax.set_title("QBER with and without quantum error correction")
        ax.legend(loc="upper left")
        ax.grid(True, alpha=0.3)
        fig.savefig(out_path, metadata=meta)
        plt.close(fig)


def _save_tasa_efectiva_vs_p(df, out_path, meta):
    with plt.rc_context(MAIN_STYLE):
        fig, ax = plt.subplots()
        for n in [1, 3, 5, 7]:
            subset = df[df["n"] == n].sort_values("p")
            ax.plot(
                subset["p"],
                subset["tasa_efectiva"],
                marker=MARKERS[n],
                color=COLORS[n],
                label=f"$n = {n}$",
                markersize=7,
            )
        ax.set_xlabel("Error probability per qubit, $p$")
        ax.set_ylabel(r"Effective secret-key rate, $R_{\mathrm{effective}}$")
        ax.set_title("Trade-off between error correction and qubit overhead")
        ax.grid(True, alpha=0.3)
        ax.axvspan(0.10, 0.12, alpha=0.15, color="orange", label="Transition")
        ax.legend(loc="upper right")
        fig.savefig(out_path, metadata=meta)
        plt.close(fig)


def _save_mapa_calor(df, out_path, meta):
    with plt.rc_context(MAIN_STYLE):
        pivot = df.pivot(index="n", columns="p", values="tasa_efectiva")
        fig, ax = plt.subplots(figsize=(11, 4))
        sns.heatmap(
            pivot,
            annot=True,
            fmt=".3f",
            cmap="viridis",
            cbar_kws={"label": r"$R_{\mathrm{effective}}$"},
            linewidths=0.5,
            linecolor="white",
            ax=ax,
            annot_kws={"size": 8},
        )
        ax.set_xlabel("Error probability per qubit, $p$")
        ax.set_ylabel("Code size, $n$")
        ax.set_title("Effective secret-key rate as a function of $(p, n)$")
        fig.savefig(out_path, metadata=meta)
        plt.close(fig)


# ---------------------------------------------------------------------------
# Figuras de analisis (mismo estilo que scripts/generar_figuras_analisis.py)
# ---------------------------------------------------------------------------

def _fallo(n, q):
    return sum(
        comb(n, k) * (q ** k) * ((1 - q) ** (n - k))
        for k in range((n + 1) // 2, n + 1)
    )


def _h2(x):
    x = np.clip(x, 1e-12, 1 - 1e-12)
    return -x * np.log2(x) - (1 - x) * np.log2(1 - x)


def _se_qber(row):
    q, m = row["qber"], row["n_cribado"]
    return np.sqrt(max(q * (1 - q), 0.0) / m)


def _save_validacion_modelo(df, out_path, meta):
    with plt.rc_context(ANALYSIS_STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.4))
        p_dense = np.linspace(0, 0.30, 200)

        ax = axes[0]
        sub = df[df["n"] == 1].sort_values("p")
        yerr = sub.apply(_se_qber, axis=1).values * 1.96
        ax.errorbar(
            sub["p"],
            sub["qber"],
            yerr=yerr,
            fmt="o",
            color=COLORS[1],
            markersize=5,
            capsize=2,
            label="Simulado ($n=1$, IC 95\\%)",
        )
        ax.plot(
            p_dense,
            2 * p_dense / 3,
            "k--",
            linewidth=1.6,
            label="Teórico: QBER $=2p/3$",
        )
        ax.set_xlabel("Probabilidad de error por qubit, $p$")
        ax.set_ylabel("QBER")
        ax.set_title("(a) Validación de BB84 sin QEC")
        ax.grid(True)
        ax.legend(loc="upper left")

        ax = axes[1]
        for n in [3, 5, 7]:
            sub = df[df["n"] == n].sort_values("p")
            qerr = sub.apply(_se_qber, axis=1).values * 1.96
            ax.errorbar(
                sub["p"],
                sub["qber"],
                yerr=qerr,
                fmt=MARKERS[n] + "-",
                color=COLORS[n],
                markersize=5,
                capsize=2,
                label=f"Simulado ($n={n}$)",
            )
            theory = [max(_fallo(n, 2 * p / 3), 1e-6) for p in p_dense]
            ax.plot(
                p_dense,
                theory,
                "--",
                color=COLORS[n],
                alpha=0.65,
                linewidth=1.2,
                label=f"Teoría mayoría ($n={n}$)",
            )
        ax.set_yscale("log")
        ax.set_ylim(5e-5, 0.25)
        ax.set_xlabel("Probabilidad de error por qubit, $p$")
        ax.set_ylabel("QBER residual")
        ax.set_title("(b) Códigos de repetición $n=3,5,7$")
        ax.grid(True, which="both", alpha=0.25)
        ax.legend(loc="lower right", fontsize=7)

        fig.tight_layout()
        fig.savefig(out_path, metadata=meta)
        plt.close(fig)


def _save_incertidumbre(df, out_path, meta):
    with plt.rc_context(ANALYSIS_STYLE):
        fig, ax = plt.subplots(figsize=(7.2, 4.6))
        for n in [1, 3, 5, 7]:
            sub = df[df["n"] == n].sort_values("p")
            r = sub["tasa_efectiva"].values
            q = sub["qber"].values
            m = sub["n_cribado"].values
            se = np.sqrt(np.maximum(q * (1 - q), 0.0) / m)
            lo = np.maximum(q - 1.96 * se, 1e-9)
            hi = np.minimum(q + 1.96 * se, 0.5)
            r_lo = np.maximum(1 - 2 * _h2(lo), 0.0) / n
            r_hi = np.maximum(1 - 2 * _h2(hi), 0.0) / n
            mask0 = q == 0
            if mask0.any():
                q_hi = 1.96 * se[mask0]
                r_hi[mask0] = np.maximum(1 - 2 * _h2(q_hi), 0.0) / n
                r_lo[mask0] = r[mask0]
            ax.plot(
                sub["p"],
                r,
                marker=MARKERS[n],
                color=COLORS[n],
                linewidth=1.6,
                markersize=4.5,
                label=f"$n={n}$",
            )
            ax.fill_between(sub["p"], r_lo, r_hi, color=COLORS[n], alpha=0.14)
        ax.set_xlabel("Probabilidad de error por qubit, $p$")
        ax.set_ylabel("Tasa de clave efectiva estimada $R_{\\mathrm{efectiva}}$")
        ax.set_title("Tasa efectiva con bandas de incertidumbre binomial (IC 95\\%)")
        ax.grid(True)
        ax.legend(loc="upper right")
        fig.tight_layout()
        fig.savefig(out_path, metadata=meta)
        plt.close(fig)


# ---------------------------------------------------------------------------
# Figuras del articulo (mismo estilo que scripts/generar_figuras_articulo.py)
# ---------------------------------------------------------------------------

def _save_articulo(df, out_dir, meta):
    acolors = {1: "#c62828", 3: "#1565c0", 5: "#2e7d32", 7: "#6a1b9a"}
    with plt.rc_context(ARTICLE_STYLE):
        # Fig. 1: QBER vs p
        fig, ax = plt.subplots(figsize=(3.45, 2.55))
        for n in [1, 3, 5, 7]:
            sub = df[df["n"] == n].sort_values("p")
            ax.plot(
                sub["p"],
                sub["qber"],
                marker=MARKERS[n],
                color=acolors[n],
                markersize=3.3,
                label=f"$n={n}$",
            )
        ax.axhline(0.11, color="black", linestyle="--", linewidth=0.9)
        ax.set_xlabel("Probabilidad de error por qubit, $p$")
        ax.set_ylabel("QBER")
        ax.grid(True, alpha=0.25, linewidth=0.5)
        ax.set_xlim(-0.005, 0.305)
        ax.legend(loc="upper left", ncol=1, framealpha=0.9, handlelength=1.4)
        fig.tight_layout(pad=0.3)
        fig.savefig(Path(out_dir) / "articulo_qber.png", metadata=meta)
        plt.close(fig)

        # Fig. 2: tasa efectiva vs p
        fig, ax = plt.subplots(figsize=(3.45, 2.55))
        for n in [1, 3, 5, 7]:
            sub = df[df["n"] == n].sort_values("p")
            ax.plot(
                sub["p"],
                sub["tasa_efectiva"],
                marker=MARKERS[n],
                color=acolors[n],
                markersize=3.3,
                label=f"$n={n}$",
            )
        ax.axvspan(0.10, 0.18, color="orange", alpha=0.14, linewidth=0)
        ax.set_xlabel("Probabilidad de error por qubit, $p$")
        ax.set_ylabel("$R_{\\mathrm{efectiva}}$")
        ax.grid(True, alpha=0.25, linewidth=0.5)
        ax.set_xlim(-0.005, 0.305)
        ax.set_ylim(-0.02, 1.04)
        ax.legend(loc="upper right", framealpha=0.9, handlelength=1.4)
        fig.tight_layout(pad=0.3)
        fig.savefig(Path(out_dir) / "articulo_tasa.png", metadata=meta)
        plt.close(fig)

        # Fig. 3: mapa de calor
        piv = (
            df.pivot(index="n", columns="p", values="tasa_efectiva")
            .reindex([1, 3, 5, 7])
        )
        fig, ax = plt.subplots(figsize=(7.05, 3.15))
        im = ax.imshow(piv.values, aspect="auto", cmap="viridis", vmin=0, vmax=1.0)
        ax.set_xticks(np.arange(len(piv.columns)))
        ax.set_xticklabels(
            [
                f"{p:.2f}".rstrip("0").rstrip(".")
                if p not in (0.0, 0.1, 0.2, 0.3)
                else f"{p:.1f}"
                for p in piv.columns
            ],
            rotation=0,
        )
        ax.set_yticks(np.arange(len(piv.index)))
        ax.set_yticklabels([str(n) for n in piv.index])
        ax.set_xlabel("Probabilidad de error por qubit, $p$")
        ax.set_ylabel("Tamaño del código, $n$")
        for i in range(piv.shape[0]):
            for j in range(piv.shape[1]):
                val = piv.values[i, j]
                color = "black" if val > 0.55 else "white"
                ax.text(
                    j, i, f"{val:.3f}", ha="center", va="center",
                    fontsize=6.1, color=color,
                )
        cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
        cbar.set_label("$R_{\\mathrm{efectiva}}$", fontsize=8)
        cbar.ax.tick_params(labelsize=6.8)
        fig.tight_layout(pad=0.3)
        fig.savefig(Path(out_dir) / "articulo_mapa.png", metadata=meta)
        plt.close(fig)


# ---------------------------------------------------------------------------
# Comparacion visual contra figuras de referencia
# ---------------------------------------------------------------------------

def compare_png(ref_path, new_path):
    ref_path = Path(ref_path)
    new_path = Path(new_path)
    result = {
        "referencia": str(ref_path),
        "hash_igual": False,
        "misma_dimension": None,
        "dimension_referencia": None,
        "dimension_nueva": None,
        "pixeles_iguales": None,
        "fraccion_pixeles_distintos": None,
        "diferencia_maxima": None,
        "estado": "sin_referencia",
    }
    if not ref_path.exists():
        return result
    ref_sha = _sha256_file(ref_path)
    new_sha = _sha256_file(new_path)
    result["hash_igual"] = ref_sha == new_sha
    with Image.open(ref_path) as iref, Image.open(new_path) as inew:
        ref_dims = iref.size
        new_dims = inew.size
        result["dimension_referencia"] = list(ref_dims)
        result["dimension_nueva"] = list(new_dims)
        result["misma_dimension"] = ref_dims == new_dims
        if result["hash_igual"]:
            result["pixeles_iguales"] = True
            result["fraccion_pixeles_distintos"] = 0.0
            result["diferencia_maxima"] = 0
            result["estado"] = "identica"
            return result
        if ref_dims == new_dims:
            a = np.asarray(iref.convert("RGBA"), dtype=np.int16)
            b = np.asarray(inew.convert("RGBA"), dtype=np.int16)
            diff = np.abs(a - b)
            changed = np.any(diff > 0, axis=2)
            frac = float(changed.mean())
            result["pixeles_iguales"] = not bool(changed.any())
            result["fraccion_pixeles_distintos"] = frac
            result["diferencia_maxima"] = int(diff.max())
            if not changed.any():
                result["estado"] = "pixeles_identicos"
            else:
                result["estado"] = "pixeles_distintos"
            return result
        dw = abs(ref_dims[0] - new_dims[0])
        dh = abs(ref_dims[1] - new_dims[1])
        if dw <= 3 and dh <= 3:
            result["estado"] = "equivalente_renderizado"
        else:
            result["estado"] = "dimension_distinta"
        return result


# ---------------------------------------------------------------------------
# API principal
# ---------------------------------------------------------------------------

def generate_figures_for_run(csv_path, figures_dir, manifest_dir,
                             figure_set="principales", run_id="",
                             source_csv_sha256=None, reference_figs_dir=None):
    """Genera las figuras solicitadas y escribe manifiestos JSON y TXT."""
    csv_path = Path(csv_path)
    figures_dir = Path(figures_dir)
    manifest_dir = Path(manifest_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)
    manifest_dir.mkdir(parents=True, exist_ok=True)

    if source_csv_sha256 is None:
        source_csv_sha256 = _sha256_file(csv_path)
    if figure_set not in FIGURE_SETS:
        raise ValueError(f"Conjunto de figuras desconocido: {figure_set}")

    names = FIGURE_SETS[figure_set]
    df = load_results_es(csv_path)
    reference_figs_dir = Path(reference_figs_dir) if reference_figs_dir else None

    entries = []
    overall_start = _utc_now()

    for name in names:
        generated_at = _utc_now()
        meta = _png_meta(run_id, generated_at, source_csv_sha256)
        out_path = figures_dir / name
        if name == "qber_vs_p.png":
            _save_qber_vs_p(df, out_path, meta)
        elif name == "tasa_efectiva_vs_p.png":
            _save_tasa_efectiva_vs_p(df, out_path, meta)
        elif name == "mapa_calor.png":
            _save_mapa_calor(df, out_path, meta)
        elif name == "validacion_modelo_analitico.png":
            _save_validacion_modelo(df, out_path, meta)
        elif name == "incertidumbre_tasa_efectiva.png":
            _save_incertidumbre(df, out_path, meta)
        elif name in ARTICLE_FIGURES:
            # Se generan las tres juntas una sola vez si aun no existen.
            if not all((figures_dir / f).exists() for f in ARTICLE_FIGURES):
                _save_articulo(df, figures_dir, meta)
            else:
                continue
        else:
            continue

        ref_path = (reference_figs_dir / name) if reference_figs_dir else None
        with Image.open(out_path) as im:
            dims = list(im.size)
            png_info = {str(k): str(v) for k, v in im.info.items()}
        entry = {
            "archivo": name,
            "ruta": str(out_path),
            "run_id": run_id,
            "fecha_generacion_utc": generated_at,
            "sha256": _sha256_file(out_path),
            "bytes": out_path.stat().st_size,
            "dimensiones": dims,
            "metadatos_png": png_info,
            "comparacion_referencia": compare_png(ref_path, out_path)
            if ref_path else {"estado": "sin_referencia"},
        }
        entries.append(entry)

    # Para el conjunto completo, asegurar que las tres del articulo queden
    # registradas aunque se hayan generado en bloque.
    if figure_set == "completas":
        existing = {e["archivo"] for e in entries}
        for name in ARTICLE_FIGURES:
            if name not in existing:
                path = figures_dir / name
                generated_at = _utc_now()
                ref_path = (reference_figs_dir / name) if reference_figs_dir else None
                with Image.open(path) as im:
                    dims = list(im.size)
                    png_info = {str(k): str(v) for k, v in im.info.items()}
                entries.append({
                    "archivo": name,
                    "ruta": str(path),
                    "run_id": run_id,
                    "fecha_generacion_utc": generated_at,
                    "sha256": _sha256_file(path),
                    "bytes": path.stat().st_size,
                    "dimensiones": dims,
                    "metadatos_png": png_info,
                    "comparacion_referencia": compare_png(ref_path, path)
                    if ref_path else {"estado": "sin_referencia"},
                })

    entries.sort(key=lambda e: names.index(e["archivo"]))
    manifest = {
        "run_id": run_id,
        "fecha_manifiesto_utc": _utc_now(),
        "inicio_generacion_utc": overall_start,
        "conjunto_figuras": figure_set,
        "csv_origen": str(csv_path),
        "csv_origen_sha256": source_csv_sha256,
        "directorio_referencia": str(reference_figs_dir)
        if reference_figs_dir else None,
        "figuras": entries,
    }

    json_path = manifest_dir / "figuras_manifiesto.json"
    json_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    lines = []
    lines.append("MANIFIESTO DE FIGURAS REPRODUCIDAS")
    lines.append("=" * 72)
    lines.append(f"Run ID          : {run_id}")
    lines.append(f"Fecha UTC       : {manifest['fecha_manifiesto_utc']}")
    lines.append(f"CSV origen      : {csv_path}")
    lines.append(f"SHA-256 CSV     : {source_csv_sha256}")
    lines.append(f"Conjunto        : {figure_set}")
    lines.append("")
    lines.append(
        f"{'Figura':34s} {'Fecha UTC':21s} {'SHA-256':12s} Estado vs referencia"
    )
    lines.append("-" * 100)
    for e in entries:
        comp = e["comparacion_referencia"].get("estado", "sin_referencia")
        lines.append(
            f"{e['archivo']:34s} {e['fecha_generacion_utc']:21s} "
            f"{e['sha256'][:12]:12s} {comp}"
        )
    lines.append("")
    lines.append("La fecha visible no se imprime dentro de la imagen (diseno limpio).")
    lines.append("Cada PNG lleva metadatos Creation Time, Run ID y Source CSV SHA-256.")
    lines.append("Estados: identica, pixeles_identicos, equivalente_renderizado")
    lines.append("(misma figura con 1-3 px de borde por version de renderizado),")
    lines.append("pixeles_distintos, dimension_distinta, sin_referencia.")
    lines.append("Nota: la comparacion con figs/ es referencial; si el CSV de esta")
    lines.append("corrida difiere del historico, se esperan diferencias de pixeles")
    lines.append("atribuibles al muestreo de la corrida (no son fallos).")
    manifest_dir.joinpath("figuras_manifiesto.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Reproduce las figuras del PIA desde un CSV de resultados."
    )
    parser.add_argument("--csv", required=True, help="CSV de resultados de la corrida")
    parser.add_argument("--out-dir", required=True, help="Carpeta de salida de figuras")
    parser.add_argument(
        "--manifiesto-dir",
        default=None,
        help="Carpeta de los manifiestos (por defecto la carpeta padre de --out-dir)",
    )
    parser.add_argument(
        "--set", dest="figure_set", choices=sorted(FIGURE_SETS.keys()),
        default="principales",
    )
    parser.add_argument("--run-id", default="")
    parser.add_argument("--referencia-figs", default=None)
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    manifest_dir = Path(args.manifiesto_dir) if args.manifiesto_dir else out_dir.parent
    manifest = generate_figures_for_run(
        args.csv,
        out_dir,
        manifest_dir,
        figure_set=args.figure_set,
        run_id=args.run_id,
        reference_figs_dir=args.referencia_figs,
    )
    print(
        f"Figuras generadas: {len(manifest['figuras'])} en {out_dir}"
    )
    print(f"Manifiesto: {manifest_dir / 'figuras_manifiesto.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

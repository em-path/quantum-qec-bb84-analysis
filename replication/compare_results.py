"""
Comparador de resultados del PIA QEC-BB84.

Dos modos:
  - estadistico: compara un barrido nuevo contra el historico
    data/final_results.csv (generado sin semilla) mediante un estadistico z
    de dos proporciones binomiales por celda (p, n).
  - exacto: compara dos barridos celda por celda exigiendo igualdad numerica
    (se usa entre replicas con la misma semilla y contra la referencia
    determinista data/reference_seed2026_N10000.csv).

Uso CLI:
  python replication/compare_results.py --nuevo resultados.csv \
      --referencia data/final_results.csv --N-nuevo 10000 --json salida.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

COLUMN_MAP = {
    "n_cribado": "n_sifted",
    "tasa_bruta": "gross_rate",
    "tasa_efectiva": "effective_rate",
}
REQUIRED_COLUMNS = ["p", "n", "qber", "n_sifted", "gross_rate", "effective_rate"]
RATE_COLUMNS = ["qber", "n_sifted", "gross_rate", "effective_rate"]


def load_results(path):
    """Carga un CSV de resultados y normaliza los nombres de columnas."""
    df = pd.read_csv(path)
    df = df.rename(columns=COLUMN_MAP)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(
            f"{path}: faltan columnas {missing}. Presentes: {list(df.columns)}"
        )
    df = df[REQUIRED_COLUMNS].copy()
    df["p"] = df["p"].astype(float).round(6)
    df["n"] = df["n"].astype(int)
    return df.sort_values(["p", "n"]).reset_index(drop=True)


def _merge(new_df, ref_df):
    merged = new_df.merge(
        ref_df,
        on=["p", "n"],
        how="inner",
        suffixes=("_nuevo", "_ref"),
    )
    if len(merged) != len(ref_df) or len(merged) != len(new_df):
        raise ValueError(
            "Las celdas (p, n) no coinciden: "
            f"nuevo={len(new_df)}, referencia={len(ref_df)}, comunes={len(merged)}"
        )
    return merged


def _finite(value):
    if isinstance(value, float) and (math.isinf(value) or math.isnan(value)):
        return None
    return value


def compare_statistical(new_df, ref_df, N_new=None, N_ref=10000,
                        z_threshold=3.0, n_sifted_sigma=4.0):
    """Comparacion estadistica por celda contra un barrido de referencia."""
    merged = _merge(new_df, ref_df)
    cells = []
    for _, row in merged.iterrows():
        q_new = float(row["qber_nuevo"])
        q_ref = float(row["qber_ref"])
        m_new = int(round(float(row["n_sifted_nuevo"])))
        m_ref = int(round(float(row["n_sifted_ref"])))

        e_new = q_new * m_new
        e_ref = q_ref * m_ref
        if m_new + m_ref <= 0:
            z_q = 0.0
        else:
            p_pool = (e_new + e_ref) / (m_new + m_ref)
            if p_pool <= 0.0 or p_pool >= 1.0:
                z_q = 0.0 if abs(q_new - q_ref) < 1e-15 else float("inf")
            else:
                se = math.sqrt(
                    p_pool * (1.0 - p_pool) * (1.0 / m_new + 1.0 / m_ref)
                )
                z_q = (q_new - q_ref) / se

        z_n_new = None
        if N_new:
            sigma_new = math.sqrt(N_new) / 2.0
            z_n_new = (m_new - N_new / 2.0) / sigma_new
        z_n_ref = None
        if N_ref:
            sigma_ref = math.sqrt(N_ref) / 2.0
            z_n_ref = (m_ref - N_ref / 2.0) / sigma_ref

        cells.append({
            "p": float(row["p"]),
            "n": int(row["n"]),
            "qber_nuevo": q_new,
            "qber_ref": q_ref,
            "delta_qber": q_new - q_ref,
            "z_qber": _finite(z_q),
            "n_sifted_nuevo": m_new,
            "n_sifted_ref": m_ref,
            "delta_n_sifted": m_new - m_ref,
            "z_n_sifted_nuevo": _finite(z_n_new) if z_n_new is not None else None,
            "z_n_sifted_ref": _finite(z_n_ref) if z_n_ref is not None else None,
            "delta_gross_rate": float(row["gross_rate_nuevo"] - row["gross_rate_ref"]),
            "delta_effective_rate": float(
                row["effective_rate_nuevo"] - row["effective_rate_ref"]
            ),
        })

    z_vals = [abs(c["z_qber"]) for c in cells if c["z_qber"] is not None]
    max_z = max(z_vals) if z_vals else 0.0
    over_z = [c for c in cells if c["z_qber"] is not None and abs(c["z_qber"]) > z_threshold]
    max_delta_qber = max(abs(c["delta_qber"]) for c in cells)
    max_delta_gross = max(abs(c["delta_gross_rate"]) for c in cells)
    max_delta_eff = max(abs(c["delta_effective_rate"]) for c in cells)

    n_out = 0
    z_n_new_vals = [abs(c["z_n_sifted_nuevo"]) for c in cells
                    if c["z_n_sifted_nuevo"] is not None]
    z_n_ref_vals = [abs(c["z_n_sifted_ref"]) for c in cells
                    if c["z_n_sifted_ref"] is not None]
    if z_n_new_vals:
        n_out += sum(1 for z in z_n_new_vals if z > n_sifted_sigma)
    if z_n_ref_vals:
        n_out += sum(1 for z in z_n_ref_vals if z > n_sifted_sigma)

    compatible = (len(over_z) == 0) and (n_out == 0)
    return {
        "modo": "estadistico",
        "N_nuevo": N_new,
        "N_referencia": N_ref,
        "celdas": len(cells),
        "criterio_z_qber": z_threshold,
        "criterio_n_sifted_sigma": n_sifted_sigma,
        "max_abs_z_qber": max_z,
        "celdas_fuera_z_qber": len(over_z),
        "max_abs_delta_qber": max_delta_qber,
        "max_abs_delta_gross_rate": max_delta_gross,
        "max_abs_delta_effective_rate": max_delta_eff,
        "max_abs_z_n_sifted_nuevo": max(z_n_new_vals) if z_n_new_vals else None,
        "max_abs_z_n_sifted_referencia": max(z_n_ref_vals) if z_n_ref_vals else None,
        "n_sifted_fuera_sigma": n_out,
        "veredicto": "COMPATIBLE" if compatible else "NO COMPATIBLE",
        "celdas_detalle": cells,
    }


def compare_exact(df_a, df_b):
    """Comparacion exacta celda por celda entre dos barridos normalizados."""
    merged = _merge(df_a, df_b)
    mismatches = []
    max_abs_diff = 0.0
    for _, row in merged.iterrows():
        for col in RATE_COLUMNS:
            va = row[f"{col}_nuevo"]
            vb = row[f"{col}_ref"]
            try:
                diff = abs(float(va) - float(vb))
            except (TypeError, ValueError):
                diff = float("inf")
            if diff > 0.0:
                mismatches.append({
                    "p": float(row["p"]),
                    "n": int(row["n"]),
                    "campo": col,
                    "valor_a": va,
                    "valor_b": vb,
                    "diferencia": diff,
                })
                if math.isfinite(diff) and diff > max_abs_diff:
                    max_abs_diff = diff
    return {
        "modo": "exacto",
        "celdas": len(merged),
        "identico": len(mismatches) == 0,
        "discrepancias": len(mismatches),
        "max_abs_diferencia": max_abs_diff,
        "detalle_discrepancias": mismatches[:50],
    }


def format_statistical_text(result, nuevo="", referencia=""):
    lines = []
    lines.append("COMPARACION ESTADISTICA CONTRA RESULTADOS GUARDADOS")
    lines.append("=" * 64)
    if nuevo:
        lines.append(f"Resultado nuevo : {nuevo}")
    if referencia:
        lines.append(f"Referencia      : {referencia}")
    lines.append(f"N nuevo         : {result.get('N_nuevo')}")
    lines.append(f"N referencia    : {result.get('N_referencia')}")
    lines.append(f"Celdas (p, n)   : {result['celdas']}")
    lines.append("")
    lines.append(f"max |z| QBER                     : {result['max_abs_z_qber']:.3f}")
    lines.append(f"Celdas con |z| > {result['criterio_z_qber']:.1f}          : {result['celdas_fuera_z_qber']}")
    lines.append(f"max |delta QBER|                 : {result['max_abs_delta_qber']:.6f}")
    lines.append(f"max |delta R_bruta|              : {result['max_abs_delta_gross_rate']:.6f}")
    lines.append(f"max |delta R_efectiva|           : {result['max_abs_delta_effective_rate']:.6f}")
    lines.append(
        f"max |z| n_cribado (nuevo)        : {result['max_abs_z_n_sifted_nuevo']}"
    )
    lines.append(
        f"max |z| n_cribado (referencia)   : {result['max_abs_z_n_sifted_referencia']}"
    )
    lines.append(
        f"n_cribado fuera de {result['criterio_n_sifted_sigma']:.1f} sigma : {result['n_sifted_fuera_sigma']}"
    )
    lines.append("")
    lines.append(f"VEREDICTO: {result['veredicto']}")
    lines.append("")
    lines.append("Criterio: |z| <= 3 en las 64 celdas y n_cribado dentro de 4 sigma")
    lines.append("de N/2. Diferencias esperadas por muestreo binomial (el CSV")
    lines.append("historico no tiene semilla registrada).")
    top = sorted(
        [c for c in result["celdas_detalle"] if c["z_qber"] is not None],
        key=lambda c: abs(c["z_qber"]),
        reverse=True,
    )[:5]
    if top:
        lines.append("")
        lines.append("Mayores |z| por celda (p, n):")
        for c in top:
            lines.append(
                f"  p={c['p']:.2f} n={c['n']}  QBER nuevo={c['qber_nuevo']:.5f} "
                f"ref={c['qber_ref']:.5f}  delta={c['delta_qber']:+.5f}  "
                f"z={c['z_qber']:+.3f}"
            )
    return "\n".join(lines) + "\n"


def format_exact_text(result, etiqueta=""):
    lines = []
    lines.append("COMPARACION EXACTA ENTRE REPLICAS")
    lines.append("=" * 64)
    if etiqueta:
        lines.append(f"Comparacion     : {etiqueta}")
    lines.append(f"Celdas (p, n)   : {result['celdas']}")
    lines.append(f"Identico        : {'SI' if result['identico'] else 'NO'}")
    lines.append(f"Discrepancias   : {result['discrepancias']}")
    lines.append(f"max |diferencia|: {result['max_abs_diferencia']}")
    if result["detalle_discrepancias"]:
        lines.append("")
        lines.append("Primeras discrepancias:")
        for d in result["detalle_discrepancias"][:10]:
            lines.append(
                f"  p={d['p']:.2f} n={d['n']} {d['campo']}: "
                f"{d['valor_a']} vs {d['valor_b']} (diff={d['diferencia']})"
            )
    return "\n".join(lines) + "\n"


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Compara resultados nuevos contra una referencia."
    )
    parser.add_argument("--nuevo", required=True, help="CSV nuevo (barrido)")
    parser.add_argument(
        "--referencia",
        default="data/final_results.csv",
        help="CSV de referencia (por defecto data/final_results.csv)",
    )
    parser.add_argument("--N-nuevo", type=int, default=10000,
                        help="Bits logicos por celda del barrido nuevo")
    parser.add_argument("--N-referencia", type=int, default=10000,
                        help="Bits logicos por celda de la referencia")
    parser.add_argument("--modo", choices=["estadistico", "exacto"],
                        default="estadistico")
    parser.add_argument("--json", default=None, help="Ruta del JSON de salida")
    parser.add_argument("--txt", default=None, help="Ruta del informe de texto")
    args = parser.parse_args(argv)

    nuevo = load_results(args.nuevo)
    ref = load_results(args.referencia)
    if args.modo == "exacto":
        result = compare_exact(nuevo, ref)
        result["referencia"] = args.referencia
        result["nuevo"] = args.nuevo
        text = format_exact_text(result, f"{args.nuevo} vs {args.referencia}")
        ok = result["identico"]
    else:
        result = compare_statistical(
            nuevo, ref, N_new=args.N_nuevo, N_ref=args.N_referencia
        )
        result["referencia"] = args.referencia
        result["nuevo"] = args.nuevo
        text = format_statistical_text(
            result, nuevo=args.nuevo, referencia=args.referencia
        )
        ok = result["veredicto"] == "COMPATIBLE"

    print(text)
    if args.txt:
        Path(args.txt).parent.mkdir(parents=True, exist_ok=True)
        Path(args.txt).write_text(text, encoding="utf-8")
    if args.json:
        write_json(args.json, result)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())

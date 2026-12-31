"""
CLI de replica experimental del PIA QEC-BB84.

Ejecuta el barrido de 64 combinaciones (p, n), fija la semilla para hacer la
corrida determinista, reproduce las figuras a partir del CSV de la corrida,
compara contra los resultados historicos y guarda una carpeta identificable
por run_id con fecha/hora UTC.

No modifica la logica fisica de src/channel.py, src/bb84.py ni src/qec.py.

Ejemplos:
  python replication/replicate.py --perfil rapido --seed 2026
  python replication/replicate.py --perfil completo --seed 2026 \
      --figuras principales --alias-maquina win-local --zip
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import platform
import socket
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

TOOL_VERSION = "1.5.0"
PERFILES = {"rapido": 1000, "completo": 10000}


def _is_frozen():
    return bool(getattr(sys, "frozen", False))


def _bundle_root():
    if _is_frozen():
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


ROOT = _bundle_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
_REPLICATION_DIR = Path(__file__).resolve().parent
if str(_REPLICATION_DIR) not in sys.path:
    sys.path.insert(0, str(_REPLICATION_DIR))


def _utc_now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _find_data_file(name):
    candidates = []
    if _is_frozen():
        candidates.append(ROOT / "data" / name)
    candidates += [
        Path.cwd() / "data" / name,
        Path(__file__).resolve().parent.parent / "data" / name,
        ROOT / "data" / name,
    ]
    seen = set()
    for candidate in candidates:
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        if candidate.exists():
            return candidate
    return None


def _sanitize_alias(alias):
    clean = "".join(c if (c.isalnum() or c in "-_") else "_" for c in alias)
    return (clean or "equipo")[:28]


def _library_versions():
    versions = {"numpy": np.__version__}
    for mod_name in ("scipy", "pandas", "qutip", "matplotlib"):
        try:
            mod = __import__(mod_name)
            versions[mod_name] = getattr(mod, "__version__", "desconocida")
        except Exception as exc:  # pragma: no cover
            versions[mod_name] = f"no disponible ({exc})"
    return versions


def _write_json(path, data):
    Path(path).write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _zip_run_dir(run_dir):
    zip_path = run_dir.parent / f"{run_dir.name}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(run_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, file_path.relative_to(run_dir.parent))
    return zip_path


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Replica experimental del PIA QEC-BB84 (barrido + figuras + comparacion)."
    )
    parser.add_argument(
        "--perfil", choices=sorted(PERFILES.keys()), default="rapido",
        help="rapido: N=1000 (prueba de humo); completo: N=10000 (20-40 min)",
    )
    parser.add_argument(
        "--N", type=int, default=None,
        help="Bits logicos por celda (anula el valor del perfil; solo para pruebas)",
    )
    parser.add_argument("--seed", type=int, default=2026, help="Semilla RNG")
    parser.add_argument(
        "--figuras", choices=["principales", "completas", "ninguna"],
        default="principales", help="Conjunto de figuras a reproducir",
    )
    parser.add_argument(
        "--salida-dir", default="replication/results",
        help="Carpeta base de resultados (por defecto replication/results)",
    )
    parser.add_argument(
        "--run-id", default=None,
        help="Identificador de corrida (por defecto se genera con fecha UTC)",
    )
    parser.add_argument(
        "--alias-maquina", default=None,
        help="Alias corto de la maquina (por defecto hostname)",
    )
    parser.add_argument(
        "--referencia", default=None,
        help="CSV de referencia historica (por defecto data/final_results.csv)",
    )
    parser.add_argument(
        "--referencia-sembrada", default=None,
        help="CSV de referencia determinista (por defecto data/reference_seed2026_N10000.csv)",
    )
    parser.add_argument(
        "--figuras-referencia", default=None,
        help="Carpeta de figuras de referencia para comparar (por defecto figs/)",
    )
    parser.add_argument(
        "--trabajadores", type=int, default=0,
        help=("Procesos en paralelo (0 = automatico, hasta 8). El resultado "
              "no depende del numero de procesos."),
    )
    parser.add_argument(
        "--zip", action="store_true",
        help="Comprimir la carpeta de la corrida en <run_id>.zip",
    )
    parser.add_argument(
        "--version", action="version", version=f"qec-bb84-replica {TOOL_VERSION}"
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    N = int(args.N) if args.N is not None else PERFILES[args.perfil]
    seed = int(args.seed)
    alias = _sanitize_alias(args.alias_maquina or socket.gethostname())

    t_start = _utc_now()
    run_id = args.run_id or (
        f"{t_start.strftime('%Y%m%d-%H%M%S')}_{alias}_seed{seed}_N{N}"
    )
    out_base = Path(args.salida_dir).expanduser().resolve()
    run_dir = out_base / run_id
    if run_dir.exists():
        raise SystemExit(f"La carpeta de corrida ya existe: {run_dir}")
    run_dir.mkdir(parents=True)
    out_csv = run_dir / "resultados.csv"
    figures_dir = run_dir / "figuras"

    print("=" * 72)
    print("REPLICA EXPERIMENTAL PIA QEC-BB84")
    print("=" * 72)
    print(f"Run ID        : {run_id}")
    print(f"Inicio UTC    : {_iso(t_start)}")
    print(f"Perfil        : {args.perfil} (N={N} bits logicos por celda)")
    print(f"Semilla       : {seed}")
    print(f"Maquina       : {alias} ({platform.system()} {platform.release()} {platform.machine()})")
    print(f"Python        : {platform.python_version()}")
    print(f"Empaquetado   : {'si (ejecutable)' if _is_frozen() else 'no (Python)'}")
    print(f"Salida        : {run_dir}")
    print("=" * 72)

    try:
        from replication.sim_worker import run_cell
    except ImportError:
        from sim_worker import run_cell

    p_values = [0.00, 0.02, 0.04, 0.06, 0.08, 0.10,
                0.12, 0.14, 0.16, 0.18, 0.20,
                0.22, 0.24, 0.26, 0.28, 0.30]
    n_values = [1, 3, 5, 7]
    tasks = []
    cell_seeds = {}
    for pi, p in enumerate(p_values):
        for ni, n in enumerate(n_values):
            # Semilla determinista por celda a partir de (seed, indice p, indice n)
            cell_seed = int(
                np.random.SeedSequence([seed, pi, ni]).generate_state(1, dtype=np.uint32)[0]
            )
            cell_seeds[(p, n)] = cell_seed
            tasks.append((p, n, N, cell_seed))

    if args.trabajadores and args.trabajadores > 0:
        workers = args.trabajadores
    else:
        workers = min(os.cpu_count() or 1, 8)
    workers = max(1, min(workers, len(tasks)))
    print(f"Simulacion    : {len(p_values)}x{len(n_values)}={len(tasks)} celdas, "
          f"{workers} proceso(s) en paralelo")
    print(f"Semilla       : maestra={seed}; por celda=SeedSequence([seed, idx_p, idx_n])")
    print("-" * 72)

    t_sim_start = time.perf_counter()
    results_map = {}
    if workers == 1:
        for idx, task in enumerate(tasks, 1):
            p, n, res = run_cell(task)
            results_map[(p, n)] = res
            if idx % 8 == 0 or idx == len(tasks):
                print(f"  celdas completadas: {idx}/{len(tasks)}")
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            futures = [executor.submit(run_cell, task) for task in tasks]
            done = 0
            for fut in as_completed(futures):
                p, n, res = fut.result()
                results_map[(p, n)] = res
                done += 1
                if done % 8 == 0 or done == len(tasks):
                    print(f"  celdas completadas: {done}/{len(tasks)}")

    rows = []
    for p in p_values:
        for n in n_values:
            res = results_map[(p, n)]
            rows.append({
                "p": p,
                "n": n,
                "qber": res["qber"],
                "n_sifted": res["n_sifted"],
                "gross_rate": res["gross_rate"],
                "effective_rate": res["effective_rate"],
            })
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)

    t_sim_end = _utc_now()
    sim_seconds = time.perf_counter() - t_sim_start
    csv_sha = _sha256_file(out_csv)
    print("-" * 72)
    print(f"Barrido guardado en: {out_csv}")

    metadata = {
        "herramienta": "qec-bb84-replica",
        "version_herramienta": TOOL_VERSION,
        "run_id": run_id,
        "fecha_inicio_utc": _iso(t_start),
        "fecha_fin_simulacion_utc": _iso(t_sim_end),
        "duracion_simulacion_s": round(sim_seconds, 3),
        "perfil": args.perfil,
        "N": N,
        "seed": seed,
        "metodo_semilla": "SeedSequence([seed, idx_p, idx_n]) por celda",
        "trabajadores": workers,
        "figuras": args.figuras,
        "alias_maquina": alias,
        "hostname": socket.gethostname(),
        "sistema": platform.system(),
        "sistema_release": platform.release(),
        "sistema_version": platform.version(),
        "arquitectura": platform.machine(),
        "python": platform.python_version(),
        "ejecutable_empaquetado": _is_frozen(),
        "librerias": _library_versions(),
        "comando": sys.argv,
        "csv": "resultados.csv",
        "csv_sha256": csv_sha,
        "csv_filas": int(len(df)),
        "directorio_corrida": str(run_dir),
        "directorio_figuras": str(figures_dir) if args.figuras != "ninguna" else None,
    }
    metadata_path = run_dir / "metadatos.json"
    _write_json(metadata_path, metadata)

    # ------------------------------------------------------------------
    # Figuras reproducidas desde el CSV de la corrida
    # ------------------------------------------------------------------
    manifest = None
    t_fig_start = time.perf_counter()
    if args.figuras != "ninguna":
        try:
            from replication.reproduce_figures import generate_figures_for_run
        except ImportError:
            from reproduce_figures import generate_figures_for_run

        ref_figs = (
            Path(args.figuras_referencia).expanduser().resolve()
            if args.figuras_referencia
            else (ROOT / "figs")
        )
        if not ref_figs.exists():
            ref_figs = None
        manifest = generate_figures_for_run(
            csv_path=out_csv,
            figures_dir=figures_dir,
            manifest_dir=run_dir,
            figure_set=args.figuras,
            run_id=run_id,
            source_csv_sha256=csv_sha,
            reference_figs_dir=ref_figs,
        )
        metadata["figuras_manifiesto"] = "figuras_manifiesto.json"
        metadata["figuras_generadas"] = [e["archivo"] for e in manifest["figuras"]]
        print(f"Figuras generadas: {len(manifest['figuras'])} en {figures_dir}")
    metadata["duracion_figuras_s"] = round(time.perf_counter() - t_fig_start, 3)

    # ------------------------------------------------------------------
    # Comparaciones
    # ------------------------------------------------------------------
    try:
        from replication import compare_results as cmp
    except ImportError:
        import compare_results as cmp

    comparison = {
        "run_id": run_id,
        "fecha_comparacion_utc": _iso(_utc_now()),
        "estadistica_vs_historico": None,
        "exacta_vs_referencia_sembrada": None,
        "texto": "",
    }
    text_parts = []

    nuevo_df = cmp.load_results(out_csv)
    ref_path = (
        Path(args.referencia).expanduser().resolve()
        if args.referencia
        else _find_data_file("final_results.csv")
    )
    if ref_path and Path(ref_path).exists():
        ref_df = cmp.load_results(ref_path)
        stat = cmp.compare_statistical(
            nuevo_df, ref_df, N_new=N, N_ref=10000
        )
        stat["referencia"] = str(ref_path)
        stat["referencia_sha256"] = _sha256_file(ref_path)
        comparison["estadistica_vs_historico"] = stat
        text_parts.append(
            cmp.format_statistical_text(
                stat, nuevo="resultados.csv", referencia=str(ref_path)
            )
        )
    else:
        text_parts.append(
            "No se encontro la referencia historica data/final_results.csv; "
            "no se realizo la comparacion estadistica.\n"
        )

    seeded_path = (
        Path(args.referencia_sembrada).expanduser().resolve()
        if args.referencia_sembrada
        else _find_data_file("reference_seed2026_N10000.csv")
    )
    if seeded_path and Path(seeded_path).exists():
        seeded_df = cmp.load_results(seeded_path)
        if len(seeded_df) == len(nuevo_df) and N == 10000:
            exact = cmp.compare_exact(nuevo_df, seeded_df)
            exact["referencia"] = str(seeded_path)
            exact["referencia_sha256"] = _sha256_file(seeded_path)
            comparison["exacta_vs_referencia_sembrada"] = exact
            text_parts.append(
                "\n"
                + cmp.format_exact_text(
                    exact,
                    etiqueta=f"resultados.csv vs {seeded_path.name}",
                )
            )
        else:
            text_parts.append(
                f"\nLa referencia sembrada {seeded_path.name} corresponde a "
                f"N=10000 (seed 2026) y esta corrida usa N={N}; no se comparo "
                "exactamente (solo aplica la comparacion estadistica).\n"
            )
    else:
        text_parts.append(
            "\nNo existe data/reference_seed2026_N10000.csv; "
            "solo se aplico la comparacion estadistica contra el historico.\n"
        )

    comparison["texto"] = "".join(text_parts)
    _write_json(run_dir / "comparacion.json", comparison)
    (run_dir / "comparacion.txt").write_text(
        comparison["texto"], encoding="utf-8"
    )

    # ------------------------------------------------------------------
    # Cierre
    # ------------------------------------------------------------------
    t_end = _utc_now()
    metadata["fecha_fin_total_utc"] = _iso(t_end)
    metadata["duracion_total_s"] = round((t_end - t_start).total_seconds(), 3)
    metadata["comparacion"] = {
        "archivo": "comparacion.txt",
        "veredicto_estadistico": (
            comparison["estadistica_vs_historico"] or {}
        ).get("veredicto"),
        "max_abs_z_qber": (
            comparison["estadistica_vs_historico"] or {}
        ).get("max_abs_z_qber"),
        "identico_vs_referencia_sembrada": (
            comparison["exacta_vs_referencia_sembrada"] or {}
        ).get("identico"),
    }
    _write_json(metadata_path, metadata)

    print("=" * 72)
    print("CORRIDA FINALIZADA")
    print(f"Run ID      : {run_id}")
    print(f"Carpeta     : {run_dir}")
    if comparison["estadistica_vs_historico"]:
        st = comparison["estadistica_vs_historico"]
        print(
            f"Comparacion vs historico: {st['veredicto']} "
            f"(max |z|={st['max_abs_z_qber']:.3f}, "
            f"max |delta QBER|={st['max_abs_delta_qber']:.6f})"
        )
    if comparison["exacta_vs_referencia_sembrada"]:
        ex = comparison["exacta_vs_referencia_sembrada"]
        print(
            "Comparacion exacta vs referencia sembrada: "
            f"{'IDENTICO' if ex['identico'] else 'DIFERENTE'} "
            f"(discrepancias={ex['discrepancias']})"
        )
    if manifest is not None:
        print(f"Figuras     : {len(manifest['figuras'])} -> {figures_dir}")
        print(f"Manifiesto  : {run_dir / 'figuras_manifiesto.txt'}")
    print(f"Metadatos   : {metadata_path}")
    print(f"Comparacion : {run_dir / 'comparacion.txt'}")

    if args.zip:
        zip_path = _zip_run_dir(run_dir)
        metadata["zip"] = str(zip_path)
        _write_json(metadata_path, metadata)
        print(f"ZIP         : {zip_path}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())

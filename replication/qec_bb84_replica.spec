# -*- mode: python ; coding: utf-8 -*-
"""Especificacion PyInstaller del ejecutable de replica del PIA QEC-BB84."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

repo = Path(SPECPATH).parent

qutip_datas, qutip_binaries, qutip_hidden = collect_all("qutip")

datas = [
    (str(repo / "data" / "final_results.csv"), "data"),
    (str(repo / "figs"), "figs"),
]
seeded_ref = repo / "data" / "reference_seed2026_N10000.csv"
if seeded_ref.exists():
    datas.append((str(seeded_ref), "data"))
seeded_meta = repo / "data" / "reference_seed2026_N10000.json"
if seeded_meta.exists():
    datas.append((str(seeded_meta), "data"))

hiddenimports = [
    "src",
    "src.channel",
    "src.bb84",
    "src.qec",
    "src.simulation",
    "sim_worker",
    "reproduce_figures",
    "compare_results",
] + qutip_hidden

a = Analysis(
    [str(repo / "replication" / "replicate.py")],
    pathex=[str(repo), str(repo / "replication")],
    binaries=qutip_binaries,
    datas=datas + qutip_datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="qec-bb84-replica-win64",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

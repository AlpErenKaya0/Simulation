"""
Kayit yardimcilari: atomik Parquet/JSON yazimi ve kosu meta verisi.

Atomik yazim: once gecici dosyaya yazilir, sonra os.replace ile tasinir.
Yarida kesilen bir yazim hicbir zaman "tamamlanmis" dosya gibi gorunmez;
devam ettirme (resume) bu yuzden guvenlidir.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from typing import Dict, Iterable, List, Optional, Sequence

import pyarrow as pa
import pyarrow.parquet as pq

PARQUET_COMPRESSION = "zstd"


def ensure_dir(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def write_parquet(path: str, rows: Sequence[Dict], schema: Optional[pa.Schema] = None,
                  float32: bool = False) -> None:
    ensure_dir(os.path.dirname(path) or ".")
    table = pa.Table.from_pylist(list(rows), schema=schema)
    if float32:
        table = table.cast(pa.schema([
            pa.field(f.name, pa.float32()) if pa.types.is_float64(f.type) else f for f in table.schema
        ]))
    tmp = path + ".tmp"
    pq.write_table(table, tmp, compression=PARQUET_COMPRESSION)
    os.replace(tmp, path)


def read_parquet(path: str) -> List[Dict]:
    return pq.read_table(path).to_pylist()


def write_json(path: str, data) -> None:
    ensure_dir(os.path.dirname(path) or ".")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
    os.replace(tmp, path)


def read_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_text(path: str, text: str) -> None:
    ensure_dir(os.path.dirname(path) or ".")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(args: List[str], cwd: str) -> Optional[str]:
    try:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10, check=True
        ).stdout.rstrip("\n")
    except Exception:
        return None


def code_version(root: Optional[str] = None) -> Dict[str, object]:
    """Kosunun hangi kodla yapildigini kaydeder: commit + kirli dosyalar + ozet."""
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    commit = (_git(["rev-parse", "HEAD"], root) or "").strip() or None
    status = _git(["status", "--porcelain", "--", "*.py"], root) or ""
    dirty = [line[3:] for line in status.splitlines() if line.strip()]
    # Kirli kaynak dosyalarin icerik ozeti: commit + bu ozet = tam kod kimligi.
    h = hashlib.sha256()
    for rel in sorted(dirty):
        p = os.path.join(root, rel)
        if os.path.isfile(p):
            h.update(rel.encode())
            h.update(open(p, "rb").read())
    return {
        "git_commit": commit,
        "dirty_files": dirty,
        "dirty_sha256": h.hexdigest()[:16] if dirty else None,
    }


def environment_info() -> Dict[str, object]:
    import numpy
    import scipy
    import torch

    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "torch": torch.__version__,
        "pyarrow": pa.__version__,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

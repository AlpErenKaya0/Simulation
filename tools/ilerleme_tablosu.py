"""Egitimin su ana kadarki tum iterasyonlarini tek tabloda gosterir.

Kaynak: runs/<isim>/ilerleme.parquet (biten her iterasyonun kosul bazli satirlari).
--yarim verilirse suren iterasyonun o ana kadar biten kosullari da eklenir
(o satir eksik kosulla hesaplanir, "(yarim)" diye isaretlenir).

Kullanim:
    python tools/ilerleme_tablosu.py                  # runs/ana_s0
    python tools/ilerleme_tablosu.py --run runs/ana_s0 --yarim
Cikti ekrana basilir ve runs/<isim>/ilerleme_tablosu.md dosyasina yazilir.
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from experiments.conditions import ENV_LABELS, GROUND_LABELS, VISIT_LABELS  # noqa: E402
from experiments.storage import read_json, read_parquet  # noqa: E402
from experiments.training import RunPaths, TrainerConfig, aggregate_iteration  # noqa: E402

METRICS = (("success", "Başarı %"), ("disconnect", "Kopma %"), ("timeout", "Zaman aşımı %"),
           ("coverage", "Kapsama %"))


def pct(x: float) -> str:
    return "–" if x != x else f"{100 * x:.1f}"


def mean(rows, k):
    v = [r[k] for r in rows if r[k] == r[k]]
    return float(np.mean(v)) if v else float("nan")


def load_rows(run: str):
    p = os.path.join(run, "ilerleme.parquet")
    return read_parquet(p) if os.path.exists(p) else []


def build(run: str, yarim: bool = False, quiet: bool = False) -> str:
    """Tabloyu uretir, runs/<isim>/ilerleme_tablosu.md'ye yazar, metni dondurur."""
    class A:
        pass
    a = A()
    a.run, a.yarim = run, yarim
    paths = RunPaths(a.run)
    rows = load_rows(a.run)
    its = sorted({r["iteration"] for r in rows})
    partial = None
    if a.yarim:
        tcfg = TrainerConfig.from_dict(read_json(paths.config))
        t = (its[-1] + 1) if its else 0
        extra = aggregate_iteration(paths, tcfg, t)
        if extra:
            rows = rows + extra
            its.append(t)
            partial = t
    if not rows:
        if not quiet:
            print("Henuz biten iterasyon yok.")
        return ""
    n_total = max(sum(1 for r in rows if r["iteration"] == i) for i in its)

    out = [f"# {os.path.basename(a.run.rstrip('/'))}: iterasyon ilerlemesi", "",
           "Eğitim verisi (keşif açık, ε ile). Koşulların eşit ağırlıklı ortalaması; "
           "bütçe kesmeli bölümler oranlara girmez. Makale tablosu değildir (o: benchmark.py).", "",
           "## Genel", "",
           "| İterasyon | ε | Koşul | Bölüm | " + " | ".join(l for _, l in METRICS) + " | Ort. adım |",
           "|---|---|---|---|" + "---|" * len(METRICS) + "---|"]
    for i in its:
        sel = [r for r in rows if r["iteration"] == i]
        name = f"{i} (yarım)" if i == partial else str(i)
        out.append(f"| {name} | {sel[0]['epsilon']:.3f} | {len(sel)}/{n_total} | "
                   f"{int(sum(r['episodes'] for r in sel)):,} | "
                   + " | ".join(pct(mean(sel, k)) for k, _ in METRICS) + f" | {mean(sel, 'steps'):.0f} |")

    dims = (("env", "Ortam", ENV_LABELS), ("visit", "Ziyaret", VISIT_LABELS),
            ("ground", "Ground", GROUND_LABELS), ("thr", "Eşik", {}), ("uavs", "Drone", {}),
            ("goals", "Hedef", {}))
    for metric, mlabel in (("success", "Başarı %"), ("disconnect", "Kopma %")):
        for key, label, names in dims:
            vals = sorted({r[key] for r in rows}, key=lambda v: (str(type(v)), v))
            out += ["", f"## {mlabel}: {label} × iterasyon", "",
                    f"| {label} | " + " | ".join(f"it {i}" + ("*" if i == partial else "") for i in its) + " |",
                    "|---|" + "---|" * len(its)]
            for v in vals:
                cells = [pct(mean([r for r in rows if r["iteration"] == i and r[key] == v], metric)) for i in its]
                out.append(f"| {names.get(v, v)} | " + " | ".join(cells) + " |")
    if partial is not None:
        out += ["", f"\\* İterasyon {partial} sürüyor; yalnızca biten koşullar (büyük görevler önce koşar, oranlar kayabilir)."]

    text = "\n".join(out) + "\n"
    dst = os.path.join(a.run, "ilerleme_tablosu.md")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(text)
    if not quiet:
        print(text)
        print(f"Yazildi: {dst}")
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="runs/ana_s0")
    ap.add_argument("--yarim", action="store_true", help="suren iterasyonu da ekle")
    a = ap.parse_args()
    build(a.run, a.yarim)


if __name__ == "__main__":
    main()

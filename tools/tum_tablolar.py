"""TUM tablolari tek komutla uretir. Gunler/haftalar sonra da calisir: yalnizca diskteki
kayitlardan okur, hicbir seyi yeniden hesaplamaz (benchmark'i istemedikce).

Ne yapar:
  1) runs/ altindaki her egitim kosusu (ana_s0, ana_s1, ...) icin egitim ilerleme tablosu
     -> runs/<isim>/ilerleme_tablosu.md
  2) Tohumlar arasi egitim ozeti (iterasyon x tohum, ortalama ± std)
  3) Benchmark (makale) sonuclari: sonuclar/<klasor>/benchmark.json olan her klasor icin
     tablolar yeniden uretilir -> sonuclar/<klasor>/tablolar/ (genel.md, matrisler.md, csv'ler)
  4) Hepsinin dizini ve durum ozeti -> sonuclar/RAPOR.md

--benchmark verilirse, once FINAL testi kosar (tum tohumlarin son modeli + Greedy,
kaldigi yerden devam eder), sonra tablolari uretir.

Kullanim:
    python tools/tum_tablolar.py                       # yalnizca tablolar (dakikalar)
    python tools/tum_tablolar.py --benchmark           # once final test (uzun), sonra tablolar
    python tools/tum_tablolar.py --benchmark --episodes 50 --workers 8
"""
from __future__ import annotations

import argparse
import glob
import os
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)

from experiments.storage import read_json  # noqa: E402
from ilerleme_tablosu import build as build_progress, load_rows, pct  # noqa: E402


def runs_found(prefix: str):
    out = []
    for d in sorted(glob.glob(os.path.join("runs", f"{prefix}*"))):
        if os.path.exists(os.path.join(d, "config.json")) and os.path.exists(os.path.join(d, "state.json")):
            out.append(d)
    return out


def run_status(run: str):
    cfg = read_json(os.path.join(run, "config.json"), {})
    st = read_json(os.path.join(run, "state.json"), {})
    return int(st.get("completed_iterations", 0)), int(cfg.get("iterations_total", 0)), cfg.get("seed")


def bench_progress(out: str) -> str:
    """Kayitli bolum / beklenen bolum (benchmark.json'daki izgara x algoritma x bolum)."""
    meta = read_json(os.path.join(out, "benchmark.json"), {})
    done = 0
    for p in glob.glob(os.path.join(out, "**", "ep_*.parquet"), recursive=True):
        a, b = os.path.basename(p)[3:-8].split("-")
        done += int(b) - int(a)
    try:
        from experiments.conditions import all_conditions
        g = meta["grid"]
        n_cond = len(all_conditions(g["envs"], g["thresholds"], g["uavs"], g["goals"],
                                    g.get("visits"), g.get("grounds")))
        expected = n_cond * len(meta["algorithms"]) * int(meta["episodes"])
        return f"{done:,}/{expected:,} bölüm (%{100 * done / max(expected, 1):.1f})"
    except Exception:
        return f"{done:,} bölüm"


def seeds_table(runs):
    """Iterasyon x tohum: kosullarin esit agirlikli ortalamasi; tohumlar arasi ort. ± std."""
    per = {}
    for r in runs:
        rows = load_rows(r)
        for i in sorted({x["iteration"] for x in rows}):
            sel = [x for x in rows if x["iteration"] == i]
            per.setdefault(i, {})[os.path.basename(r)] = {
                k: float(np.nanmean([x[k] for x in sel])) for k in ("success", "disconnect", "timeout", "coverage")}
    if not per:
        return ""
    names = [os.path.basename(r) for r in runs]
    lines = ["## Tohumlar arası eğitim özeti (başarı %)", "",
             "| İterasyon | " + " | ".join(names) + " | Ort. | Std |", "|---|" + "---|" * (len(names) + 2)]
    for i in sorted(per):
        vals = [per[i].get(n, {}).get("success", float("nan")) for n in names]
        ok = [v for v in vals if v == v]
        m = float(np.mean(ok)) if ok else float("nan")
        sd = float(np.std(ok, ddof=1)) if len(ok) > 1 else float("nan")
        lines.append(f"| {i} | " + " | ".join(pct(v) for v in vals) + f" | {pct(m)} | {pct(sd)} |")
    lines += ["", "## Tohumlar arası eğitim özeti (ortalama, tüm metrikler)", "",
              "| İterasyon | Tohum sayısı | Başarı % | Kopma % | Zaman aşımı % | Kapsama % |", "|---|---|---|---|---|---|"]
    for i in sorted(per):
        v = list(per[i].values())
        lines.append(f"| {i} | {len(v)} | " + " | ".join(pct(float(np.mean([x[k] for x in v])))
                                                     for k in ("success", "disconnect", "timeout", "coverage")) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="ana_s", help="egitim kosusu adi oneki (runs/<onek>*)")
    ap.add_argument("--benchmark", action="store_true", help="once final testi kos (uzun surer)")
    ap.add_argument("--episodes", type=int, default=50, help="final test: kosul ve algoritma basina bolum")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out", default="sonuclar/final", help="final test klasoru")
    a = ap.parse_args()

    runs = runs_found(a.prefix)
    if not runs:
        sys.exit(f"runs/{a.prefix}* altinda egitim kosusu yok.")
    status = {r: run_status(r) for r in runs}

    if a.benchmark:
        unfinished = [r for r, (d, tot, _) in status.items() if d < tot]
        if unfinished:
            print("UYARI: egitimi bitmemis kosular var; final test onlarin SON KAYITLI modelini kullanir:")
            for r in unfinished:
                print(f"   {r}: {status[r][0]}/{status[r][1]} iterasyon")
        cmd = [sys.executable, "benchmark.py", "--run", *runs, "--episodes", str(a.episodes), "--out", a.out]
        if a.workers:
            cmd += ["--workers", str(a.workers)]
        print("Final test:", " ".join(cmd), flush=True)
        rc = subprocess.call(cmd)
        if rc != 0:
            sys.exit(f"benchmark.py hata ile bitti (kod {rc}); ayni komutla kaldigi yerden devam eder.")

    # 1) egitim ilerleme tablolari
    print("Egitim tablolari...", flush=True)
    for r in runs:
        build_progress(r, yarim=False, quiet=True)

    # 3) benchmark tablolari (her sonuc klasoru)
    from tablolar import build_tables

    bench = []
    for meta in sorted(glob.glob(os.path.join("sonuclar", "*", "benchmark.json"))):
        out = os.path.dirname(meta)
        print(f"Benchmark tablolari: {out}", flush=True)
        try:
            build_tables(out)
        except SystemExit as e:          # dogrulama basarisizsa tablolar.py durur
            print(f"   ATLANDI: {e}")
        bench.append((out, bench_progress(out), os.path.exists(os.path.join(out, "tablolar", "genel.md"))))

    # 4) rapor
    md = [f"# Tüm sonuçlar ({time.strftime('%Y-%m-%d %H:%M')})", "",
          "## Eğitim koşuları", "", "| Koşu | Tohum | Biten iterasyon | Tablo |", "|---|---|---|---|"]
    for r in runs:
        d, tot, seed = status[r]
        md.append(f"| {os.path.basename(r)} | {seed} | {d}/{tot} | [{r}/ilerleme_tablosu.md](../{r}/ilerleme_tablosu.md) |")
    md += ["", "Eğitim tabloları keşif açıkken (ε) toplanan veridir; makale başarı tablosu değildir.", ""]
    st = seeds_table(runs)
    if st:
        md += [st, ""]
    md += ["## Test (benchmark) sonuçları — makale tabloları", ""]
    if bench:
        md += ["| Klasör | İlerleme | Tablolar |", "|---|---|---|"]
        for out, n, ok in bench:
            rel = os.path.relpath(out, "sonuclar")
            link = f"[{rel}/tablolar/genel.md]({rel}/tablolar/genel.md)" if ok else "test bitmedi (yarım testten tablo üretilmez: DQN ve Greedy aynı dünyalarda olmalı)"
            md.append(f"| {out} | {n} | {link} |")
    else:
        md.append("Henüz benchmark yok. Final test için: `python tools/tum_tablolar.py --benchmark`")
    os.makedirs("sonuclar", exist_ok=True)
    with open(os.path.join("sonuclar", "RAPOR.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    print("\nYazildi: sonuclar/RAPOR.md")


if __name__ == "__main__":
    main()

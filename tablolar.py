"""
Benchmark sonuclarindan tablolar (karar D15).

    python tablolar.py results/bench_ana

Uretilenler:
  <out>/<ortam>/esik_<T>/drone_<N>/hedef_<M>/tablo.md   kosulun kendi tablosu
                                                       (algoritmalar + eslestirilmis testler)
  <out>/tablolar/genel.md        protokol, dogrulama, ortam/esik/drone/hedef kirilimlari
  <out>/tablolar/genel.tex       ayni ozet tablolar (LaTeX, booktabs)
  <out>/tablolar/matrisler.md    her ortam x esik icin drone x hedef matrisleri
                                 (basari ve kapsama, algoritma basina)
  <out>/tablolar/ozet.csv        her (kosul, algoritma) icin tum metrikler + GA
  <out>/tablolar/testler.csv     eslestirilmis testler (McNemar, Wilcoxon, Holm)
"""

from __future__ import annotations

import csv
import glob
import math
import os
import sys
from collections import defaultdict
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from experiments.conditions import ENV_LABELS, ENVS, Condition
from experiments.stats import holm, mcnemar, mean_ci, wilcoxon_rb, wilson
from experiments.storage import ensure_dir, read_json, write_text

ALGO_LABELS = {"dqn": "DQN (global)", "greedy_distance": "Greedy", "connectivity_current": "Bağlantı-korumalı†"}
ALGO_ORDER = ("dqn", "greedy_distance", "connectivity_current")
COLS = ("episode", "world_hash", "layout_hash", "success", "disconnect", "timeout", "coverage", "steps",
        "visited", "path_total", "reward_total", "r_visit", "r_success", "r_disconnect", "r_step",
        "r_switch", "penalty_total", "decision_changes", "wall_hits", "zone_steps", "uav_steps",
        "risk_steps", "max_link", "ms_per_step")


def _algo_sort(algos) -> List[str]:
    return [a for a in ALGO_ORDER if a in algos] + sorted(a for a in algos if a not in ALGO_ORDER)


def load(out: str) -> Dict[Tuple[str, str], Dict[str, np.ndarray]]:
    """(kosul anahtari, algoritma) -> {sutun: dizi}, bolum numarasina gore sirali."""
    parts = defaultdict(list)
    for p in glob.glob(os.path.join(out, "*", "esik_*", "drone_*", "hedef_*", "*", "ep_*.parquet")):
        rel = os.path.relpath(p, out).split(os.sep)
        env, thr, u, g, algo = rel[0], int(rel[1][5:]), int(rel[2][6:]), int(rel[3][6:]), rel[4]
        parts[(Condition(env, thr, u, g).key, algo)].append(pq.read_table(p, columns=list(COLS)))
    data = {}
    for key, tables in parts.items():
        t = pa.concat_tables(tables).to_pydict()
        order = np.argsort(t["episode"])
        data[key] = {c: np.asarray(t[c])[order] for c in COLS}
    return data


def summarize(d: Dict[str, np.ndarray]) -> Dict[str, float]:
    n = len(d["episode"])
    s: Dict[str, float] = {"n": n}
    for k in ("success", "disconnect", "timeout"):
        c = float(d[k].sum())
        s[k] = c / n if n else float("nan")
        s[k + "_lo"], s[k + "_hi"] = wilson(c, n)
    succ = d["success"] == 1
    steps = d["steps"].astype(float)
    derived = {
        "coverage": d["coverage"],
        "steps_succ": np.where(succ, steps, np.nan),
        "throughput": 100.0 * d["visited"] / np.maximum(steps, 1),
        "path_per_goal": np.where(d["visited"] > 0, d["path_total"] / np.maximum(d["visited"], 1), np.nan),
        "reward_total": d["reward_total"],
        "reward_per_step": d["reward_total"] / np.maximum(steps, 1),
        "penalty_per_step": d["penalty_total"] / np.maximum(steps, 1),
        "r_visit": d["r_visit"], "r_success": d["r_success"], "r_disconnect": d["r_disconnect"],
        "r_step": d["r_step"], "r_switch": d["r_switch"],
        "changes_per_100": 100.0 * d["decision_changes"] / np.maximum(steps, 1),
        "wall_hits": d["wall_hits"],
        "zone_exposure": d["zone_steps"] / np.maximum(d["uav_steps"], 1),
        "risk_ratio": d["risk_steps"] / np.maximum(steps, 1),
        "ms_per_step": d["ms_per_step"],
    }
    for k, x in derived.items():
        m, sd, lo, hi = mean_ci(np.asarray(x, float))
        s[k], s[k + "_sd"], s[k + "_lo"], s[k + "_hi"] = m, sd, lo, hi
    return s


def verify(data) -> Tuple[bool, str]:
    """Ayni bolumde tum hucreler ayni dunyayi; ayni esikte ayni yerlesimi kullandi mi?"""
    world = defaultdict(set)
    layout = defaultdict(set)
    for (key, _), d in data.items():
        thr = Condition.from_key(key).thr
        for e, w, l in zip(d["episode"], d["world_hash"], d["layout_hash"]):
            world[int(e)].add(w)
            layout[(thr, int(e))].add(l)
    bad_w = [e for e, h in world.items() if len(h) != 1]
    bad_l = [k for k, h in layout.items() if len(h) != 1]
    eps = {frozenset(map(int, d["episode"])) for d in data.values()}
    ok = not bad_w and not bad_l and len(eps) == 1
    msg = (f"{len(world)} dünya × {len(data)} hücre: "
           + ("**tüm hücreler aynı dünyaları, aynı eşikte aynı yerleşimleri kullandı ✓**" if ok else
              f"**UYUMSUZLUK ✗** dünya {bad_w[:5]}, yerleşim {bad_l[:5]}, bölüm kümeleri {len(eps)}"))
    return ok, msg


def paired(data, ref: str) -> List[Dict]:
    rows = []
    by_cond = defaultdict(dict)
    for (key, algo), d in data.items():
        by_cond[key][algo] = d
    for key in sorted(by_cond, key=lambda k: Condition.from_key(k)):
        algos = by_cond[key]
        if ref not in algos:
            continue
        a = algos[ref]
        for other in _algo_sort(algos):
            if other == ref:
                continue
            b = algos[other]
            common = np.intersect1d(a["episode"], b["episode"])
            ia = np.searchsorted(a["episode"], common)
            ib = np.searchsorted(b["episode"], common)
            mc = mcnemar(a["success"][ia], b["success"][ib])
            cv = wilcoxon_rb(a["coverage"][ia], b["coverage"][ib])
            rw = wilcoxon_rb(a["reward_total"][ia], b["reward_total"][ib])
            c = Condition.from_key(key)
            rows.append({
                "env": c.env, "thr": c.thr, "uavs": c.uavs, "goals": c.goals, "a": ref, "b": other,
                "n": len(common), "succ_a": float(a["success"][ia].mean()), "succ_b": float(b["success"][ib].mean()),
                "d_success": float(a["success"][ia].mean() - b["success"][ib].mean()),
                "a_only": mc["a_only"], "b_only": mc["b_only"], "p_success": mc["p"],
                "d_coverage": cv["mean_diff"], "p_coverage": cv["p"], "rbc_coverage": cv["rbc"],
                "d_reward": rw["mean_diff"], "p_reward": rw["p"], "rbc_reward": rw["rbc"],
            })
    for k in ("p_success", "p_coverage", "p_reward"):
        for r, v in zip(rows, holm([r[k] for r in rows])):
            r[k + "_holm"] = v
    return rows


# ---------------------------------------------------------------------- #
def _f(v, nd=1, scale=1.0) -> str:
    return "–" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{scale * v:.{nd}f}"


def _ci(s, k) -> str:
    return "–" if math.isnan(s[k]) else f"{100 * s[k]:.1f} [{100 * s[k + '_lo']:.1f}, {100 * s[k + '_hi']:.1f}]"


def _p(v) -> str:
    return "–" if v is None or math.isnan(v) else ("<0.001" if v < 1e-3 else f"{v:.3f}")


def _md(header: Sequence[str], rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    return "\n".join(out + ["| " + " | ".join(r) + " |" for r in rows])


def _tex(caption: str, header: Sequence[str], rows: List[List[str]]) -> str:
    esc = lambda x: (str(x).replace("%", "\\%").replace("_", "\\_").replace("†", "$^\\dagger$")
                     .replace("–", "--").replace("×", "$\\times$").replace("±", "$\\pm$"))
    spec = "l" + "r" * (len(header) - 1)
    lines = ["\\begin{table}[t]", "\\centering", "\\scriptsize", f"\\caption{{{esc(caption)}}}",
             f"\\begin{{tabular}}{{{spec}}}", "\\toprule", " & ".join(map(esc, header)) + " \\\\", "\\midrule"]
    lines += [" & ".join(map(esc, r)) + " \\\\" for r in rows]
    return "\n".join(lines + ["\\bottomrule", "\\end{tabular}", "\\end{table}", ""])


CELL_COLS = [
    ("N", lambda s: f"{int(s['n'])}"),
    ("Başarı % [95% GA]", lambda s: _ci(s, "success")),
    ("Kopma %", lambda s: _f(s["disconnect"], 1, 100)),
    ("Zaman aşımı %", lambda s: _f(s["timeout"], 1, 100)),
    ("Kapsama %", lambda s: _f(s["coverage"], 1, 100)),
    ("Tamamlama (adım)", lambda s: "–" if math.isnan(s["steps_succ"]) else f"{s['steps_succ']:.0f} ± {s['steps_succ_sd']:.0f}"),
    ("Hedef/100 adım", lambda s: _f(s["throughput"], 2)),
    ("Yol/hedef (px)", lambda s: _f(s["path_per_goal"], 0)),
    ("Ödül", lambda s: _f(s["reward_total"], 2)),
    ("+Ziyaret", lambda s: _f(s["r_visit"], 2)),
    ("+Başarı", lambda s: _f(s["r_success"], 2)),
    ("−Kopma", lambda s: _f(s["r_disconnect"], 2)),
    ("−Adım", lambda s: _f(s["r_step"], 2)),
    ("−Değişim", lambda s: _f(s["r_switch"], 2)),
    ("Değişim/100 adım", lambda s: _f(s["changes_per_100"], 1)),
    ("Duvar teması", lambda s: _f(s["wall_hits"], 1)),
    ("Rüzgâr maruz. %", lambda s: _f(s["zone_exposure"], 1, 100)),
    ("Riskli adım %", lambda s: _f(s["risk_ratio"], 1, 100)),
]
OVER = (("success", "Başarı %", 100), ("disconnect", "Kopma %", 100), ("timeout", "Zaman aşımı %", 100),
        ("coverage", "Kapsama %", 100), ("throughput", "Hedef/100 adım", 1), ("reward_total", "Ödül", 1))


def build_tables(out: str) -> None:
    data = load(out)
    if not data:
        print("Sonuc yok.")
        return
    meta = read_json(os.path.join(out, "benchmark.json"), {})
    summ = {k: summarize(d) for k, d in data.items()}
    ok, vmsg = verify(data)
    algos = _algo_sort({a for _, a in data})
    ref = "dqn" if "dqn" in algos else algos[0]
    tests = paired(data, ref)
    tdir = ensure_dir(os.path.join(out, "tablolar"))
    conds = sorted({Condition.from_key(k) for k, _ in data})
    ns = sorted({int(s["n"]) for s in summ.values()})

    # --- ozet.csv / testler.csv
    keys = sorted({k for s in summ.values() for k in s})
    with open(os.path.join(tdir, "ozet.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["env", "thr", "uavs", "goals", "algo"] + keys)
        for (key, algo) in sorted(summ, key=lambda x: (Condition.from_key(x[0]), x[1])):
            c = Condition.from_key(key)
            w.writerow([c.env, c.thr, c.uavs, c.goals, algo] + [summ[(key, algo)][k] for k in keys])
    if tests:
        with open(os.path.join(tdir, "testler.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(tests[0]))
            w.writeheader()
            w.writerows(tests)

    # --- kosul klasorlerinde kendi tablosu
    tests_by = defaultdict(list)
    for t in tests:
        tests_by[Condition(t["env"], t["thr"], t["uavs"], t["goals"]).key].append(t)
    for c in conds:
        rows = [[ALGO_LABELS.get(a, a)] + [fn(summ[(c.key, a)]) for _, fn in CELL_COLS]
                for a in algos if (c.key, a) in summ]
        txt = [f"# {c.label}", "", _md(["Algoritma"] + [h for h, _ in CELL_COLS], rows), ""]
        if tests_by[c.key]:
            txt += ["## Eşleştirilmiş karşılaştırma (aynı dünyalar)", "",
                    _md(["Karşılaştırma", "N", "ΔBaşarı (pp)", "p (Holm)", "ΔKapsama (pp)", "p (Holm)", "ΔÖdül", "p (Holm)"],
                        [[f"{ALGO_LABELS.get(t['a'], t['a'])} − {ALGO_LABELS.get(t['b'], t['b'])}", str(t["n"]),
                          f"{100 * t['d_success']:+.1f}", _p(t["p_success_holm"]),
                          f"{100 * t['d_coverage']:+.1f}", _p(t["p_coverage_holm"]),
                          f"{t['d_reward']:+.2f}", _p(t["p_reward_holm"])] for t in tests_by[c.key]]), ""]
        write_text(os.path.join(out, c.folder, "tablo.md"), "\n".join(txt))

    # --- genel.md / genel.tex
    def marginal(attr: str, values, label_fn) -> Tuple[List[str], List[List[str]]]:
        header = [label_fn("başlık"), "Algoritma"] + [h for _, h, _ in OVER]
        rows = []
        for v in values:
            for a in algos:
                sel = [summ[(c.key, a)] for c in conds if getattr(c, attr) == v and (c.key, a) in summ]
                if not sel:
                    continue
                rows.append([label_fn(v), ALGO_LABELS.get(a, a)] +
                            [_f(float(np.nanmean([s[k] for s in sel])), 1 if sc == 100 else 2, sc) for k, _, sc in OVER])
        return header, rows

    sections = [
        ("Ortama göre", "env", [e for e in ENVS if any(c.env == e for c in conds)],
         lambda v: "Ortam" if v == "başlık" else ENV_LABELS[v]),
        ("Eşiğe göre", "thr", sorted({c.thr for c in conds}), lambda v: "Eşik" if v == "başlık" else str(v)),
        ("Drone sayısına göre", "uavs", sorted({c.uavs for c in conds}), lambda v: "Drone" if v == "başlık" else str(v)),
        ("Hedef sayısına göre", "goals", sorted({c.goals for c in conds}), lambda v: "Hedef" if v == "başlık" else str(v)),
    ]
    n_txt = str(ns[0]) if len(ns) == 1 else f"{ns[0]}–{ns[-1]}"
    proto = [
        "# Benchmark — birleşik tablolar", "",
        "## Protokol", "",
        f"- Koşul: {len(conds)} · algoritma: {', '.join(ALGO_LABELS.get(a, a) for a in algos)} · koşul ve algoritma başına N = {n_txt} bölüm.",
        "- Dünyalar \"bench\" bölümünden (eğitimde hiç kullanılmadı); tüm koşul ve algoritmalarda aynı. "
        "Her koşul dünyanın ön ekini kullanır (3 drone = ilk 3 drone, 10 hedef = ilk 10 hedef).",
        f"- Doğrulama (SHA-256 parmak izleri): {vmsg}",
        f"- Model: {meta.get('model_path', '–')} · iterasyon {meta.get('model_iteration', '–')} · "
        f"sha256 {str(meta.get('model_sha256', '–'))[:16]} · kod {str((meta.get('code') or {}).get('git_commit', '–'))[:10]}"
        + (" (kirli dosyalar: " + ", ".join((meta.get('code') or {}).get('dirty_files', [])) + ")" if (meta.get('code') or {}).get('dirty_files') else ""),
        f"- Adım sınırı {meta.get('max_steps', '–')}, hız 5 px/adım. DQN ε = 0; tabanlar deterministik.",
        "- İstatistik: oranlar için %95 Wilson GA; eşleştirilmiş testler aynı dünyalar üzerinde "
        "(başarı: McNemar kesin; kapsama ve ödül: Wilcoxon işaretli sıra); p-değerleri Holm–Bonferroni ile düzeltildi.",
        "- † Bağlantı-korumalı algoritma her harekette merkezi bir bağlantı kontrolüyle ağı koparacak hareketi engeller (kalkan); DQN'de kalkan yoktur.",
        "- Kırılım tablolarında değerler, o gruptaki koşulların eşit ağırlıklı ortalamasıdır.",
        "",
    ]
    md = list(proto)
    tex = ["% tablolar.py tarafindan uretildi (booktabs)", ""]
    for title, attr, vals, fn in sections:
        h, r = marginal(attr, vals, fn)
        md += [f"## {title}", "", _md(h, r), ""]
        tex.append(_tex(f"{title} (koşulların eşit ağırlıklı ortalaması, N={n_txt})", h, r))
    if tests:
        md += ["## Eşleştirilmiş testlerin özeti (Holm sonrası p < 0.05)", ""]
        hdr = ["Ortam", "Karşılaştırma", "Başarı: daha iyi / daha kötü / fark yok", "Kapsama: daha iyi / daha kötü / fark yok"]
        rows = []
        for e in [e for e in ENVS if any(t["env"] == e for t in tests)] + ["(tümü)"]:
            for b in algos:
                sel = [t for t in tests if t["b"] == b and (e == "(tümü)" or t["env"] == e)]
                if not sel:
                    continue
                def cnt(dk, pk):
                    w = sum(1 for t in sel if t[pk] < 0.05 and t[dk] > 0)
                    l = sum(1 for t in sel if t[pk] < 0.05 and t[dk] < 0)
                    return f"{w} / {l} / {len(sel) - w - l}"
                rows.append([ENV_LABELS.get(e, e), f"{ALGO_LABELS.get(ref, ref)} − {ALGO_LABELS.get(b, b)}",
                             cnt("d_success", "p_success_holm"), cnt("d_coverage", "p_coverage_holm")])
        md += [_md(hdr, rows), ""]
    write_text(os.path.join(tdir, "genel.md"), "\n".join(md))
    write_text(os.path.join(tdir, "genel.tex"), "\n".join(tex))

    # --- matrisler.md
    uv = sorted({c.uavs for c in conds})
    gv = sorted({c.goals for c in conds})
    mm = ["# Drone × hedef matrisleri", "",
          "Her hücre o koşulun değeridir (N bölüm). Satır: drone sayısı, sütun: hedef sayısı.", ""]
    for metric, mlabel in (("success", "Başarı %"), ("coverage", "Kapsama %"), ("disconnect", "Kopma %")):
        mm += [f"## {mlabel}", ""]
        for e in [e for e in ENVS if any(c.env == e for c in conds)]:
            for thr in sorted({c.thr for c in conds if c.env == e}):
                mm += [f"### {ENV_LABELS[e]}, eşik {thr}", ""]
                for a in algos:
                    rows = []
                    for u in uv:
                        r = [str(u)]
                        for g in gv:
                            s = summ.get((Condition(e, thr, u, g).key, a))
                            r.append("–" if s is None else _f(s[metric], 1, 100))
                        rows.append(r)
                    mm += [f"**{ALGO_LABELS.get(a, a)}**", "", _md(["Drone \\ Hedef"] + [str(g) for g in gv], rows), ""]
    write_text(os.path.join(tdir, "matrisler.md"), "\n".join(mm))
    print(f"Dogrulama: {'GECTI' if ok else 'BASARISIZ'}. Tablolar: {tdir}/ (genel.md, matrisler.md, ozet.csv, testler.csv) "
          f"ve her kosul klasorunde tablo.md")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("kullanim: python tablolar.py <benchmark cikti klasoru>")
    build_tables(sys.argv[1])

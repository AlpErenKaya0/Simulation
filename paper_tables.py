#!/usr/bin/env python3
"""Benchmark ciktisindan (episodes.csv.gz) makaleye girecek kompakt tablolari uretir.

benchmark.py 192 hucrenin hepsini ayri ayri raporlar (tables.md). Bu betik ayni
ham veriden makale icin 6 tablo cikarir:

  T1  Ana sonuc: %100 tamamlama orani, hedef sayisina gore (drone sayilari uzerinden)
  T2  10 hedefte basarisizlik nedenleri (kopma / zaman asimi) ve kapsama
  T3  Eslestirilmis verimlilik: DQN ve Baglanti-korumali'nin IKISININ DE basardigi dunyalar
  T4  Ceza ve odul ayrisimi (adim basina ceza = toplam ceza / toplam adim)
  T5  Olceklenebilirlik: drone sayisina gore basari (10 hedef)
  T6  Ablasyon: ortama ozel ince ayar vs temel model

Istatistik birimi DUNYADIR. Ayni dunya 4 drone konfigurasyonunda tekrar kullanildigi
icin bu 4 bolum bagimsiz degildir; bu yuzden once her dunya icin drone konfigurasyonlari
uzerinden ortalama alinir, sonra 1000 bagimsiz dunya uzerinden ortalama ve %95 t-GA
hesaplanir. Tek hucreli tablolarda (T5) N=1000 bagimsiz bolum icin Wilson GA kullanilir.

Kullanim:  .venv/bin/python paper_tables.py [--out results/benchmark]
Cikti:     <out>/paper/tablolar.md  ve  <out>/paper/tablolar.tex
"""
from __future__ import annotations

import argparse
import csv
import gzip
import math
import os
from collections import defaultdict

import numpy as np
from scipy import stats

ENVS = ["serbest", "duvar", "ruzgar", "duvar_ruzgar"]
ENV_LABELS = {"serbest": "Serbest", "duvar": "Duvarlı", "ruzgar": "Rüzgârlı", "duvar_ruzgar": "Duvar+Rüzgâr"}
ALGOS = ["dqn", "dqn_base", "greedy_distance", "connectivity_current"]
ALGO_LABELS = {
    "dqn": "DQN (ortama özel)",
    "dqn_base": "DQN (temel model)",
    "greedy_distance": "Greedy",
    "connectivity_current": "Bağlantı-korumalı†",
}
NUM = ["success", "disconnect", "timeout", "coverage", "steps", "path_total", "visited",
       "reward_total", "r_step", "r_disconnect", "penalty_total", "risk_steps", "uav_steps"]


# --------------------------------------------------------------------------- veri
def load(out_dir: str):
    """(env, algo, uavs, goals) -> {metrik: np.array[episode]} ; episode sirasi ortak."""
    raw = defaultdict(list)
    with gzip.open(os.path.join(out_dir, "episodes.csv.gz"), "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("ground", "off") != "off":
                continue
            raw[(r["env"], r["algo"], int(r["uavs"]), int(r["goals"]))].append(r)
    data = {}
    for key, rows in raw.items():
        rows.sort(key=lambda r: int(r["episode"]))
        d = {"episode": np.array([int(r["episode"]) for r in rows])}
        for m in NUM:
            d[m] = np.array([float(r[m]) if r[m] not in ("", None) else np.nan for r in rows])
        data[key] = d
    uavs = sorted({k[2] for k in data})
    goals = sorted({k[3] for k in data})
    eps = next(iter(data.values()))["episode"]
    for k, d in data.items():
        if not np.array_equal(d["episode"], eps):
            raise SystemExit(f"{k}: bolum listesi digerleriyle ayni degil (eksik kosu?)")
    return data, uavs, goals, len(eps)


def world_mean(data, env, algo, goals, uavs, metric):
    """Her dunya icin drone konfigurasyonlari uzerinden ortalama -> np.array[N_dunya]."""
    return np.mean(np.vstack([data[(env, algo, u, goals)][metric] for u in uavs]), axis=0)


def t_ci(x):
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 2:
        return float(np.mean(x)) if n else float("nan"), float("nan"), n
    h = stats.t.ppf(0.975, n - 1) * np.std(x, ddof=1) / math.sqrt(n)
    return float(np.mean(x)), float(h), n


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    out = np.empty_like(p)
    run = 0.0
    for i, j in enumerate(order):
        run = max(run, min(1.0, (len(p) - i) * p[j]))
        out[j] = run
    return out


# --------------------------------------------------------------------------- bicim
def pm(m, h, nd=1, scale=100.0, sign=False):
    if math.isnan(m):
        return "–"
    v = f"{m * scale:+.{nd}f}" if sign else f"{m * scale:.{nd}f}"
    if math.isnan(h) or h == 0:
        return v
    return f"{v} ± {h * scale:.{nd}f}"


def fp(p):
    if math.isnan(p):
        return "–"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def algos_for(env):
    # Serbest ortamda "ortama ozel" model temel modelin kendisidir; tekrar yazilmaz.
    return [a for a in ALGOS if not (env == "serbest" and a == "dqn_base")]


class Doc:
    def __init__(self):
        self.md, self.tex = [], []

    def table(self, num, title, header, rows, note, group_col=True):
        self.md.append(f"## Tablo {num}. {title}\n")
        self.md.append("| " + " | ".join(header) + " |")
        self.md.append("|" + "|".join("---" for _ in header) + "|")
        last = None
        for r in rows:
            cells = list(r)
            if group_col and cells[0] == last:
                cells[0] = ""
            else:
                last = cells[0]
            self.md.append("| " + " | ".join(cells) + " |")
        self.md.append(f"\n*{note}*\n")

        esc = lambda s: (s.replace("\\", r"\textbackslash{}").replace("%", r"\%").replace("&", r"\&")
                         .replace("±", r"$\pm$").replace("†", r"$^\dagger$").replace("Δ", r"$\Delta$")
                         .replace("<", r"$<$").replace("–", "--").replace("×", r"$\times$"))
        t = [r"\begin{table*}[t]", r"\centering\small",
             rf"\caption{{{esc(title)}}}", rf"\label{{tab:t{num}}}",
             r"\resizebox{\textwidth}{!}{%", r"\begin{tabular}{" + "l" * 2 + "r" * (len(header) - 2) + "}", r"\toprule",
             " & ".join(esc(h) for h in header) + r" \\", r"\midrule"]
        last = None
        for r in rows:
            cells = list(r)
            if group_col and cells[0] == last:
                cells[0] = ""
            elif group_col and last is not None:
                t.append(r"\midrule")
            if cells[0]:
                last = cells[0]
            t.append(" & ".join(esc(c) for c in cells) + r" \\")
        t += [r"\bottomrule", r"\end{tabular}}",
              rf"\par\smallskip\footnotesize {esc(note)}", r"\end{table*}", ""]
        self.tex.append("\n".join(t))


# --------------------------------------------------------------------------- tablolar
def build(data, uavs, goals, n_world):
    doc = Doc()
    U = ", ".join(map(str, uavs))
    common = (f"Değerler, {n_world} ortak dünya üzerinden ortalama ± %95 güven aralığı yarı genişliğidir. "
              f"Her dünyada önce {len(uavs)} drone konfigürasyonunun ({U}) ortalaması alınmış, "
              f"istatistik birimi olarak dünya kullanılmıştır. "
              "† Bağlantı-korumalı taban algoritma her adımda merkezi bir bağlantı kontrolüyle "
              "ağı koparacak hareketleri engeller (güvenlik kalkanı); DQN ajanlarında böyle bir kalkan yoktur.")

    # ---- T1 ana sonuc
    hdr = ["Ortam", "Algoritma"] + [f"{g} hedef: Başarı %" for g in goals] + ["Kopma %", "Zaman aşımı %"]
    rows = []
    for env in ENVS:
        for a in algos_for(env):
            r = [ENV_LABELS[env], ALGO_LABELS[a]]
            for g in goals:
                r.append(pm(*t_ci(world_mean(data, env, a, g, uavs, "success"))[:2]))
            for m in ("disconnect", "timeout"):
                allg = np.mean([world_mean(data, env, a, g, uavs, m) for g in goals], axis=0)
                r.append(pm(*t_ci(allg)[:2]))
            rows.append(r)
    doc.table(1, "%100 tamamlama oranı (tüm hedefler, ağ kopmadan ziyaret edildi)", hdr, rows,
              common + " Kopma ve zaman aşımı tüm hedef sayılarının ortalamasıdır.")

    # ---- T2 10 hedef ayrinti
    g10 = 10 if 10 in goals else goals[len(goals) // 2]
    hdr = ["Ortam", "Algoritma", "Başarı %", "Kopma %", "Zaman aşımı %", "Kapsama %", "Riskli adım %"]
    rows = []
    for env in ENVS:
        for a in algos_for(env):
            r = [ENV_LABELS[env], ALGO_LABELS[a]]
            for m in ("success", "disconnect", "timeout", "coverage"):
                r.append(pm(*t_ci(world_mean(data, env, a, g10, uavs, m))[:2]))
            risk = np.mean(np.vstack([data[(env, a, u, g10)]["risk_steps"] /
                                      np.maximum(data[(env, a, u, g10)]["uav_steps"], 1) for u in uavs]), axis=0)
            r.append(pm(*t_ci(risk)[:2]))
            rows.append(r)
    doc.table(2, f"{g10} hedefli görevde sonuç dağılımı ve başarısızlık nedenleri", hdr, rows,
              common + " Başarı + Kopma + Zaman aşımı = %100. Riskli adım: ağın kritik (köprü) bağlantısının "
              "eşiğe yakın olduğu drone-adımı oranı.")

    # ---- T3 eslestirilmis verimlilik
    hdr = ["Ortam", "Hedef", "Ortak dünya", "Süre DQN (adım)", "Süre B-K† (adım)", "ΔSüre %", "p",
           "Yol/hedef DQN (px)", "Yol/hedef B-K† (px)", "ΔYol %", "p"]
    rows, praw = [], []
    for env in ENVS:
        for g in goals:
            dq_s, bk_s, dq_p, bk_p = [], [], [], []
            for w in range(n_world):
                ss, sb, ps, pb = [], [], [], []
                for u in uavs:
                    A, B = data[(env, "dqn", u, g)], data[(env, "connectivity_current", u, g)]
                    if A["success"][w] == 1 and B["success"][w] == 1:
                        ss.append(A["steps"][w]); sb.append(B["steps"][w])
                        ps.append(A["path_total"][w] / g); pb.append(B["path_total"][w] / g)
                if ss:
                    dq_s.append(np.mean(ss)); bk_s.append(np.mean(sb))
                    dq_p.append(np.mean(ps)); bk_p.append(np.mean(pb))
            n = len(dq_s)
            if n < 10:
                rows.append([ENV_LABELS[env], str(g), str(n)] + ["–"] * 8)
                praw += [np.nan, np.nan]
                continue
            dq_s, bk_s, dq_p, bk_p = map(np.array, (dq_s, bk_s, dq_p, bk_p))
            p1 = stats.wilcoxon(dq_s, bk_s).pvalue
            p2 = stats.wilcoxon(dq_p, bk_p).pvalue
            praw += [p1, p2]
            rows.append([ENV_LABELS[env], str(g), str(n),
                         f"{dq_s.mean():.0f}", f"{bk_s.mean():.0f}", f"{100 * (dq_s.mean() / bk_s.mean() - 1):+.1f}", p1,
                         f"{dq_p.mean():.0f}", f"{bk_p.mean():.0f}", f"{100 * (dq_p.mean() / bk_p.mean() - 1):+.1f}", p2])
    valid = [i for i, p in enumerate(praw) if not np.isnan(p)]
    adj = dict(zip(valid, holm([praw[i] for i in valid])))
    k = 0
    for r in rows:
        if len(r) == 11 and not isinstance(r[6], str):
            r[6] = fp(adj[k]); r[10] = fp(adj[k + 1])
        k += 2
    doc.table(3, "Eşleştirilmiş verimlilik: DQN (ortama özel) ve Bağlantı-korumalı'nın ikisinin de "
                 "tamamladığı dünyalar", hdr, rows,
              "Yalnızca iki algoritmanın da aynı dünyada ve aynı drone sayısında %100 tamamladığı bölümler "
              "karşılaştırılmıştır; böylece süre ve yol farkı, başarı oranı farkından etkilenmez. Süre: tamamlama "
              "adımı. Yol/hedef: tüm drone'ların toplam yolu / hedef sayısı. Δ negatif → DQN daha verimli. "
              "p: dünya düzeyinde Wilcoxon işaretli sıra testi, Holm–Bonferroni düzeltmeli. "
              "–: ortak başarılı dünya sayısı 10'dan az.")

    # ---- T4 ceza / odul
    hdr = (["Ortam", "Algoritma"] + [f"Ceza/adım ×10³ ({g}H)" for g in goals]
           + [f"Adım cezası/bölüm ({g10}H)", f"Kopma cezası/bölüm ({g10}H)", f"Toplam ödül/bölüm ({g10}H)"])
    rows = []
    for env in ENVS:
        for a in algos_for(env):
            r = [ENV_LABELS[env], ALGO_LABELS[a]]
            for g in goals:
                pen = sum(data[(env, a, u, g)]["penalty_total"].sum() for u in uavs)
                st = sum(data[(env, a, u, g)]["steps"].sum() for u in uavs)
                r.append(f"{1000 * pen / st:.2f}")
            for m in ("r_step", "r_disconnect", "reward_total"):
                r.append(pm(*t_ci(world_mean(data, env, a, g10, uavs, m))[:2], nd=2, scale=1.0))
            rows.append(r)
    doc.table(4, "Ödül fonksiyonuna göre ceza ve ödül ayrışımı", hdr, rows,
              "Tüm algoritmalar ajanın ödül fonksiyonuyla aynı biçimde puanlanmıştır: adım başına −0.002, "
              "hedef başına +1, başarı +5, kopma −(2 + kalan hedef + 5). Ceza/adım = (tüm bölümlerin toplam "
              "cezası) / (toplam adım); yalnız adım maliyeti varsa −2.00 olur, daha negatif değerler kopma "
              "cezasından gelir. Sağdaki üç sütun bölüm başına ortalama ± %95 GA.")

    # ---- T5 olceklenebilirlik
    hdr = ["Ortam", "Algoritma"] + [f"{u} drone" for u in uavs]
    rows = []
    for env in ENVS:
        for a in ("dqn", "connectivity_current"):
            r = [ENV_LABELS[env], ALGO_LABELS[a]]
            for u in uavs:
                s = data[(env, a, u, g10)]["success"]
                k_, n_ = int(s.sum()), len(s)
                lo, hi = wilson(k_, n_)
                r.append(f"{100 * k_ / n_:.1f} [{100 * lo:.1f}, {100 * hi:.1f}]")
            rows.append(r)
    doc.table(5, f"Drone sayısına göre %100 tamamlama oranı ({g10} hedef)", hdr, rows,
              f"Her hücre N={n_world} bağımsız dünya; köşeli parantez %95 Wilson güven aralığı. "
              "Drone kümeleri iç içedir (3 drone = 5 drone'un ilk 3'ü), bu yüzden sütunlar aynı dünyaları paylaşır. "
              "Eğitimde en fazla 6 drone görüldüğünden 10 drone sütunu genelleme testidir.")

    # ---- T6 ablasyon
    hdr = ["Ortam", "Hedef", "Ortama özel %", "Temel model %", "ΔBaşarı (pp)", "p (Holm)",
           "ΔKopma (pp)", "ΔZaman aşımı (pp)"]
    rows, praw = [], []
    for env in ENVS[1:]:
        for g in goals:
            a = world_mean(data, env, "dqn", g, uavs, "success")
            b = world_mean(data, env, "dqn_base", g, uavs, "success")
            d = a - b
            m, h, _ = t_ci(d)
            p = stats.ttest_1samp(d, 0.0).pvalue if np.any(d != 0) else 1.0
            praw.append(p)
            dd = world_mean(data, env, "dqn", g, uavs, "disconnect") - world_mean(data, env, "dqn_base", g, uavs, "disconnect")
            dt = world_mean(data, env, "dqn", g, uavs, "timeout") - world_mean(data, env, "dqn_base", g, uavs, "timeout")
            rows.append([ENV_LABELS[env], str(g), f"{100 * a.mean():.1f}", f"{100 * b.mean():.1f}",
                         pm(m, h, sign=True), None, f"{100 * dd.mean():+.1f}", f"{100 * dt.mean():+.1f}"])
    for r, p in zip(rows, holm(praw)):
        r[5] = fp(p)
    doc.table(6, "Ablasyon: ortama özel ince ayarın etkisi (DQN ortama özel − DQN temel model)", hdr, rows,
              common.split(" †")[0] + " p: dünya düzeyinde eşleştirilmiş t-testi, Holm–Bonferroni düzeltmeli. "
              "Pozitif ΔBaşarı → ince ayar faydalı; negatif ΔKopma → ince ayar kopmayı azaltmış.")
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results/benchmark")
    args = ap.parse_args()
    data, uavs, goals, n_world = load(args.out)
    doc = build(data, uavs, goals, n_world)
    pdir = os.path.join(args.out, "paper")
    os.makedirs(pdir, exist_ok=True)
    head = (f"# Makale tabloları\n\nKaynak: `{args.out}/episodes.csv.gz` — {n_world} ortak dünya, "
            f"drone {uavs}, hedef {goals}, {len(ENVS)} ortam, {len(ALGOS)} algoritma.\n")
    with open(os.path.join(pdir, "tablolar.md"), "w", encoding="utf-8") as f:
        f.write(head + "\n" + "\n".join(doc.md))
    with open(os.path.join(pdir, "tablolar.tex"), "w", encoding="utf-8") as f:
        f.write("% Gerekli paketler: booktabs, graphicx\n" + "\n".join(doc.tex))
    print(f"Yazildi: {pdir}/tablolar.md, {pdir}/tablolar.tex")


if __name__ == "__main__":
    main()

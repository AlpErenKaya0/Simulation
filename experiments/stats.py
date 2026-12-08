"""
Istatistik: oranlar icin Wilson %95 GA, surekli degerler icin t-GA, eslestirilmis
testler (ayni dunyalar): basari icin McNemar kesin testi, surekli metrikler icin
Wilcoxon isaretli sira testi + eslestirilmis rank-biserial etki buyuklugu,
coklu karsilastirma icin Holm-Bonferroni.
"""

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

import numpy as np

Z95 = 1.959963984540054


def wilson(k: float, n: int, z: float = Z95) -> Tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def mean_ci(x: np.ndarray) -> Tuple[float, float, float, float]:
    """ortalama, std, %95 GA alt, ust (t dagilimi)."""
    from scipy import stats

    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n = x.size
    if n == 0:
        return (float("nan"),) * 4
    m = float(x.mean())
    if n == 1:
        return m, 0.0, m, m
    s = float(x.std(ddof=1))
    h = float(stats.t.ppf(0.975, n - 1)) * s / math.sqrt(n)
    return m, s, m - h, m + h


def holm(pvals: Sequence[float]) -> List[float]:
    idx = [i for i, p in enumerate(pvals) if not math.isnan(p)]
    order = sorted(idx, key=lambda i: pvals[i])
    m = len(order)
    adj = [float("nan")] * len(pvals)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def mcnemar(a: np.ndarray, b: np.ndarray) -> Dict[str, float]:
    """Eslestirilmis basari (0/1). Yalnizca uyumsuz ciftler: kesin binom testi."""
    from scipy import stats

    n10 = int(((a == 1) & (b == 0)).sum())
    n01 = int(((a == 0) & (b == 1)).sum())
    p = stats.binomtest(n10, n10 + n01, 0.5).pvalue if (n10 + n01) else 1.0
    return {"a_only": n10, "b_only": n01, "p": float(p)}


def wilcoxon_rb(a: np.ndarray, b: np.ndarray) -> Dict[str, float]:
    """Wilcoxon isaretli sira + eslestirilmis rank-biserial (+ -> a daha buyuk)."""
    from scipy import stats

    d = np.asarray(a, float) - np.asarray(b, float)
    d = d[~np.isnan(d)]
    nz = d[d != 0]
    if nz.size == 0:
        return {"mean_diff": float(d.mean()) if d.size else 0.0, "p": 1.0, "rbc": 0.0}
    p = stats.wilcoxon(nz, zero_method="wilcox", alternative="two-sided").pvalue
    ranks = stats.rankdata(np.abs(nz))
    rbc = (ranks[nz > 0].sum() - ranks[nz < 0].sum()) / ranks.sum()
    return {"mean_diff": float(d.mean()), "p": float(p), "rbc": float(rbc)}

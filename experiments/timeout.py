"""
Bolume ozgu adil zaman siniri (karar D22; bkz. docs/MIMARI_V2.md §5).

Neden ortak sinir degil?
    Tek bir sinir (or. 12.000 adim) 1 hedefli bir gorev icin 100 kat fazla,
    100 hedefli coklu ziyaret icin ise ancak yeterlidir. Kucuk gorevlerde
    basarisiz bir bolum binlerce adim boyunca adim cezasi biriktirir; odul
    olcegi kosullar arasinda anlamsizlasir ve zaman asimi kosula gore farkli
    sey olcer.

Kural (her bolum icin, dunya + kosuldan deterministik):
    referans = TEK bir sanal drone'un gorevi en basit sekilde bitirme suresi:
        - suru merkezinden (ground varsa ground'dan) baslar,
        - nominal hizda (5 px/adim) DUZ cizgide gider (duvar ve ruzgar yok),
        - her seferinde su an ziyaret gerektiren ve beklemede olmayan EN YAKIN
          hedefe gider; hepsi beklemedeyse ilki serbest kalana kadar bekler
          (coklu ziyaret: hedef basina 3 ziyaret, 100 adim bekleme).
    sinir = min(HARD_CAP, ceil(KAPPA * referans) + MARGIN)

Adalet:
    - Ayni bolumde TUM algoritmalar ayni siniri alir (dunya + kosuldan
      hesaplanir, algoritmadan bagimsizdir).
    - Sinir gorevin buyuklugune orantilidir: hedef sayisi, ziyaret sayisi,
      hedeflerin daginikligi (ve ground menzili) ile buyur. Boylece zaman asimi
      her kosulda "referans surenin KAPPA katinda bitiremedi" demektir.
    - Duvar ve ruzgar referansa GIRMEZ: ayni dunyanin duvarli ve duvarsiz
      kosulu ayni siniri alir; ortamin zorlugu sonuclarda gorunur, sinirda
      saklanmaz.
    - Drone sayisi referansa girmez: daha cok drone isi bolebilir (avantaj),
      baglanti kisiti ise suruyu birlikte hareket etmeye zorlar (tek drone
      gibi). Tek drone en kotu durumun dogal olcusudur.
    - KAPPA olcumle secildi (docs/MIMARI_V2.md §5): referans algoritmanin
      basarili bolumlerinin neredeyse tamami bu sinirin icinde biter.
"""

from __future__ import annotations

import math
from typing import Sequence, Tuple

KAPPA = 2.5          # referans surenin kati: olculen en kotu basarili oran 1.60 x 1.5 ~ 2.5 (MIMARI_V2 §5)
MARGIN = 200         # sabit pay: suru kurulumu, ilk relay yerlesimi
HARD_CAP = 30_000    # guvenlik ust siniri (hicbir bolum bunu asmaz)
UAV_SPEED = 5.0

Point = Tuple[float, float]


def reference_steps(start: Point, goals: Sequence[Point], visits: int = 1, cooldown: int = 0,
                    speed: float = UAV_SPEED) -> int:
    """Tek sanal drone, en yakin uygun hedef, duz cizgi. Adim sayisi (tamsayi)."""
    if not goals:
        return 0
    need = [visits] * len(goals)
    free_at = [0.0] * len(goals)        # hedefin yeniden ziyaret edilebilecegi an
    x, y = start
    t = 0.0
    while True:
        open_ = [j for j in range(len(goals)) if need[j] > 0]
        if not open_:
            break
        ready = [j for j in open_ if free_at[j] <= t + 1e-9]
        if not ready:
            # hepsi beklemede: en erken serbest kalana kadar bekle
            t = min(free_at[j] for j in open_)
            continue
        j = min(ready, key=lambda k: (math.hypot(goals[k][0] - x, goals[k][1] - y), k))
        d = math.hypot(goals[j][0] - x, goals[j][1] - y)
        t += math.ceil(d / speed)
        x, y = goals[j]
        need[j] -= 1
        free_at[j] = t + cooldown
    return int(t)


def episode_limit(world, cond, hard_cap: int = HARD_CAP) -> Tuple[int, int]:
    """(sinir, referans) — dunya + kosuldan deterministik."""
    goals = world.goal_layout(cond.uavs, cond.thr, cond.has_ground)[: cond.goals]
    ref = reference_steps(world.center, goals, cond.visits_required, cond.cooldown)
    return min(int(hard_cap), int(math.ceil(KAPPA * ref)) + MARGIN), ref


REFERENCE_WORLDS = 8      # kosulun tipik sinirini olcmek icin sabit egitim dunyalari (0..7)
_SCALE_CACHE: dict = {}


def condition_scale(cond, master_seed: int = 2026, hard_cap: int = HARD_CAP) -> float:
    """Kosulun TIPIK bolum siniri: ilk REFERENCE_WORLDS egitim dunyasinda
    episode_limit ortalamasi. Egitim butcesinin birimi budur (D23)."""
    key = (cond.key, int(master_seed), int(hard_cap))
    if key not in _SCALE_CACHE:
        from simulation_core.worlds import build_world

        lims = [episode_limit(build_world("train", k, master_seed), cond, hard_cap)[0]
                for k in range(REFERENCE_WORLDS)]
        _SCALE_CACHE[key] = float(sum(lims)) / len(lims)
    return _SCALE_CACHE[key]

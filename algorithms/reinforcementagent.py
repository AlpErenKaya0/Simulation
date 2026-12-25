"""
Paylasilan (parameter sharing) DQN ajani — mimari v2 (bkz. docs/MIMARI_V2.md).

- Tek global ag, tum drone'lar, tum ortamlar, tum esikler (D1).
- Her adimda karar (D6): her drone her adim bir aday secer; "keep" daima var.
- Odul ayristirmasi (D7, D8): ag her odul bileseni icin ayri Q basi uretir
  (ziyaret, basari, kopma, adim, degisim). Toplam Q = baslarin toplami; eylem
  toplam Q ile secilir; her bas kendi bileseninin hedefiyle egitilir.
- Ag MLP'dir (D9); derinlik/genislik AgentConfig'ten gelir. Tum hedefler ve
  tum drone'lar ayri ayri gorulur (D20): her hedef/drone ortak bir MLP'den
  (phi) gecer, ortalama ve maksimum ile havuzlanir (Deep Sets; attention yok).
- Ground varsa ag grafinin bir dugumudur (D19); coklu ziyarette hedef basina
  kalan ziyaret ve bekleme suresi gozleme girer (D18).
- Davranis kurali yok. Yalnizca yapisal gecerlilik maskesi var: Visited /
  baskasina atanmis hedefe atama yok, kendine lider olma yok, takip dongusu yok,
  motorun plan uygulama sirasiyla celisen atama yok.

Bu modul motordan bagimsizdir: girdi bir Snapshot'tir (ham durum). Ayni
Snapshot'tan ayni gozlem ve ayni aday listesi deterministik olarak uretilir;
global ogrenici diske yazilmis ham durumlardan ozellikleri yeniden hesaplar.
"""

from __future__ import annotations

import bisect
import collections
import copy
import itertools
import math
import os
import random
from dataclasses import asdict, dataclass, fields
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

# ====================================================================== #
# Yapilandirma                                                           #
# ====================================================================== #

OBSERVATION_VERSION = 12

ROLES = ("Free", "Leader", "Slave", "Relay")
ROLE_INDEX = {r: i for i, r in enumerate(ROLES)}
FREE, LEADER, SLAVE, RELAY = range(4)

KINDS = ("keep", "free", "leader", "slave", "relay", "home", "relay_tight")
KEEP, KFREE, KLEADER, KSLAVE, KRELAY = range(5)
KHOME = 5                  # D53: capaya (ground, yoksa ag merkezi) don
# engine._apply_plan isleme sirasi: free_uav_ids -> goal -> relay -> slave
KRELAYT = 6                # D54: "tam gergin" relay (relay_tight x esik araligi)
APPLY_STAGE = {KFREE: 0, KLEADER: 1, KRELAY: 2, KSLAVE: 3, KHOME: 2, KRELAYT: 2}

COMPONENTS = ("visit", "success", "disconnect", "step", "switch")
N_COMP = len(COMPONENTS)
C_VISIT, C_SUCCESS, C_DISCONNECT, C_STEP, C_SWITCH = range(N_COMP)

CANVAS_W, CANVAS_H = 960.0, 760.0
DIAG = math.hypot(CANVAS_W, CANVAS_H)
DIST_CLIP = 10.0          # esik biriminde mesafe kirpma
TIME_CAP = 200.0          # rolde/kararda gecen adim kirpma
MAX_UAVS_NORM = 20.0
MAX_GOALS_NORM = 100.0
MAX_VISITS_NORM = 300.0   # en fazla hedef x en fazla ziyaret
COOLDOWN_NORM = 200.0
THR_NORM = 500.0
MARGIN_ALARM_RATIO = 0.9
GOAL_RINGS_PX = (150.0, 400.0)   # hedef histogrami halkalari (piksel)
SECTORS = 8
GOAL_DENSITY_RADIUS = 150.0
MAX_EPISODE_STEPS = 12_000   # D22: experiments.training.DEFAULT_MAX_STEPS ile ayni
GROUND_REACH_F = 0.8     # experiments.conditions.GROUND_REACH
GOAL_SET_DIM = 11
CHAIN_DIM = 3            # D34 zincir oznitelikleri
CHAIN_DEPTH_NORM = 10.0
UAV_SET_DIM = 15


@dataclass(frozen=True)
class AgentConfig:
    # Ag (D9): gozlem yolu `hidden`, aday/puanlama yolu `head_hidden` genisliginde
    hidden: int = 256
    head_hidden: int = 128
    enc_layers: int = 2
    head_layers: int = 2
    # Ogrenme
    lr: float = 3e-4
    weight_decay: float = 1e-4
    gamma: float = 0.9995         # ortam adimi basina; gecis indirimi gamma^k (D27, P1)
    batch_size: int = 64
    tau: float = 0.005            # Polyak
    grad_clip: float = 10.0
    # Odul (D7, D24): GOREVE GORE NORMALIZE. V = gereken toplam ziyaret,
    # L = bolumun zaman siniri. Tum kosullarda ayni olcek:
    #   ziyaret  : reward_visit * (yeni ziyaret / V)   (gorevin tamami = reward_visit)
    #   basari   : reward_success
    #   adim     : -step_cost / L                       (sinirin tamami = step_cost)
    #   degisim  : -switch_steps * step_cost / L        (bir degisim = switch_steps adim)
    #   zaman asimi: -timeout_penalty * kalan/V           (bitirilmeyen is kadar; D27)
    #   kopma    : -(disconnect_base + reward_visit * kalan/V + reward_success
    #                + step_cost * kalan_adim / L)
    #   => kopma = (simdiden zaman asimina kadar beklemenin bedeli) - (disconnect_base
    #      + reward_success + (reward_visit - timeout_penalty) * kalan/V): her zaman
    #      en az disconnect_base + reward_success kadar kotu.
    reward_visit: float = 2.0
    timeout_penalty: float = 1.0
    reward_success: float = 1.0
    step_cost: float = 0.5
    disconnect_base: float = 1.0
    switch_steps: float = 10.0
    # D31 (17 Aralik 2026): odul surumu. 2 = yukaridaki (v2) odul. 3 = v3 odul
    # (algorithms/model.py DroneDQNAlgorithm._reward_v3). V = gereken ziyaret, L = sinir.
    #   ziyaret  : v3_visit_total / V (gorevin tamami = v3_visit_total)
    #   yakin    : + v3_near x (ziyaret odulu) x (en yakin serbest hedef uzakligi / bu hedefin uzakligi)
    #   degisim  : - v3_switch_frac x (ziyaret odulu)    (ziyaretin 1/10'u)
    #   adim     : - v3_step_total / L ; zaman asimi: - v3_timeout
    #   yaklasma : potansiyel temelli, Phi = - v3_shape x (en yakin drone-hedef / kosegen)
    #   basari +v3_success ; kopma -v3_disc
    reward_version: int = 2
    v3_visit_total: float = 5.0
    v3_near: float = 0.5
    v3_switch_frac: float = 0.1
    v3_step_total: float = 1.5
    v3_timeout: float = 1.0
    v3_success: float = 3.0
    v3_disc: float = 3.0
    v3_shape: float = 1.0
    # D34 (19 Aralik 2026): gerginlik potansiyeli. Phi'ye - v3_tension x max(0, darbogaz/esik - v3_tension_from)
    # eklenir (potansiyel temelli: optimal politika degismez, Ng ve ark. 1999). 0.8 = Slave takip mesafesi ve
    # ground'lu hedeflerin insa olcusu (her halka <= 0.8 x esik iken hedefler ulasilabilir). 0 = kapali.
    v3_tension: float = 0.0
    v3_tension_from: float = 0.8
    # D34: n-adimli getiri (SMDP parcalari uzerinden; 1 = eski tek adimli hedef)
    n_step: int = 1
    # D34: zincir oznitelikleri (gozleme 3 sutun): capaya MST derinligi, capaya yoldaki en gergin
    # halka / esik, kendi ust halkam / esik. Capa: ground varsa ground, yoksa MST merkezi. False = eski gozlem.
    chain_features: bool = False
    # Karar ve kesif
    keep_chunk: int = 10          # "keep" gecisleri en fazla bu kadar adimda bir kapanir
    # Kesifte "koru" olasiligi: 0.99 -> rastgele degisiklikler arasi ortalama
    # 100 adim; lider hedefine varabilir (0.95'te ~20 adim, ziyaret neredeyse yoktu).
    explore_keep_prob: float = 0.99
    # D36 (21 Aralik 2026): olay bazli karar. Drone yalnizca bir olayda secim yapar: gorevi motorca
    # bitti/degisti, bir hedef ziyaret edildi ya da yeniden serbest kaldi, bagi risk esigini gecti,
    # baska bir drone karar degistirdi (kendi son degisiminden event_min_hold adim sonra) ya da
    # event_max_wait adimdir karar vermedi. False = eski davranis (her adim karar, D6).
    event_decisions: bool = False
    event_max_wait: int = 50
    event_risk_ratio: float = 0.9
    event_risk_repeat: int = 10
    event_min_hold: int = 5
    # D42: sirali karar. Ayni adimda birden cok drone'un olayi varsa yalnizca en yuksek Q'lu olan
    # karar verir; digerleri SONRAKI adimda, onun yeni rolunu gercek durumda gorerek karar verir.
    event_stagger: bool = False
    # D43: aday basina 6 ek ozellik (rolden bagimsiz bag bilgisi). Her aday icin "bu secimle varacagim
    # nokta": lider -> hedef; slave -> takip ettigim drone'un 0.8 x esik gerisi; relay -> relay noktasi;
    # keep/free -> bugunku hedef noktam ya da oldugum yer. Ozellikler: o noktada ekibim disindaki en
    # yakin ag dugumu / esik; noktanin capaya (ground, yoksa ag merkezi) uzakligi / esik; capadan
    # uzaklasma miktari / esik; slave/relay adayinda karsi drone'un zincir oznitelikleri (3).
    cand_links: bool = False
    # D45 (kullanici onayi, 21 Aralik 2026): ekip dagilmaz. Bir drone rol/hedef degistirdiginde ya da
    # hedefini ziyaret ettiginde takipcileri (Slave/Relay) ona bagli kalir; takipci yalnizca KENDI
    # karariyla ayrilir. False = eski kural (her atama ve ziyaret ekibi dagitir).
    keep_team: bool = False
    # D37: durma cezasi (odul v3). Ziyaret bekleyen hedef varken HICBIR drone'un hareket etmedigi
    # adim basina -v3_stall_total / L (tum bolum durulursa toplam -v3_stall_total). 0 = kapali.
    v3_stall_total: float = 0.0
    # D41: kopma cezasi kalan sureyle olceklenir: -(v3_disc + (v3_stall_total + v3_step_total) x kalan_adim/L
    # + v3_timeout). Boylece kopmak, o andan sona kadar durmaktan her zaman v3_disc kadar kotudur
    # (erken kopma kacis yolu olamaz). False = sabit -v3_disc.
    v3_disc_scaled: bool = False
    # D38: relay kurali duzeltmesi. Relay noktasi icin aday dugumler capaya (ground; yoksa en buyuk
    # bilesen) bagli olanlarla sinirlanir; takipcisi olan relay'in noktasi da guncellenir.
    relay_anchor: bool = False
    relay_spread: bool = False          # D47: ayni liderin relay'leri hatti esit boler
    # D49 (23 Aralik 2026, kullanici istegi): adaya ekip bilgisi (+6 sutun): su anki lider payi, bu adaydan
    # sonraki lider payi, sonraki destekci (slave+relay) payi, sahibi disinda ground'a dogrudan bagli drone
    # payi, "ground'un tek baglantisi benim" bayragi, sahibi cikarsa capadan kopacak dugum payi.
    cand_team: bool = False
    # D50 (23 Aralik 2026, kullanici istegi): toparlama odulu. Darbogaz/esik > v3_recover_from iken tehlike
    # "kurulur"; kopmadan <= v3_recover_from - 0.05'e inince v3_recover_total / (2V) odenir, bolumde en cok
    # 2V kez (toplam <= v3_recover_total). 0 = kapali. Tavan, gorevi son anda bitirmenin getirisinden
    # (>= 5/V + basari 3 + zaman asimi 1) kucuk tutulur: odulu "sagmak" bitirmekten kazancli olamaz.
    v3_recover_total: float = 0.0
    v3_recover_from: float = 0.9
    # D52 (24 Aralik 2026, kullanici onerisi): "uzayip dur". Relay, taban dugume olan bagini
    # relay_hold x esik'ten fazla germez: ayni liderin relay'leri tabandan itibaren en cok bu aralikla
    # dizilir (zincir gevsekse D47'deki esit bolme aynen gecerli). Lider menzil disina cikarsa zincir
    # yerinde kalir, yalnizca liderin bagi gerilir. 0 = kapali (D47 davranisi).
    relay_hold: float = 0.0
    # D53 (24 Aralik 2026, kullanici onerisi): "capaya don" eylemi. Drone ground'a (yoksa o anki ag
    # merkezine) gider ve orada kalir; odulu ya da cezasi yok. Motor tarafinda lidersiz Relay.
    home_action: bool = False
    # D54 (24 Aralik 2026, kullanici): ikinci relay secenegi "tam gergin". Ayni relay kurali, aralik
    # relay_tight x esik (0.95). relay_hold'lu "guvenli" relay yaninda ayri aday; hangisini ne zaman
    # sececegini ag ogrenir. 0 = kapali. Aday vektoru +1 sutun.
    relay_tight: float = 0.0
    # D55 (24 Aralik 2026, kullanici): lider tasiyan relay zinciri birakirsa ceza = v3_carry_frac x
    # (ziyaret odulu), yalnizca birakan drone'a (degisim bileseni). "Tasiyor" = Relay ve takip zincirinin
    # ucu hedefi olan bir Lider. "Birakmak" = ayni liderin zincirinde relay kalmayan her karar. Hedef
    # alininca lider serbest kalir -> tasima biter, ceza yok. Ag gerginligi carry_free_ratio'yu
    # gectiyse (kopmak uzere) ceza yok: geri cekilmek fren olabilir (kilit teshisi). Aday +2 sutun:
    # "tasiyorum", "bu aday cezali birakma". 0 = kapali.
    v3_carry_frac: float = 0.0
    carry_free_ratio: float = 0.97
    # D56 (24 Aralik 2026, kullanici): hedefinden donen liderin cezasi kat ettigi yolla orantili:
    # v3_invest_frac x (ziyaret odulu) x yatirim; yatirim = 1 - (lider-hedef) / (capa-hedef), [0, 1];
    # capa = ground, yoksa diger drone'larin merkezi. Ayni gerginlik muafiyeti. Aday +1 sutun. 0 = kapali.
    v3_invest_frac: float = 0.0
    # D58 (24 Aralik 2026, kullanici onayi): aday basina "en gergin bagim" bilgisi. Tek sutun:
    # gerginlik x (-kosinus); gerginlik = clip((bag/esik - 0.7) / 0.3, 0, 1) (bag gevsekken sutun 0),
    # kosinus = adayin hareket yonu ile o bagin diger ucuna dogru yon arasi. +1 = bagi uzatiyor,
    # -1 = kisaltiyor. Yalnizca bilgi (odul/kural yok). Olcum: kopmalarin ~%40'indan hemen once
    # gergin drone bagin ters/yan yonune lider oluyor.
    cand_tension: bool = False
    # D59 (24 Aralik 2026, kullanici onayi): risk olayi kalan adima da baglanir: (esik - bag) / hiz
    # <= event_risk_steps ise karar ani (oran kosuluna EK). Esik 200'de 0.9 orani 4 adim, esik 50'de
    # 1 adim birakiyordu; Free drone'a sira gelmeden bag kopuyordu. 0 = kapali.
    event_risk_steps: float = 0.0
    # D62 (24 Aralik 2026, kullanici): "kopma gec gelmesin". Agin en gergin gerekli bagi v3_tension_from'u
    # astiktan sonra UZADIGI her adimda ORTAK ceza (herkese, kopma bileseni): v3_stretch_frac x (ziyaret
    # odulu) x uzama / (1 - v3_tension_from). from'dan kopmaya kadar germenin toplami = frac x ziyaret odulu;
    # gevsemede iade YOK (D34 potansiyeli iade ediyordu: "germek bedava, yalnizca kopmak pahali"). 0 = kapali.
    v3_stretch_frac: float = 0.0
    # D62: o bagin ucundaki drone kendi hareketiyle partnerinden uzaklastiysa bir sonraki adimda karar ani
    # ("gercekten devam mi?"), gerdigi surece her adim. Kural/veto yok.
    stretch_event: bool = False
    # D63 (25 Aralik 2026, kullanici karari): karar degistirme maliyeti kisiye degil TUM EKIBE yazilir.
    # True: bir adimda yapilan her gorev degisikliginin bedeli o an acik olan butun gecislerin degisim
    # bilesenine eklenir. False: yalniz degistiren drone'un gecisine (D7'den beri eski davranis).
    switch_shared: bool = False
    # D64 (25 Aralik 2026): kopma bileseninde Huber esigi. 1.0 = eski (smooth L1). Kopma cezasi -2..-9.5
    # arasinda; esik 1 iken buyuk hata dogrusal bolgede kalir ve seyrek ceza ortalamaya dogru sikisir
    # (olcum: kopmaya 10 adim kala tahmin -0.85, gerceklesen -7.2). Odul DEGISMEZ, yalniz kayip.
    disc_huber_delta: float = 1.0
    # D39: ayni hedefe birden cok lider gidebilir (ilk varan ziyaret eder, digerleri bosa duser).
    shared_goals: bool = False
    # Kume kodlayicilari (D20): tum hedefler / tum drone'lar
    set_hidden: int = 128
    set_layers: int = 2
    # Gozlem / aday
    k_uavs: int = 6
    k_goals: int = 8
    max_goal_candidates: int = 0      # 0 = tum serbest hedefler aday (D20)
    obs_version: int = OBSERVATION_VERSION

    @property
    def obs_dim(self) -> int:
        return (14 + 13 + 4 + 2 + 5 + self.k_uavs * 14 + self.k_goals * 10 + SECTORS * 3 + SECTORS * 2
                + (CHAIN_DIM if self.chain_features else 0))

    @property
    def cand_dim(self) -> int:
        return self.cand_cols()["end"]

    def cand_cols(self) -> Dict[str, int]:
        """Secmeli aday sutunlarinin yeri (-1 = yok). Yeni sutunlar hep SONA eklenir (genisletme)."""
        c = 32 + (6 if self.cand_links else 0) + (6 if self.cand_team else 0)
        out = {"home": -1, "tight": -1, "carry": -1, "invest": -1, "tension": -1}
        for name, on, w in (("home", self.home_action, 1), ("tight", self.relay_tight > 0, 1),
                            ("carry", self.v3_carry_frac > 0, 2), ("invest", self.v3_invest_frac > 0, 1),
                            ("tension", self.cand_tension, 1)):
            if on:
                out[name] = c
                c += w
        out["end"] = c
        return out

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict) -> "AgentConfig":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


# ====================================================================== #
# Odul                                                                   #
# ====================================================================== #

def switch_penalty(cfg: AgentConfig, limit: int) -> float:
    """Bir karar degisikliginin maliyeti (pozitif sayi): switch_steps adimlik sure."""
    return cfg.switch_steps * cfg.step_cost / max(int(limit), 1)


def team_reward(cfg: AgentConfig, new_visits: int, remaining: int,
                disconnected: bool, success: bool, steps_left: int = 0,
                total_visits: int = 1, limit: int = 1, timeout: bool = False) -> np.ndarray:
    """Bir adimin TAKIM odul bilesenleri (degisim bileseni drone basina ayri).

    Gorevin buyuklugune gore normalize (D24): ziyaretler V'ye, sure L'ye bolunur;
    her kosulda gorevin tamami ayni olcektedir (en kotu kopma ~ -3.5).
    Kopma cezasi = taban + kaybedilen ziyaret payi + basari + KALAN SURENIN adim
    cezasi; boylece kopmak, zaman asimina kadar beklemekten HICBIR durumda
    daha ucuz degildir (erken kopma adim cezasindan kacis yolu olamaz).

    D27 (P1): zaman asimi artik bedava degil: bitirilmeyen is kadar ceza
    (-timeout_penalty * kalan/V, adim bileseninde). Oyalanmak, hedefe gitmekten
    pahali olur; kopma yine beklemekten en az 2 puan kotudur."""
    if new_visits < 0 or remaining < 0:
        raise ValueError("new_visits ve remaining negatif olamaz.")
    V = max(int(total_visits), 1)
    L = max(int(limit), 1)
    r = np.zeros(N_COMP, dtype=np.float64)
    r[C_STEP] = -cfg.step_cost / L
    r[C_VISIT] = cfg.reward_visit * new_visits / V
    if disconnected:
        r[C_DISCONNECT] = -(cfg.disconnect_base + cfg.reward_visit * remaining / V + cfg.reward_success
                            + cfg.step_cost * max(0, int(steps_left)) / L)
    elif success:
        r[C_SUCCESS] = cfg.reward_success
    elif timeout:
        r[C_STEP] -= cfg.timeout_penalty * remaining / V
    return r


# ====================================================================== #
# Graf yardimcilari                                                      #
# ====================================================================== #

def pairwise_distances(points: np.ndarray) -> np.ndarray:
    p = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    d = p[:, None, :] - p[None, :, :]
    return np.sqrt((d ** 2).sum(-1))


def bottleneck_edge(dist: np.ndarray) -> Tuple[float, int, int]:
    """Minimum yayilan agacin en uzun kenari (agin en zayif halkasi)."""
    n = dist.shape[0]
    if n < 2:
        return 0.0, -1, -1
    in_tree = np.zeros(n, dtype=bool)
    in_tree[0] = True
    best = dist[0].astype(np.float64).copy()
    parent = np.zeros(n, dtype=np.int64)
    worst, wa, wb = 0.0, -1, -1
    for _ in range(n - 1):
        masked = np.where(in_tree, np.inf, best)
        j = int(np.argmin(masked))
        if masked[j] > worst:
            worst, wa, wb = float(masked[j]), int(parent[j]), j
        in_tree[j] = True
        upd = (~in_tree) & (dist[j] < best)
        best[upd] = dist[j][upd]
        parent[upd] = j
    return worst, wa, wb


def articulation_points(adj: np.ndarray) -> np.ndarray:
    """Eklem noktalari (Tarjan). adj: (n,n) bool, kosegen False."""
    n = adj.shape[0]
    disc = [-1] * n
    low = [0] * n
    parent = [-1] * n
    art = np.zeros(n, dtype=bool)
    t = 0
    nbrs = [np.flatnonzero(adj[i]).tolist() for i in range(n)]
    for root in range(n):
        if disc[root] != -1:
            continue
        children = 0
        stack = [(root, iter(nbrs[root]))]
        disc[root] = low[root] = t
        t += 1
        while stack:
            u, it = stack[-1]
            advanced = False
            for v in it:
                if disc[v] == -1:
                    parent[v] = u
                    if u == root:
                        children += 1
                    disc[v] = low[v] = t
                    t += 1
                    stack.append((v, iter(nbrs[v])))
                    advanced = True
                    break
                if v != parent[u]:
                    low[u] = min(low[u], disc[v])
            if advanced:
                continue
            stack.pop()
            if stack:
                p = stack[-1][0]
                low[p] = min(low[p], low[u])
                if p != root and low[u] >= disc[p]:
                    art[p] = True
        if children > 1:
            art[root] = True
    return art


def mst_edges(dist: np.ndarray) -> List[Tuple[int, int, float]]:
    """Minimum yayilan agacin kenarlari (i, j, uzunluk); Prim, 0'dan (deterministik)."""
    n = dist.shape[0]
    out: List[Tuple[int, int, float]] = []
    if n < 2:
        return out
    in_tree = np.zeros(n, dtype=bool)
    in_tree[0] = True
    best = dist[0].astype(np.float64).copy()
    par = np.zeros(n, dtype=np.int64)
    for _ in range(n - 1):
        j = int(np.argmin(np.where(in_tree, np.inf, best)))
        in_tree[j] = True
        out.append((int(par[j]), j, float(dist[int(par[j]), j])))
        upd = (~in_tree) & (dist[j] < best)
        best[upd] = dist[j][upd]
        par[upd] = j
    return out


def anchored_nodes(node_pos: np.ndarray, allowed: Sequence[int], thr: float, anchor: Optional[int]) -> Set[int]:
    """D38: `allowed` dugumleri arasinda (kenar <= thr) capaya bagli bilesen. Capa None ya da
    allowed disindaysa en buyuk bilesen (esitlikte en kucuk indeksi iceren)."""
    allowed = sorted(int(a) for a in allowed)
    seen: Set[int] = set()
    comps: List[Set[int]] = []
    for a in allowed:
        if a in seen:
            continue
        comp, stack = {a}, [a]
        while stack:
            x = stack.pop()
            for y in allowed:
                if y not in comp and float(np.linalg.norm(node_pos[x] - node_pos[y])) <= thr:
                    comp.add(y)
                    stack.append(y)
        seen |= comp
        comps.append(comp)
    if not comps:
        return set()
    if anchor is not None:
        for c in comps:
            if anchor in c:
                return c
    return max(comps, key=lambda c: (len(c), -min(c)))


def compute_relay_point(node_pos: np.ndarray, leader_idx: int, exclude: Set[int],
                        thr: Optional[float] = None, anchor: Optional[int] = None,
                        sibs: Optional[Sequence[int]] = None, me: Optional[int] = None,
                        hold: float = 0.0) -> np.ndarray:
    """Lider ile, liderin ekibi disindaki en yakin ag dugumunun orta noktasi (kural, D10).
    thr verilirse (D38) aday dugumler capaya bagli bilesenle sinirlanir.
    sibs verilirse (D47) ayni liderin relay'leri (me dahil) taban dugum - lider hattini ESIT
    boler: m relay -> m+1 esit parca; sira taban dugume yakinliga gore. m=1 orta noktadir."""
    leader_pos = node_pos[leader_idx]
    best_idx, best_d = None, np.inf
    pool = [j for j in range(node_pos.shape[0]) if j != leader_idx and j not in exclude]
    if thr is not None and pool:
        keep = anchored_nodes(node_pos, pool, float(thr), anchor)
        if keep:
            pool = [j for j in pool if j in keep]
    for j in range(node_pos.shape[0]):
        if j not in pool:
            continue
        d = float(np.linalg.norm(node_pos[j] - leader_pos))
        if d < best_d:
            best_idx, best_d = j, d
    if best_idx is None:
        return leader_pos.copy()
    base = node_pos[best_idx]
    rank, m = 0, 1
    if sibs is not None and me is not None and len(sibs) > 1:
        order = sorted((int(x) for x in sibs), key=lambda x: (float(np.linalg.norm(node_pos[x] - base)), x))
        rank, m = order.index(int(me)), len(order)
    elif hold <= 0:
        return (leader_pos + base) / 2.0
    frac = (rank + 1) / (m + 1.0)
    if hold > 0 and best_d > 1e-9:                 # D52: tabandan itibaren aralik en cok `hold`
        frac = min(frac, (rank + 1) * float(hold) / best_d)
    return base + frac * (leader_pos - base)


def chain_structure(dist: np.ndarray, anchor: Optional[int]) -> Tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    """D34: minimum yayilan agaci (MST) capadan koklendirir.

    MST'de iki dugum arasindaki yol, en uzun halkasi en kisa olan yoldur (minimax yol):
    bir dugumun capaya 'en saglam' baglanti yolu budur. Doner (dugum basina):
      depth  : capaya halka sayisi
      pathmax: bu yoldaki en uzun halka (piksel)
      up     : capaya dogru ilk halkanin uzunlugu (piksel)
      anchor : kullanilan capa. anchor None ise MST merkezi (agacta en kucuk eksantriklik,
               esitlikte en kucuk indeks)."""
    n = dist.shape[0]
    z = np.zeros(n)
    if n < 2:
        return z.astype(np.int64), z, z, 0
    # Prim (0'dan); kenarlar
    in_tree = np.zeros(n, dtype=bool)
    in_tree[0] = True
    best = dist[0].astype(np.float64).copy()
    par = np.zeros(n, dtype=np.int64)
    adj: List[List[int]] = [[] for _ in range(n)]
    for _ in range(n - 1):
        masked = np.where(in_tree, np.inf, best)
        j = int(np.argmin(masked))
        in_tree[j] = True
        adj[j].append(int(par[j]))
        adj[int(par[j])].append(j)
        upd = (~in_tree) & (dist[j] < best)
        best[upd] = dist[j][upd]
        par[upd] = j

    def bfs(root: int):
        depth = np.full(n, -1, dtype=np.int64)
        up = np.zeros(n)
        pmax = np.zeros(n)
        depth[root] = 0
        queue = [root]
        for u in queue:
            for v in sorted(adj[u]):
                if depth[v] < 0:
                    depth[v] = depth[u] + 1
                    up[v] = dist[u, v]
                    pmax[v] = max(pmax[u], up[v])
                    queue.append(v)
        return depth, pmax, up

    if anchor is None:
        ecc = [int(bfs(r)[0].max()) for r in range(n)]
        anchor = int(np.argmin(ecc))
    depth, pmax, up = bfs(int(anchor))
    return depth, pmax, up, int(anchor)


# ====================================================================== #
# Ham durum                                                              #
# ====================================================================== #

@dataclass
class Snapshot:
    """Bir adimin ham durumu. Gozlem ve adaylar YALNIZCA bundan uretilir."""
    pos: np.ndarray          # (N,2) float
    motion: np.ndarray       # (N,2) son adimin gerceklesen yer degistirmesi
    role: np.ndarray         # (N,) int  FREE/LEADER/SLAVE/RELAY
    target: np.ndarray       # (N,) int  hedef indeksi ya da -1
    leader: np.ndarray       # (N,) int  drone indeksi ya da -1
    relay: np.ndarray        # (N,2) relay noktasi; yoksa nan
    t_role: np.ndarray       # (N,) rolde gecen adim
    t_switch: np.ndarray     # (N,) son kendi karar degisikliginden beri gecen adim
    goal_state: np.ndarray   # (M,) int 0 Free, 1 Assigned, 2 Visited
    goal_pos: np.ndarray     # (M,2)
    thr: float
    speed: float
    step: int
    max_steps: int
    goal_need: Optional[np.ndarray] = None   # (M,) kalan ziyaret; None -> Visited degilse 1
    goal_cool: Optional[np.ndarray] = None   # (M,) yeniden serbest olmaya kalan adim
    ground: Optional[np.ndarray] = None      # (2,) yer istasyonu; None -> yok
    visits_required: int = 1
    cooldown: int = 0
    tight: Optional[np.ndarray] = None       # (N,) bool: Relay "tam gergin" kipinde mi (D54)

    def __post_init__(self) -> None:
        m = self.goal_pos.shape[0]
        if self.goal_need is None:
            self.goal_need = (np.asarray(self.goal_state) != 2).astype(np.int64)
        if self.goal_cool is None:
            self.goal_cool = np.zeros(m)

    @property
    def n(self) -> int:
        return int(self.pos.shape[0])

    @property
    def m(self) -> int:
        return int(self.goal_pos.shape[0])

    def pack(self) -> Dict[str, np.ndarray]:
        """Diske yazilacak kompakt bicim (hedef konumlari dunyadan gelir, yazilmaz)."""
        return {
            "pos": self.pos.astype(np.float32), "motion": self.motion.astype(np.float32),
            "role": self.role.astype(np.int8), "target": self.target.astype(np.int16),
            "leader": self.leader.astype(np.int16), "relay": self.relay.astype(np.float32),
            "t_role": np.minimum(self.t_role, 32000).astype(np.int16),
            "t_switch": np.minimum(self.t_switch, 32000).astype(np.int16),
            "goal_state": self.goal_state.astype(np.int8),
            "goal_need": np.asarray(self.goal_need).astype(np.int8),
            "goal_cool": np.minimum(np.asarray(self.goal_cool), 32000).astype(np.int16),
            "step": np.int32(self.step),
            **({"tight": np.asarray(self.tight).astype(np.int8)} if self.tight is not None else {}),
        }

    @classmethod
    def unpack(cls, d: Dict, goal_pos: np.ndarray, thr: float, speed: float, max_steps: int,
               ground: Optional[np.ndarray] = None, visits_required: int = 1,
               cooldown: int = 0) -> "Snapshot":
        return cls(
            pos=np.asarray(d["pos"], np.float64), motion=np.asarray(d["motion"], np.float64),
            role=np.asarray(d["role"], np.int64), target=np.asarray(d["target"], np.int64),
            leader=np.asarray(d["leader"], np.int64), relay=np.asarray(d["relay"], np.float64),
            t_role=np.asarray(d["t_role"], np.float64), t_switch=np.asarray(d["t_switch"], np.float64),
            goal_state=np.asarray(d["goal_state"], np.int64),
            goal_pos=np.asarray(goal_pos, np.float64),
            thr=float(thr), speed=float(speed), step=int(d["step"]), max_steps=int(max_steps),
            goal_need=np.asarray(d["goal_need"], np.int64), goal_cool=np.asarray(d["goal_cool"], np.float64),
            ground=None if ground is None else np.asarray(ground, np.float64).reshape(2),
            visits_required=int(visits_required), cooldown=int(cooldown),
            tight=(np.asarray(d["tight"], bool) if d.get("tight") is not None else None),
        )


def _rel_block(origin: np.ndarray, point: np.ndarray, valid: np.ndarray, thr: float) -> np.ndarray:
    """[var mi, dx/DIAG, dy/DIAG, min(mesafe/thr, 10)/10]; origin/point (...,2)."""
    d = point - origin
    dist = np.hypot(d[..., 0], d[..., 1])
    out = np.stack([
        np.ones_like(dist), d[..., 0] / DIAG, d[..., 1] / DIAG,
        np.minimum(dist / thr, DIST_CLIP) / DIST_CLIP,
    ], axis=-1)
    out = np.where(valid[..., None], out, 0.0)
    return np.nan_to_num(out, nan=0.0)


# ====================================================================== #
# Ozellik cikarimi (vektorel)                                            #
# ====================================================================== #

class Features:
    """Bir Snapshot icin gozlem, kumeler ve adaylar. Ortak hesaplar bir kez yapilir.

    Ag dugumleri: drone'lar (0..N-1) ve ground varsa N. Baglanti (darbogaz,
    eklem noktalari) bu dugumler uzerinden hesaplanir."""

    def __init__(self, snap: Snapshot, cfg: AgentConfig) -> None:
        self.s = snap
        self.cfg = cfg
        n, m, thr = snap.n, snap.m, max(snap.thr, 1e-6)
        self.thr = thr
        self.has_ground = snap.ground is not None
        self.nodes = np.vstack([snap.pos, snap.ground[None, :]]) if self.has_ground else snap.pos
        self.dist_nn = pairwise_distances(self.nodes)
        self.dist_uu = self.dist_nn[:n, :n]
        b, a, c = bottleneck_edge(self.dist_nn)
        self.ratio = b / thr
        self.bott_nodes = {a, c}
        nn_ = self.nodes.shape[0]
        adj = (self.dist_nn <= thr) & ~np.eye(nn_, dtype=bool)
        connected = self.ratio <= 1.0
        art = articulation_points(adj) if (connected and nn_ > 2) else np.zeros(nn_, bool)
        self.articulation = art[:n]
        self.reach = GROUND_REACH_F * n * thr
        self.d_ground = (np.hypot(*(snap.pos - snap.ground[None, :]).T) if self.has_ground
                         else np.zeros(n))

        gp = snap.goal_pos
        self.K = max(int(snap.visits_required), 1)
        self.C = max(int(snap.cooldown), 1)
        self.need = np.asarray(snap.goal_need, dtype=np.int64)
        self.cool = np.asarray(snap.goal_cool, dtype=np.float64)
        self.pending = self.need > 0                       # hala ziyaret gerektiren
        self.unvisited = self.pending                      # (geri uyum)
        self.free_goal = (snap.goal_state == 0) & self.pending
        dgu = gp[:, None, :] - snap.pos[None, :, :]
        self.dist_gu = np.sqrt((dgu ** 2).sum(-1)) if m else np.zeros((0, n))   # (M,N)
        self.dist_gn = (np.hstack([self.dist_gu, np.hypot(*(gp - snap.ground[None, :]).T)[:, None]])
                        if (self.has_ground and m) else self.dist_gu)          # (M, dugum)
        self.g_ground = self.dist_gn[:, n] if (self.has_ground and m) else np.zeros(m)
        # her hedefe en yakin iki drone (bir drone haric en yakin icin)
        if n >= 2 and m:
            order = np.argsort(self.dist_gu, axis=1)
            self.g_near1 = order[:, 0]
            self.g_d1 = self.dist_gu[np.arange(m), order[:, 0]]
            self.g_d2 = self.dist_gu[np.arange(m), order[:, 1]]
        elif m:
            self.g_near1 = np.zeros(m, int)
            self.g_d1 = self.dist_gu[:, 0]
            self.g_d2 = np.full(m, np.inf)
        # hedef-hedef: en yakin diger bekleyen hedef, yogunluk
        if m:
            dgg = pairwise_distances(gp)
            np.fill_diagonal(dgg, np.inf)
            masked = np.where(self.pending[None, :], dgg, np.inf)
            self.g_nearest_other = masked.min(axis=1)
            self.g_density = (masked < GOAL_DENSITY_RADIUS).sum(axis=1)
        # takip zinciri: anc[v, x] = x, v'nin (kendisi dahil) lider zincirinde mi
        anc = np.zeros((n, n), dtype=bool)
        for v in range(n):
            x, seen = v, 0
            while x >= 0 and not anc[v, x] and seen <= n:
                anc[v, x] = True
                x = int(snap.leader[x]) if snap.role[x] in (SLAVE, RELAY) else -1
                seen += 1
        self.anc = anc
        follows = (snap.role == SLAVE) | (snap.role == RELAY)
        self.follower_of = np.where(follows, snap.leader, -1)
        self.followers = np.array([int((self.follower_of == v).sum()) for v in range(n)]) if n else np.zeros(0, int)
        self.cur_point, self.cur_valid = self._current_points()
        # D54-D56: gergin kip, zincir ucu, lider tasima, liderin hedef yatirimi
        self.tight = ((np.asarray(snap.tight, bool) if getattr(snap, "tight", None) is not None
                       else np.zeros(n, bool)) & (snap.role == RELAY))
        root = np.arange(n)
        for v in range(n):
            x, seen = v, 0
            while seen <= n and snap.role[x] in (SLAVE, RELAY) and snap.leader[x] >= 0:
                x, seen = int(snap.leader[x]), seen + 1
            root[v] = x
        self.root = root
        lead_ok = (snap.role == LEADER) & (snap.target >= 0) & (snap.target < m)
        self.carry = (snap.role == RELAY) & (root != np.arange(n)) & lead_ok[root] if n else np.zeros(0, bool)
        self.invest = np.zeros(n)
        for d in np.flatnonzero(lead_ok):
            g = int(snap.target[d])
            if self.has_ground:
                a = snap.ground
            elif n > 1:
                a = (snap.pos.sum(0) - snap.pos[d]) / (n - 1)
            else:
                continue
            base = float(np.linalg.norm(gp[g] - a))
            if base > 1e-6:
                self.invest[d] = float(np.clip(1.0 - self.dist_gu[g, d] / base, 0.0, 1.0))
        self.pen_on = bool(self.ratio <= float(getattr(cfg, "carry_free_ratio", 0.97)))
        # D58: drone basina en gergin MST bagi (uzunluk, diger uc)
        self.tens_len = np.zeros(n)
        self.tens_nb = np.full(n, -1, dtype=np.int64)
        if getattr(cfg, "cand_tension", False) and nn_ > 1:
            for a_, b_, w_ in mst_edges(self.dist_nn):
                for x_, y_ in ((a_, b_), (b_, a_)):
                    if x_ < n and w_ > self.tens_len[x_]:
                        self.tens_len[x_], self.tens_nb[x_] = w_, y_
        if cfg.chain_features:
            depth, pmax, up, _ = chain_structure(self.dist_nn, n if self.has_ground else None)
            self.chain = np.column_stack([
                np.minimum(depth[:n], CHAIN_DEPTH_NORM) / CHAIN_DEPTH_NORM,
                np.minimum(pmax[:n] / thr, 2.0) / 2.0,
                np.minimum(up[:n] / thr, 2.0) / 2.0,
            ])

    def leave_flags(self, owner: np.ndarray, kind: np.ndarray, ref: np.ndarray) -> np.ndarray:
        """D55: aday, tasinan lideri birakiyor mu (gerginlik muafiyeti HARIC, 0/1)."""
        out = self.carry[owner] & (kind != KEEP)
        rel = (kind == KRELAY) | (kind == KRELAYT)
        same = np.zeros(owner.shape[0], dtype=bool)
        same[rel] = self.root[ref[rel]] == self.root[owner[rel]]
        return (out & ~same).astype(float)

    def invest_flags(self, owner: np.ndarray, kind: np.ndarray) -> np.ndarray:
        """D56: aday, liderin hedefini birakiyorsa kaybedilen yatirim [0, 1] (muafiyet haric)."""
        return np.where(kind != KEEP, self.invest[owner], 0.0)

    # ------------------------------------------------------------------ #
    def _current_points(self) -> Tuple[np.ndarray, np.ndarray]:
        s = self.s
        n = s.n
        pt = np.zeros((n, 2))
        ok = np.zeros(n, dtype=bool)
        for i in range(n):
            r = s.role[i]
            if r == LEADER and 0 <= s.target[i] < s.m:
                pt[i], ok[i] = s.goal_pos[s.target[i]], True
            elif r == SLAVE and s.leader[i] >= 0:
                pt[i], ok[i] = s.pos[s.leader[i]], True
            elif r == RELAY:
                if not np.isnan(s.relay[i]).any():
                    pt[i], ok[i] = s.relay[i], True
                elif s.leader[i] >= 0:
                    pt[i], ok[i] = s.pos[s.leader[i]], True
        return pt, ok

    def _goal_flags(self, g: np.ndarray) -> np.ndarray:
        """(..., 5): serbest, atanmis, bekliyor (cooldown), kalan ziyaret/K, kalan bekleme/C."""
        st = self.s.goal_state[g]
        return np.stack([
            (st == 0).astype(float), (st == 1).astype(float),
            ((st == 2) & self.pending[g]).astype(float),
            self.need[g] / self.K, np.minimum(self.cool[g] / self.C, 1.0),
        ], axis=-1)

    # ------------------------------------------------------------------ #
    def observations(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        s, cfg, thr = self.s, self.cfg, self.thr
        n, m = s.n, s.m
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        remaining = int(self.need.sum())
        needed = self.K * m

        glob = np.array([
            (needed - remaining) / needed if needed else 1.0,
            remaining / MAX_VISITS_NORM,
            math.log1p(remaining) / math.log1p(MAX_VISITS_NORM),
            n / MAX_UAVS_NORM,
            thr / THR_NORM,
            math.log(max(thr, 1.0) / 50.0) / math.log(10.0),
            min(self.ratio, 3.0) / 3.0,
            float(self.ratio > MARGIN_ALARM_RATIO),
            s.step / s.max_steps if s.max_steps else 0.0,
            min(s.speed / thr, 1.0),
            float(s.visits_required > 1),
            s.visits_required / 3.0,
            min(s.cooldown / COOLDOWN_NORM, 1.0),
            float(self.has_ground),
        ])
        out = [np.repeat(glob[None, :], k, axis=0)]

        role1h = np.eye(4)[s.role[drones]]
        sp = max(s.speed, 1e-6)
        mot = np.clip(s.motion[drones] / sp, -1.0, 1.0)
        d_uu = self.dist_uu[drones].copy()
        d_uu[np.arange(k), drones] = np.inf
        near = d_uu.min(axis=1) if n > 1 else np.full(k, np.inf)
        near = np.minimum(near / thr, DIST_CLIP) / DIST_CLIP
        selfb = np.column_stack([
            role1h,
            np.minimum(s.t_role[drones], TIME_CAP) / TIME_CAP,
            np.minimum(s.t_switch[drones], TIME_CAP) / TIME_CAP,
            mot,
            near,
            np.array([float(i in self.bott_nodes) for i in drones]),
            self.articulation[drones].astype(float),
            s.pos[drones, 0] / CANVAS_W, s.pos[drones, 1] / CANVAS_H,
        ])
        out.append(selfb)
        me = s.pos[drones]
        out.append(_rel_block(me, self.cur_point[drones], self.cur_valid[drones], thr))

        # diger drone'larin merkezi
        if n > 1:
            tot = s.pos.sum(0)
            cen = (tot[None, :] - me) / (n - 1)
            out.append((cen - me) / DIAG)
        else:
            out.append(np.zeros((k, 2)))

        # ground: goreli konum + ulasim sinirina oran
        if self.has_ground:
            gb = _rel_block(me, np.repeat(s.ground[None, :], k, 0), np.ones(k, bool), thr)
            gr = np.minimum(self.d_ground[drones] / max(self.reach, 1e-6), 2.0)[:, None] / 2.0
            out.append(np.hstack([gb, gr]))
        else:
            out.append(np.zeros((k, 5)))

        # en yakin K drone
        KU = cfg.k_uavs
        ublk = np.zeros((k, KU, 14))
        if n > 1:
            order = np.argsort(d_uu, axis=1)[:, : min(KU, n - 1)]
            for col in range(order.shape[1]):
                v = order[:, col]
                blk = np.zeros((k, 14))
                blk[:, 0:4] = _rel_block(me, s.pos[v], np.ones(k, bool), thr)
                blk[:, 4:8] = np.eye(4)[s.role[v]]
                blk[:, 8] = self.follower_of[v] == drones
                blk[:, 9] = self.follower_of[drones] == v
                blk[:, 10:14] = _rel_block(me, self.cur_point[v], self.cur_valid[v], thr)
                ublk[:, col] = blk
        out.append(ublk.reshape(k, -1))

        # en yakin K bekleyen hedef
        KG = cfg.k_goals
        gblk = np.zeros((k, KG, 10))
        n_pend = int(self.pending.sum())
        if m and n_pend:
            dg = self.dist_gu[:, drones].T.copy()           # (k,M)
            dg[:, ~self.pending] = np.inf
            order = np.argsort(dg, axis=1)[:, : min(KG, n_pend)]
            for col in range(order.shape[1]):
                g = order[:, col]
                blk = np.zeros((k, 10))
                blk[:, 0:4] = _rel_block(me, s.goal_pos[g], np.ones(k, bool), thr)
                blk[:, 4] = s.goal_state[g] == 1
                blk[:, 5] = (s.role[drones] == LEADER) & (s.target[drones] == g)
                other = np.where(self.g_near1[g] == drones, self.g_d2[g], self.g_d1[g])
                blk[:, 6] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
                blk[:, 7] = self.g_near1[g] == drones
                blk[:, 8] = self.need[g] / self.K
                blk[:, 9] = np.minimum(self.cool[g] / self.C, 1.0)
                gblk[:, col] = blk
        out.append(gblk.reshape(k, -1))

        # kutupsal histogramlar: tum bekleyen hedefler ve tum drone'lar
        ghist = np.zeros((k, SECTORS * 3))
        if m and n_pend:
            gi = np.flatnonzero(self.pending)
            dv = s.goal_pos[gi][None, :, :] - me[:, None, :]
            ang = np.arctan2(dv[..., 1], dv[..., 0])
            sec = np.minimum(((ang + np.pi) / (2 * np.pi) * SECTORS).astype(int), SECTORS - 1)
            dist = np.hypot(dv[..., 0], dv[..., 1])
            ring = np.digitize(dist, GOAL_RINGS_PX)
            idx = ring * SECTORS + sec
            rows = np.repeat(np.arange(k), gi.shape[0])
            np.add.at(ghist, (rows, idx.ravel()), 1.0)
        out.append(np.log1p(ghist) / math.log1p(MAX_GOALS_NORM))

        uhist = np.zeros((k, SECTORS * 2))
        if n > 1:
            dv = s.pos[None, :, :] - me[:, None, :]
            ang = np.arctan2(dv[..., 1], dv[..., 0])
            sec = np.minimum(((ang + np.pi) / (2 * np.pi) * SECTORS).astype(int), SECTORS - 1)
            ring = (np.hypot(dv[..., 0], dv[..., 1]) > thr).astype(int)
            idx = ring * SECTORS + sec
            mask = np.ones((k, n), bool)
            mask[np.arange(k), drones] = False
            rows = np.repeat(np.arange(k), n).reshape(k, n)
            np.add.at(uhist, (rows[mask], idx[mask]), 1.0)
        out.append(np.log1p(uhist) / math.log1p(MAX_UAVS_NORM))
        if cfg.chain_features:                      # D34: en sonda (genisletmede sifir sutunlar buraya)
            out.append(self.chain[drones])

        obs = np.concatenate(out, axis=1).astype(np.float32)
        if obs.shape[1] != cfg.obs_dim:
            raise RuntimeError(f"Gozlem boyutu {obs.shape[1]} != {cfg.obs_dim}")
        return obs

    # ------------------------------------------------------------------ #
    def goal_set(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        """TUM bekleyen hedefler, her drone'a gore: (k, P, GOAL_SET_DIM). P = 0 olabilir."""
        s, thr = self.s, self.thr
        drones = np.arange(s.n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        gi = np.flatnonzero(self.pending)
        P = gi.shape[0]
        out = np.zeros((k, P, GOAL_SET_DIM))
        if P == 0:
            return out.astype(np.float32)
        me = s.pos[drones]
        dv = s.goal_pos[gi][None, :, :] - me[:, None, :]            # (k,P,2)
        dist = np.hypot(dv[..., 0], dv[..., 1])
        out[..., 0] = dv[..., 0] / DIAG
        out[..., 1] = dv[..., 1] / DIAG
        out[..., 2] = np.minimum(dist / thr, DIST_CLIP) / DIST_CLIP
        out[..., 3:8] = self._goal_flags(gi)[None, :, :]
        out[..., 8] = ((s.role[drones] == LEADER)[:, None] & (s.target[drones][:, None] == gi[None, :]))
        other = np.where(self.g_near1[gi][None, :] == drones[:, None], self.g_d2[gi][None, :], self.g_d1[gi][None, :])
        out[..., 9] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
        out[..., 10] = (np.minimum(self.g_ground[gi] / thr, DIST_CLIP) / DIST_CLIP)[None, :] if self.has_ground else 0.0
        return np.nan_to_num(out).astype(np.float32)

    def uav_set(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        """TUM diger drone'lar, her drone'a gore: (k, N-1, UAV_SET_DIM)."""
        s, thr = self.s, self.thr
        n = s.n
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        if n < 2:
            return np.zeros((k, 0, UAV_SET_DIM), np.float32)
        others = np.array([[v for v in range(n) if v != d] for d in drones], dtype=int)   # (k,N-1)
        me = s.pos[drones][:, None, :]
        dv = s.pos[others] - me
        dist = np.hypot(dv[..., 0], dv[..., 1])
        out = np.zeros((k, n - 1, UAV_SET_DIM))
        out[..., 0] = dv[..., 0] / DIAG
        out[..., 1] = dv[..., 1] / DIAG
        out[..., 2] = np.minimum(dist / thr, DIST_CLIP) / DIST_CLIP
        out[..., 3:7] = np.eye(4)[s.role[others]]
        out[..., 7] = self.follower_of[others] == drones[:, None]
        out[..., 8] = self.follower_of[drones][:, None] == others
        cp = self.cur_point[others] - me
        cd = np.hypot(cp[..., 0], cp[..., 1])
        valid = self.cur_valid[others]
        out[..., 9] = valid
        out[..., 10] = np.where(valid, cp[..., 0] / DIAG, 0.0)
        out[..., 11] = np.where(valid, cp[..., 1] / DIAG, 0.0)
        out[..., 12] = np.where(valid, np.minimum(cd / thr, DIST_CLIP) / DIST_CLIP, 0.0)
        out[..., 13] = self.articulation[others]
        out[..., 14] = np.isin(others, list(self.bott_nodes))
        return np.nan_to_num(out).astype(np.float32)

    # ------------------------------------------------------------------ #
    def candidates(self, drones: Optional[Sequence[int]] = None):
        """Adaylar. Doner: owner (R,), kind (R,), ref (R,), feats (R, cand_dim).
        Her drone'un ilk adayi daima keep'tir. Lider adaylari: TUM serbest hedefler
        (max_goal_candidates > 0 ise en yakin o kadari)."""
        s, cfg = self.s, self.cfg
        n, m = s.n, s.m
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        owner: List[int] = []
        kind: List[int] = []
        ref: List[int] = []
        L = cfg.max_goal_candidates
        free_idx = np.flatnonzero(self.free_goal)
        if getattr(cfg, "shared_goals", False):      # D39: atanmis hedef de lider adayi
            free_idx = np.flatnonzero(self.free_goal | ((s.goal_state == 1) & self.pending))
        for d in drones:
            d = int(d)
            owner.append(d); kind.append(KEEP); ref.append(-1)
            if s.role[d] != FREE:
                owner.append(d); kind.append(KFREE); ref.append(-1)
            if getattr(cfg, "home_action", False) and not (s.role[d] == RELAY and s.leader[d] < 0):
                owner.append(d); kind.append(KHOME); ref.append(-1)
            if m and free_idx.size:
                gs = free_idx
                if s.role[d] == LEADER and 0 <= s.target[d] < m:
                    gs = gs[gs != s.target[d]]
                if L > 0 and gs.size > L:
                    gs = gs[np.argsort(self.dist_gu[gs, d], kind="stable")[:L]]
                if gs.size:
                    owner += [d] * len(gs); kind += [KLEADER] * len(gs); ref += gs.tolist()
            for v in range(n):
                if v == d or self.anc[v, d]:      # kendisi ya da dongu
                    continue
                if not (s.role[d] == SLAVE and s.leader[d] == v):
                    owner.append(d); kind.append(KSLAVE); ref.append(v)
                mine = s.role[d] == RELAY and s.leader[d] == v
                if not (mine and not self.tight[d]):
                    owner.append(d); kind.append(KRELAY); ref.append(v)
                if getattr(cfg, "relay_tight", 0.0) > 0 and not (mine and self.tight[d]):
                    owner.append(d); kind.append(KRELAYT); ref.append(v)
        owner_a = np.asarray(owner, dtype=np.int64)
        kind_a = np.asarray(kind, dtype=np.int64)
        ref_a = np.asarray(ref, dtype=np.int64)
        return owner_a, kind_a, ref_a, self.candidate_features(owner_a, kind_a, ref_a)

    def candidate_features(self, owner: np.ndarray, kind: np.ndarray, ref: np.ndarray) -> np.ndarray:
        s, thr = self.s, self.thr
        n = s.n
        R = owner.shape[0]
        f = np.zeros((R, self.cfg.cand_dim))
        cols = self.cfg.cand_cols()
        base_kind = kind < 5
        f[np.flatnonzero(base_kind), kind[base_kind]] = 1.0   # 0..4 tur
        f[:, 5] = kind != KEEP                            # degisim mi
        k_home = kind == KHOME
        if k_home.any():                                  # D53: tur sutunu
            f[k_home, cols["home"]] = 1.0
        k_tight = kind == KRELAYT
        if k_tight.any():                                 # D54: relay turu + "gergin" sutunu
            f[k_tight, KRELAY] = 1.0
            f[k_tight, cols["tight"]] = 1.0
        if cols["carry"] >= 0 and R:                      # D55
            f[:, cols["carry"]] = self.carry[owner]
            f[:, cols["carry"] + 1] = self.leave_flags(owner, kind, ref) * float(self.pen_on)
        if cols["invest"] >= 0 and R:                     # D56
            f[:, cols["invest"]] = self.invest_flags(owner, kind) * float(self.pen_on)
        me = s.pos[owner]
        pt = np.zeros((R, 2))
        ok = np.zeros(R, dtype=bool)
        k_keep = kind == KEEP
        pt[k_keep], ok[k_keep] = self.cur_point[owner[k_keep]], self.cur_valid[owner[k_keep]]
        k_lead = kind == KLEADER
        pt[k_lead], ok[k_lead] = s.goal_pos[ref[k_lead]], True
        k_ur = (kind == KSLAVE) | (kind == KRELAY) | k_tight
        pt[k_ur], ok[k_ur] = s.pos[ref[k_ur]], True
        if k_home.any():
            pt[k_home], ok[k_home] = (self.nodes[n] if self.has_ground else s.pos.mean(axis=0)), True
        f[:, 6:10] = _rel_block(me, pt, ok, thr)
        if k_lead.any():
            g = ref[k_lead]
            o = owner[k_lead]
            other = np.where(self.g_near1[g] == o, self.g_d2[g], self.g_d1[g])
            f[k_lead, 10] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
            f[k_lead, 11] = np.minimum(self.g_nearest_other[g] / thr, DIST_CLIP) / DIST_CLIP
            f[k_lead, 12] = np.minimum(self.g_density[g], 10) / 10.0
            f[k_lead, 24] = self.need[g] / self.K
            if self.has_ground:
                f[k_lead, 25] = np.minimum(self.g_ground[g] / thr, DIST_CLIP) / DIST_CLIP
                f[k_lead, 26] = np.minimum(self.g_ground[g] / max(self.reach, 1e-6), 2.0) / 2.0
            # hedefte iken ekibim (ben + takipcilerim) disindaki en yakin ag dugumu:
            # bu mesafe esigi asarsa oraya gitmek agi koparir.
            nn_ = self.nodes.shape[0]
            team = np.zeros((o.shape[0], nn_), dtype=bool)
            team[np.arange(o.shape[0]), o] = True
            team[:, :n] |= self.follower_of[None, :] == o[:, None]
            dg = np.where(team, np.inf, self.dist_gn[g])
            f[k_lead, 27] = np.minimum(dg.min(axis=1) / thr, DIST_CLIP) / DIST_CLIP
        if k_ur.any():
            v = ref[k_ur]
            o = owner[k_ur]
            f[k_ur, 13:17] = np.eye(4)[s.role[v]]
            f[k_ur, 17] = self.follower_of[v] == o
            f[k_ur, 18] = np.minimum(self.followers[v], 4) / 4.0
            f[k_ur, 19:23] = _rel_block(me[k_ur], self.cur_point[v], self.cur_valid[v], thr)
        f[k_keep, 23] = np.minimum(s.t_role[owner[k_keep]], TIME_CAP) / TIME_CAP
        dest = np.where(ok[:, None], pt, me)
        if getattr(self.cfg, "cand_links", False) and R:  # D43
            ks = kind == KSLAVE
            if ks.any():
                vv = s.pos[ref[ks]]
                dv = me[ks] - vv
                dd = np.linalg.norm(dv, axis=1)
                hold = 0.8 * thr
                scale = np.where(dd > hold, hold / np.maximum(dd, 1e-9), 1.0)
                dest[ks] = vv + dv * scale[:, None]
            anchor_idx = n if self.has_ground else None
            for i in np.flatnonzero((kind == KRELAY) | k_tight):
                o_, v_ = int(owner[i]), int(ref[i])
                excl = {o_} | {int(x) for x in np.flatnonzero(self.follower_of == v_)}
                if getattr(self.cfg, "relay_anchor", False):
                    sb = None
                    if getattr(self.cfg, "relay_spread", False):
                        sb = sorted({o_} | {int(x) for x in np.flatnonzero((self.follower_of == v_) & (s.role == RELAY))})
                    hold = (float(getattr(self.cfg, "relay_tight", 0.0)) if kind[i] == KRELAYT
                            else float(getattr(self.cfg, "relay_hold", 0.0)))
                    dest[i] = compute_relay_point(self.nodes, v_, excl, thr, anchor_idx, sb, o_, hold * thr)
                else:
                    dest[i] = compute_relay_point(self.nodes, v_, excl)
            nn_ = self.nodes.shape[0]
            team = np.zeros((R, nn_), dtype=bool)
            team[np.arange(R), owner] = True
            team[:, :n] |= self.follower_of[None, :] == owner[:, None]
            dn = np.linalg.norm(dest[:, None, :] - self.nodes[None, :, :], axis=2)
            dn = np.where(team, np.inf, dn)
            f[:, 32] = np.minimum(dn.min(axis=1) / thr, DIST_CLIP) / DIST_CLIP
            anchor = self.nodes[n] if self.has_ground else self.nodes.mean(axis=0)
            da = np.linalg.norm(dest - anchor, axis=1)
            ma = np.linalg.norm(me - anchor, axis=1)
            f[:, 33] = np.minimum(da / thr, DIST_CLIP) / DIST_CLIP
            f[:, 34] = np.clip((da - ma) / thr, -2.0, 2.0) / 2.0
            if getattr(self.cfg, "chain_features", False) and k_ur.any():
                f[k_ur, 35:38] = self.chain[ref[k_ur]]
        if getattr(self.cfg, "cand_team", False) and R:   # D49
            c0 = 32 + (6 if getattr(self.cfg, "cand_links", False) else 0)
            is_lead = s.role == LEADER
            nl = float(is_lead.sum())
            own_lead = is_lead[owner]
            to_lead = kind == KLEADER
            keep = kind == KEEP
            after = nl + np.where(keep, 0.0, to_lead.astype(float) - own_lead.astype(float))
            sup = float(((s.role == SLAVE) | (s.role == RELAY)).sum())
            own_sup = ((s.role == SLAVE) | (s.role == RELAY))[owner]
            to_sup = (kind == KSLAVE) | (kind == KRELAY) | (kind == KRELAYT)
            sup_after = sup + np.where(keep, 0.0, to_sup.astype(float) - own_sup.astype(float))
            f[:, c0] = nl / n
            f[:, c0 + 1] = after / n
            f[:, c0 + 2] = sup_after / n
            adjm = (self.dist_nn <= thr) & ~np.eye(self.nodes.shape[0], dtype=bool)
            if self.has_ground:
                gadj = adjm[n, :n]
                f[:, c0 + 3] = (gadj.sum() - gadj[owner]) / n
                f[:, c0 + 4] = gadj[owner] & (gadj.sum() == 1)
            cut = np.zeros(n)
            for d in np.flatnonzero(self.articulation):
                rest = [x for x in range(self.nodes.shape[0]) if x != d]
                comp = anchored_nodes(self.nodes, rest, thr, n if self.has_ground else None)
                cut[d] = (len(rest) - len(comp)) / n
            f[:, c0 + 5] = cut[owner]
        if cols["tension"] >= 0 and R:                    # D58
            t = np.clip((self.tens_len[owner] / thr - 0.7) / 0.3, 0.0, 1.0)
            nb = self.tens_nb[owner]
            mv = dest - me
            to = self.nodes[np.maximum(nb, 0)] - me
            den = np.linalg.norm(mv, axis=1) * np.linalg.norm(to, axis=1)
            cos = np.where(den > 1e-9, (mv * to).sum(1) / np.maximum(den, 1e-9), 0.0)
            f[:, cols["tension"]] = np.where(nb >= 0, -t * cos, 0.0)
        f[:, 28] = np.minimum(self.followers[owner], 4) / 4.0
        f[:, 29] = self.articulation[owner]
        f[:, 30] = float(self.has_ground)
        f[:, 31] = float(s.visits_required > 1)
        return np.nan_to_num(f).astype(np.float32)


# ====================================================================== #
# Ayni adimdaki kararlarin tutarliligi (motoru taklit eder)              #
# ====================================================================== #

class VirtualRoles:
    """Ayni adimda once atanan drone'un secimi, sonrakinin GECERLILIGINI etkiler.

    Motor (engine._apply_plan) atamalari ture gore isler: free -> goal -> relay
    -> slave; her atama once _free_uav cagirir (ekip dagilir, hedef birakilir).
    Bu sinif ayni mantigi sanal olarak uygular; boylece plan motorda beklenen
    rolleri uretir ve iki drone ayni hedefe ya da birbirine (dongu) yonelmez.
    """

    def __init__(self, snap: Snapshot, node_pos: np.ndarray, relay_anchor: bool = False,
                 shared_goals: bool = False, keep_team: bool = False, relay_spread: bool = False,
                 relay_hold: float = 0.0, relay_tight: float = 0.0) -> None:
        self.relay_hold = float(relay_hold)
        self.relay_tight = float(relay_tight)
        self.tight = (np.asarray(snap.tight, bool).copy() if getattr(snap, "tight", None) is not None
                      else np.zeros(snap.n, bool))
        self.keep_team = keep_team
        self.relay_spread = relay_spread
        self.relay_anchor = relay_anchor
        self.shared_goals = shared_goals
        self.thr = float(snap.thr)
        self.anchor = snap.n if snap.ground is not None else None
        self.role = snap.role.copy()
        self.target = snap.target.copy()
        self.leader = snap.leader.copy()
        self.relay = snap.relay.copy()
        self.goal_state = snap.goal_state.copy()
        self.node_pos = node_pos
        self.released: Set[int] = set()
        self.new_kind: Dict[int, int] = {}

    def _cycle(self, d: int, v: int) -> bool:
        x, seen = v, 0
        while x >= 0 and seen <= len(self.role):
            if x == d:
                return True
            x = int(self.leader[x]) if self.role[x] in (SLAVE, RELAY) else -1
            seen += 1
        return False

    def valid(self, d: int, kind: int, ref: int) -> bool:
        if kind == KEEP:
            return True
        if kind == KFREE:
            return self.role[d] != FREE
        if kind == KHOME:                          # D53: zaten capaya donuyorsa gecersiz
            return not (self.role[d] == RELAY and self.leader[d] < 0)
        if kind == KLEADER:
            if self.shared_goals:                 # D39: Visited olmayan her hedef, kendi hedefi haric
                return (self.goal_state[ref] != 2
                        and not (self.role[d] == LEADER and self.target[d] == ref))
            return (self.goal_state[ref] == 0 and ref not in self.released
                    and not (self.role[d] == LEADER and self.target[d] == ref))
        if ref == d or self._cycle(d, ref):
            return False
        if kind == KSLAVE:
            return not (self.role[d] == SLAVE and self.leader[d] == ref)
        # Bu adimda Slave olan drone'a Relay atanamaz: motor relay'i slave'den once
        # isler; liderin _free_uav'i relay'i hemen dusurur.
        mine = self.role[d] == RELAY and self.leader[d] == ref
        same = mine and bool(self.tight[d]) == (kind == KRELAYT)
        return not same and self.new_kind.get(ref) != KSLAVE

    def _release(self, d: int, new_kind: int) -> None:
        g = int(self.target[d])
        shared = self.shared_goals and g >= 0 and any(
            x != d and self.role[x] == LEADER and self.target[x] == g for x in range(len(self.role)))
        if g >= 0 and self.goal_state[g] == 1 and not shared:
            self.goal_state[g] = 0
            self.released.add(g)
        self.target[d] = -1
        self.leader[d] = -1
        self.relay[d] = np.nan
        self.role[d] = FREE
        self.tight[d] = False
        if self.keep_team:                        # D45: takipciler bagli kalir
            return
        stage = APPLY_STAGE[new_kind]
        for x in range(len(self.role)):
            if self.role[x] not in (SLAVE, RELAY) or self.leader[x] != d:
                continue
            if x in self.new_kind and APPLY_STAGE[self.new_kind[x]] > stage:
                continue      # motor bu takipciyi liderin atamasindan SONRA isler
            self.role[x] = FREE
            self.leader[x] = -1
            self.relay[x] = np.nan

    def apply(self, d: int, kind: int, ref: int) -> Optional[np.ndarray]:
        """Atamayi uygular; relay ise relay noktasini dondurur."""
        if kind == KEEP:
            return None
        self._release(d, kind)
        point = None
        if kind == KLEADER:
            self.role[d], self.target[d] = LEADER, ref
            self.goal_state[ref] = 1
        elif kind == KSLAVE:
            self.role[d], self.leader[d] = SLAVE, ref
        elif kind in (KRELAY, KRELAYT):
            self.role[d], self.leader[d] = RELAY, ref
            self.tight[d] = kind == KRELAYT
            exclude = {d} | {x for x in range(len(self.role))
                             if self.role[x] in (SLAVE, RELAY) and self.leader[x] == ref}
            if self.relay_anchor:
                sb = None
                if self.relay_spread:
                    sb = [x for x in range(len(self.role)) if self.role[x] == RELAY and self.leader[x] == ref]
                hold = self.relay_tight if kind == KRELAYT else self.relay_hold
                point = compute_relay_point(self.node_pos, ref, exclude, self.thr, self.anchor, sb, d,
                                            hold * self.thr)
            else:
                point = compute_relay_point(self.node_pos, ref, exclude)
            self.relay[d] = point
        elif kind == KHOME:                        # D53: lidersiz Relay, nokta = capa
            n = len(self.role)
            point = (self.node_pos[self.anchor] if self.anchor is not None else self.node_pos[:n].mean(axis=0)).copy()
            self.role[d], self.leader[d] = RELAY, -1
            self.relay[d] = point
        self.new_kind[d] = kind
        return point


# ====================================================================== #
# Ag: ayristirilmis Q (decomposed)                                       #
# ====================================================================== #

def _mlp(inp: int, hidden: int, layers: int) -> nn.Sequential:
    mods: List[nn.Module] = []
    d = inp
    for _ in range(max(1, layers)):
        mods += [nn.Linear(d, hidden), nn.LayerNorm(hidden), nn.ReLU()]
        d = hidden
    return nn.Sequential(*mods)


class SetEncoder(nn.Module):
    """Deep Sets: her eleman ayni MLP'den (phi) gecer; maskeli ortalama ve
    maksimum birlestirilir. Sira ve eleman sayisindan bagimsizdir (D20)."""

    def __init__(self, inp: int, hidden: int, layers: int) -> None:
        super().__init__()
        self.phi = _mlp(inp, hidden, layers)
        self.out_dim = 2 * hidden

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        """x (B,S,F), mask (B,S) bool -> (B, 2H). Bos kume -> sifir."""
        if x.shape[1] == 0:
            return x.new_zeros((x.shape[0], self.out_dim))
        h = self.phi(x)
        m = mask.unsqueeze(-1)
        cnt = m.sum(1).clamp(min=1).to(h.dtype)
        mean = (h * m).sum(1) / cnt
        mx = h.masked_fill(~m, float("-inf")).max(1).values
        mx = torch.where(torch.isfinite(mx), mx, torch.zeros_like(mx))
        return torch.cat([mean, mx], dim=-1)


class DecomposedQNet(nn.Module):
    """Q_c(gozlem, hedef kumesi, drone kumesi, aday), c = odul bileseni.
    Toplam Q = sum_c Q_c.

    Puanlama basinin ilk katmani ayristirilmistir: W[o; c] = W_o o + W_c c.
    Matematiksel olarak birlestirme (concat) ile aynidir; ama W_o o drone
    basina BIR KEZ hesaplanir, aday basina yalnizca W_c c eklenir (tum hedefler
    aday oldugunda maliyet aday sayisiyla dogrusal ve kucuk kalir)."""

    def __init__(self, cfg: AgentConfig) -> None:
        super().__init__()
        H, HH = cfg.hidden, cfg.head_hidden
        self.goal_enc = SetEncoder(GOAL_SET_DIM, cfg.set_hidden, cfg.set_layers)
        self.uav_enc = SetEncoder(UAV_SET_DIM, cfg.set_hidden, cfg.set_layers)
        self.obs_enc = _mlp(cfg.obs_dim + self.goal_enc.out_dim + self.uav_enc.out_dim, H, cfg.enc_layers)
        self.cand_enc = _mlp(cfg.cand_dim, HH, cfg.enc_layers)
        self.obs_proj = nn.Linear(H, HH)
        self.cand_proj = nn.Linear(HH, HH, bias=False)
        self.head_norm = nn.LayerNorm(HH)
        rest: List[nn.Module] = []
        for _ in range(max(0, cfg.head_layers - 1)):
            rest += [nn.Linear(HH, HH), nn.LayerNorm(HH), nn.ReLU()]
        self.head = nn.Sequential(*rest, nn.Linear(HH, N_COMP))

    def encode(self, obs, gset, gmask, uset, umask) -> torch.Tensor:
        """Drone basina baglam -> puanlama uzayina izdusum (B, HH)."""
        h = self.obs_enc(torch.cat([obs, self.goal_enc(gset, gmask), self.uav_enc(uset, umask)], dim=-1))
        return self.obs_proj(h)

    def _score(self, o: torch.Tensor, cands: torch.Tensor) -> torch.Tensor:
        return self.head(F.relu(self.head_norm(o + self.cand_proj(self.cand_enc(cands)))))

    def forward(self, obs, gset, gmask, uset, umask, cands) -> torch.Tensor:
        """obs (B,O), gset (B,P,Fg), uset (B,U,Fu), cands (B,C,F) -> (B,C,N_COMP)."""
        return self._score(self.encode(obs, gset, gmask, uset, umask).unsqueeze(1), cands)

    def forward_flat(self, obs, gset, gmask, uset, umask, cands, owner) -> torch.Tensor:
        """obs (K,O) ..., cands (R,F), owner (R,) satir indeksi -> (R,N_COMP)."""
        return self._score(self.encode(obs, gset, gmask, uset, umask)[owner], cands)


# ====================================================================== #
# Gecis ve replay                                                        #
# ====================================================================== #

@dataclass
class Transition:
    obs: np.ndarray            # (O,) float16
    gset: np.ndarray           # (P,Fg) float16
    uset: np.ndarray           # (U,Fu) float16
    cands: np.ndarray          # (C,F) float16
    action: int
    reward: np.ndarray         # (N_COMP,) gamma^i ile indirimli toplam
    discount: float            # gamma^k
    done: bool                 # yalnizca gercek terminal (kopma/basari)
    next_obs: Optional[np.ndarray]
    next_gset: Optional[np.ndarray]
    next_uset: Optional[np.ndarray]
    next_cands: Optional[np.ndarray]


class ReplayBuffer:
    def __init__(self, capacity: int) -> None:
        self.capacity = int(capacity)
        self.data: List[Transition] = []
        self.pos = 0

    def __len__(self) -> int:
        return len(self.data)

    def append(self, t: Transition) -> None:
        if len(self.data) < self.capacity:
            self.data.append(t)
        else:
            self.data[self.pos] = t
            self.pos = (self.pos + 1) % self.capacity

    def sample(self, n: int, rng: random.Random) -> List[Transition]:
        return rng.sample(self.data, n)


class StratifiedReplay:
    """D34: kosul grubu basina kotali hafiza (FIFO yerine).

    Her grup (anahtar) kapasitenin esit payini alir: kota = kapasite / gorulen grup sayisi.
    Hafiza doluyken kotasinin altindaki grup, en buyuk gruptan rastgele bir ornegi atarak
    yer acar; kotasindaki grup kendi icinde rezervuar ornekleme yapar (Vitter 1985): grubun
    TUM gecmisinden esit olasilikli bir ornek tutulur, eski deneyim silinmez (Isele ve Cosgun
    2018). Ornekleme hafizadaki tum gecislerden esit olasiliklidir (yerine koyarak);
    gruplar dolunca her grup esit temsil edilir."""

    def __init__(self, capacity: int, seed: int = 0, mode: str = "esit", fresh: float = 0.5) -> None:
        self.capacity = int(capacity)
        self.buckets: Dict[str, List[Transition]] = {}
        self.seen: Dict[str, int] = {}
        self.total = 0
        self.rng = random.Random(seed)
        # D65 (25 Aralik 2026): mode "oranli". Grup kotasi = kapasite x (0.5 / grup sayisi + 0.5 x grubun
        # uretim payi): yarisi esit taban (kolay kosul unutulmaz), yarisi uretilen deneyimle orantili (odak
        # ornekleme ogrenmeye yansir). Her grubun kotasinin `fresh` kadari EN SON gelenler (sirali), kalani
        # sirali kisimdan dusenlerin rezervuaridir. "esit" = D34 davranisi (degismedi).
        if mode not in ("esit", "oranli"):
            raise ValueError(f"replay mode: {mode}")
        self.mode, self.fresh_share = mode, float(fresh)
        self.fresh: Dict[str, collections.deque] = {}
        self.old_seen: Dict[str, int] = {}
        self.total_seen = 0

    def __len__(self) -> int:
        return self.total

    def _append_oranli(self, t: Transition, key: str) -> None:
        f = self.fresh.setdefault(key, collections.deque())
        r = self.buckets.setdefault(key, [])
        self.seen[key] = self.seen.get(key, 0) + 1
        self.total_seen += 1
        q = self.capacity * (0.5 / len(self.fresh) + 0.5 * self.seen[key] / self.total_seen)
        qf = max(1, int(q * self.fresh_share))
        qr = max(0, int(q) - qf)
        f.append(t)
        self.total += 1
        while len(f) > qf:                               # siralidan dusen -> rezervuar adayi
            old = f.popleft()
            self.total -= 1
            self.old_seen[key] = self.old_seen.get(key, 0) + 1
            if len(r) < qr:
                r.append(old)
                self.total += 1
            elif qr > 0:
                j = self.rng.randrange(self.old_seen[key])
                if j < len(r):
                    r[j] = old
        while len(r) > qr:                               # kota kuculduyse rastgele at
            j = self.rng.randrange(len(r))
            r[j] = r[-1]
            r.pop()
            self.total -= 1

    def append(self, t: Transition, key: str = "") -> None:
        if self.mode == "oranli":
            self._append_oranli(t, key)
            return
        b = self.buckets.setdefault(key, [])
        self.seen[key] = self.seen.get(key, 0) + 1
        if self.total < self.capacity:
            b.append(t)
            self.total += 1
            return
        quota = self.capacity // len(self.buckets)
        if len(b) < quota:
            big = max(self.buckets, key=lambda k: len(self.buckets[k]))
            bb = self.buckets[big]
            j = self.rng.randrange(len(bb))
            bb[j] = bb[-1]
            bb.pop()
            b.append(t)
        else:
            j = self.rng.randrange(self.seen[key])
            if j < len(b):
                b[j] = t

    def sample(self, n: int, rng: random.Random) -> List[Transition]:
        if self.mode == "oranli":
            keys = [k for k in self.fresh if self.fresh[k] or self.buckets[k]]
            cum = list(itertools.accumulate(len(self.fresh[k]) + len(self.buckets[k]) for k in keys))
            out = []
            for _ in range(n):
                i = rng.randrange(cum[-1])
                g = bisect.bisect_right(cum, i)
                i -= cum[g - 1] if g else 0
                f = self.fresh[keys[g]]
                out.append(f[i] if i < len(f) else self.buckets[keys[g]][i - len(f)])
            return out
        keys = [k for k in self.buckets if self.buckets[k]]
        cum = list(itertools.accumulate(len(self.buckets[k]) for k in keys))
        out = []
        for _ in range(n):
            i = rng.randrange(cum[-1])
            g = bisect.bisect_right(cum, i)
            out.append(self.buckets[keys[g]][i - (cum[g - 1] if g else 0)])
        return out

    def sizes(self) -> Dict[str, int]:
        if self.mode == "oranli":
            return {k: len(self.fresh[k]) + len(self.buckets[k]) for k in self.fresh}
        return {k: len(v) for k, v in self.buckets.items()}


def _pad(arrs: Sequence[Optional[np.ndarray]], dim: int) -> Tuple[np.ndarray, np.ndarray]:
    """Degisken uzunluklu (S_i, dim) dizileri -> (B, Smax, dim) ve maske (B, Smax)."""
    b = len(arrs)
    smax = max([a.shape[0] for a in arrs if a is not None] + [1])
    x = np.zeros((b, smax, dim), np.float32)
    m = np.zeros((b, smax), bool)
    for i, a in enumerate(arrs):
        if a is None or a.shape[0] == 0:
            continue
        x[i, : a.shape[0]] = a
        m[i, : a.shape[0]] = True
    return x, m


def collate(batch: Sequence[Transition], cfg: AgentConfig):
    b = len(batch)
    obs = np.stack([t.obs for t in batch]).astype(np.float32)
    gset, gmask = _pad([t.gset for t in batch], GOAL_SET_DIM)
    uset, umask = _pad([t.uset for t in batch], UAV_SET_DIM)
    cands, cmask = _pad([t.cands for t in batch], cfg.cand_dim)
    actions = np.array([t.action for t in batch], np.int64)
    rewards = np.stack([t.reward for t in batch]).astype(np.float32)
    disc = np.array([t.discount for t in batch], np.float32)
    live = [not (t.done or t.next_obs is None or t.next_cands is None) for t in batch]
    dones = np.array([0.0 if l else 1.0 for l in live], np.float32)
    nobs = np.zeros((b, cfg.obs_dim), np.float32)
    for i, t in enumerate(batch):
        if live[i]:
            nobs[i] = t.next_obs
    ngset, ngmask = _pad([t.next_gset if l else None for t, l in zip(batch, live)], GOAL_SET_DIM)
    nuset, numask = _pad([t.next_uset if l else None for t, l in zip(batch, live)], UAV_SET_DIM)
    ncands, nmask = _pad([t.next_cands if l else None for t, l in zip(batch, live)], cfg.cand_dim)
    nmask[~np.array(live), 0] = True     # kukla aday; (1 - done) ile sifirlanir
    return tuple(torch.as_tensor(x) for x in (
        obs, gset, gmask, uset, umask, cands, actions, rewards, disc, dones,
        nobs, ngset, ngmask, nuset, numask, ncands, nmask))


# ====================================================================== #
# Ogrenici                                                               #
# ====================================================================== #

class Learner:
    """Online + hedef ag + optimizer. Yerel (kosul ici) ve global ogrenmede ayni."""

    def __init__(self, cfg: AgentConfig, seed: Optional[int] = None) -> None:
        if seed is not None:
            torch.manual_seed(seed)
        self.cfg = cfg
        self.online = DecomposedQNet(cfg)
        self.target = copy.deepcopy(self.online)
        for p in self.target.parameters():
            p.requires_grad_(False)
        self.optimizer = torch.optim.AdamW(self.online.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
        self.updates = 0
        self.last_loss: Optional[float] = None
        self.last_loss_comp: Optional[np.ndarray] = None

    @torch.no_grad()
    def q_flat(self, obs: np.ndarray, gset: np.ndarray, uset: np.ndarray, cands: np.ndarray,
               owner_row: np.ndarray) -> np.ndarray:
        """Bir adimdaki tum drone'lar: obs (K,O), gset (K,P,Fg), uset (K,U,Fu) esit boyutlu."""
        k = obs.shape[0]
        gmask = np.ones((k, gset.shape[1]), bool)
        umask = np.ones((k, uset.shape[1]), bool)
        q = self.online.forward_flat(torch.as_tensor(obs), torch.as_tensor(gset), torch.as_tensor(gmask),
                                     torch.as_tensor(uset), torch.as_tensor(umask),
                                     torch.as_tensor(cands), torch.as_tensor(owner_row))
        return q.numpy().astype(np.float64)

    def train_batch(self, batch: Sequence[Transition]) -> float:
        cfg = self.cfg
        (obs, gset, gmask, uset, umask, cands, actions, rewards, disc, dones,
         nobs, ngset, ngmask, nuset, numask, ncands, nmask) = collate(batch, cfg)
        q = self.online(obs, gset, gmask, uset, umask, cands)              # (B,C,K)
        idx = actions.view(-1, 1, 1).expand(-1, 1, N_COMP)
        q_a = q.gather(1, idx).squeeze(1)                                  # (B,K)
        with torch.no_grad():
            nq_online = self.online(nobs, ngset, ngmask, nuset, numask, ncands).sum(-1)
            nq_online = nq_online.masked_fill(~nmask, float("-inf"))
            a_star = nq_online.argmax(dim=1)                               # toplam Q'ya gore (D8)
            nq_t = self.target(nobs, ngset, ngmask, nuset, numask, ncands)
            nq = nq_t.gather(1, a_star.view(-1, 1, 1).expand(-1, 1, N_COMP)).squeeze(1)
            y = rewards + (disc * (1.0 - dones)).unsqueeze(1) * nq
        el = F.smooth_l1_loss(q_a, y, reduction="none")                     # (B,K)
        dd = float(getattr(cfg, "disc_huber_delta", 1.0))
        if dd != 1.0:                                                       # D64: yalniz kopma bileseni
            ci = COMPONENTS.index("disconnect")
            hub = F.huber_loss(q_a[:, ci], y[:, ci], delta=dd, reduction="none")
            el = torch.cat([el[:, :ci], hub.unsqueeze(1), el[:, ci + 1:]], dim=1)
        per = el.mean(0)                                                    # bilesen basina
        loss = per.sum()
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), cfg.grad_clip)
        self.optimizer.step()
        with torch.no_grad():
            for p, tp in zip(self.online.parameters(), self.target.parameters()):
                tp.mul_(1.0 - cfg.tau).add_(p, alpha=cfg.tau)
        self.updates += 1
        self.last_loss = float(loss.item())
        self.last_loss_comp = per.detach().numpy()
        return self.last_loss

    # ------------------------------------------------------------------ #
    def state(self) -> Dict:
        return {
            "config": self.cfg.to_dict(),
            "online": self.online.state_dict(),
            "target": self.target.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "updates": self.updates,
        }

    def load_state(self, payload: Dict, with_optimizer: bool = True) -> None:
        cfg = AgentConfig.from_dict(payload["config"])
        if cfg != self.cfg:
            raise ValueError(f"Kayit yapilandirmasi farkli: {cfg} != {self.cfg}")
        self.online.load_state_dict(payload["online"])
        self.target.load_state_dict(payload["target"])
        if with_optimizer and "optimizer" in payload:
            self.optimizer.load_state_dict(payload["optimizer"])
        self.updates = int(payload.get("updates", 0))

    def copy_weights_from(self, other: "Learner") -> None:
        self.online.load_state_dict(other.online.state_dict())
        self.target.load_state_dict(other.target.state_dict())


def save_checkpoint(path: str, learner: Learner, extra: Optional[Dict] = None,
                    with_optimizer: bool = True) -> None:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    payload = learner.state()
    if not with_optimizer:
        payload.pop("optimizer", None)
    payload["observation_version"] = OBSERVATION_VERSION
    payload["extra"] = extra or {}
    tmp = path + ".tmp"
    torch.save(payload, tmp)
    os.replace(tmp, path)


def load_checkpoint(path: str, with_optimizer: bool = True) -> Tuple[Learner, Dict]:
    payload = torch.load(path, map_location="cpu", weights_only=False)
    if payload.get("observation_version") != OBSERVATION_VERSION:
        raise ValueError(f"Gozlem surumu uyumsuz: {payload.get('observation_version')}")
    learner = Learner(AgentConfig.from_dict(payload["config"]))
    learner.load_state(payload, with_optimizer=with_optimizer)
    return learner, payload.get("extra", {})


def widen_learner(old: Learner, new_cfg: AgentConfig) -> Learner:
    """D34: islevi koruyan genisletme (Net2Net, Chen ve ark. 2016).

    Yeni gozlem sutunlari (zincir oznitelikleri) gozlem vektorunun SONUNA eklenir; ilk
    katmanda bu sutunlarin agirliklari SIFIR baslatilir. Boylece genisletilmis ag, her
    girdide eski agla ayni Q degerlerini uretir; yeni bilgiyi kullanmayi egitimle ogrenir.
    Online, hedef ag ve AdamW momentleri (yeni sutunlar icin sifir) tasinir.
    Yalnizca gozlem boyutu ve agirlik tasimayan alanlar (odul, n-step) farkli olabilir."""
    struct = ("hidden", "head_hidden", "enc_layers", "head_layers", "set_hidden", "set_layers",
              "k_uavs", "k_goals")
    for f in struct:
        if getattr(old.cfg, f) != getattr(new_cfg, f):
            raise ValueError(f"Genisletme: yapisal alan farkli: {f}")
    O_old, O_new = old.cfg.obs_dim, new_cfg.obs_dim
    extra = O_new - O_old
    if extra < 0:
        raise ValueError("Genisletme: gozlem kuculemez")
    key = "obs_enc.0.weight"
    ckey = "cand_enc.0.weight"                      # aday sutunlari da SONA eklenir (D53-D56)
    c_extra = new_cfg.cand_dim - old.cfg.cand_dim
    if c_extra < 0:
        raise ValueError("Genisletme: aday kuculemez")
    new = Learner(new_cfg)

    def pad(v: torch.Tensor) -> torch.Tensor:
        w = torch.zeros((v.shape[0], v.shape[1] + extra), dtype=v.dtype)
        w[:, :O_old] = v[:, :O_old]
        w[:, O_old + extra:] = v[:, O_old:]
        return w

    def cpad(v: torch.Tensor) -> torch.Tensor:
        w = torch.zeros((v.shape[0], v.shape[1] + c_extra), dtype=v.dtype)
        w[:, :v.shape[1]] = v
        return w

    for src, dst in ((old.online, new.online), (old.target, new.target)):
        sd = src.state_dict()
        nsd = dst.state_dict()
        for k, v in sd.items():
            if nsd[k].shape == v.shape:
                nsd[k] = v.clone()
            elif k == key:
                nsd[k] = pad(v)
            elif k == ckey:
                nsd[k] = cpad(v)
            else:
                raise ValueError(f"Genisletme: beklenmeyen sekil {k}")
        dst.load_state_dict(nsd)
    # AdamW durumu: parametre sirasi iki agda ayni
    names = [n for n, _ in old.online.named_parameters()]
    osd = old.optimizer.state_dict()
    for i, st in osd["state"].items():
        if names[i] in (key, ckey):
            for m in ("exp_avg", "exp_avg_sq"):
                if m in st and st[m].shape != dict(new.online.named_parameters())[names[i]].shape:
                    st[m] = pad(st[m]) if names[i] == key else cpad(st[m])
    new.optimizer.load_state_dict(osd)
    new.updates = old.updates
    return new

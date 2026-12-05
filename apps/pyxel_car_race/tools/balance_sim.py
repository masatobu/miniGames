"""ゲームバランス（requirements.md 3.10）をシミュレーションで確認する。

使い方（pyxel_car_race/ で実行）:
    myenv/bin/python tools/balance_sim.py [レース数]

GameCore を、描画なし（PyxelView を差し替え）・保存なしで直接動かし、
プレイヤーの部品の Lv ごとに、ランクごとの「3 位以内」「1 位」の割合を測る。
"""

import itertools
import os
import random
import sys
from multiprocessing import Pool
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from src import main  # noqa: E402  pylint: disable=C0413
from src.main import (  # noqa: E402  pylint: disable=C0413
    INITIAL_MONEY,
    LEVEL_STEP_SCALE,
    MAX_LEVEL,
    OLD_MAX_STEPS,
    PLAYER_LANE,
    STATE_RACING,
    GameCore,
    IView,
    upgrade_cost_for_level,
)


class _NullStore:
    def load(self):
        return None

    def save(self, data):
        pass


class _NullView(IView):
    def draw_rect(self, *a, **kw):
        pass

    draw_rectb = draw_circ = draw_circb = draw_line = draw_text = draw_image = draw_rect

    def mouse_click(self):
        return None


def run_races(levels, rank, races, seed=0):
    """部品の Lv（エンジン, 車体, タイヤ）でランクに races 回参加し、順位ごとの回数を返す"""
    counts = [0] * main.LANE_COUNT
    with patch.object(main.PyxelView, "create", staticmethod(_NullView)):
        core = GameCore(
            rng=random.Random(seed),
            com_rng=random.Random(seed + 1),
            drop_rng=random.Random(seed + 2),
            store=_NullStore(),
            ranks=main.RANKS,
        )
    for _ in range(races):
        core.part_levels = list(levels)
        core.state = main.STATE_WAITING
        core._reset_race()  # pylint: disable=W0212
        core.money = main.entry_fee(
            rank
        )  # 参加費を払える所持金（レースの結果には関わらない）
        core.join(rank)
        core.state = STATE_RACING
        while not core.is_finished():
            core._move_cars()  # pylint: disable=W0212
        counts[core.ranking().index(PLAYER_LANE)] += 1
    return counts


def rates(levels, rank, races, seed=0):
    """(3 位以内の割合, 1 位の割合)"""
    c = run_races(levels, rank, races, seed)
    return sum(c[:3]) / races, c[0] / races


def cost_of(levels):
    """Lv1 からその Lv にするまでの合計費用"""
    return sum(upgrade_cost_for_level(lv) for lv_to in levels for lv in range(1, lv_to))


def _job(args):
    levels, rank, races = args
    return levels, rank, rates(levels, rank, races)


# 探索する Lv。従来の Lv1〜Lv5 と同じ性能（m が 0・1・2・3・4）になる Lv。
# Lv99 までの全探索（99 の 3 乗通り）は現実的でないので、この 5 点の組み合わせだけを調べる
GRID_LEVELS = tuple(
    1 + round(old_steps / LEVEL_STEP_SCALE) for old_steps in range(OLD_MAX_STEPS + 1)
)


def all_levels():
    return list(itertools.product(GRID_LEVELS, repeat=3))


def table(rank, races, pool):
    jobs = [(lv, rank, races) for lv in all_levels()]
    return {lv: r for lv, _, r in pool.map(_job, jobs)}


def cheapest_steady(rank_table):
    """そのランクで 1 位になる割合が 70% 以上になる改造のうち、費用が最も安いもの（無ければ None）"""
    ok = [lv for lv, (_, win) in rank_table.items() if win >= 0.70]
    return min(ok, key=lambda lv: (cost_of(lv), -rank_table[lv][1])) if ok else None


def report(races=300):
    with Pool() as pool:
        t = {rank: table(rank, races, pool) for rank in range(len(main.RANKS))}
    start = (1, 1, 1)
    print(f"[1] 何も改造しない 初級 3位以内 {t[0][start][0]:.0%}（目標 <30%）")
    budget = [lv for lv in all_levels() if cost_of(lv) <= INITIAL_MONEY]
    best = max(budget, key=lambda lv: t[0][lv][0])
    print(
        f"[2] 1000 を全て改造 初級 3位以内（最良 {best}）{t[0][best][0]:.0%}（目標 40〜60%）"
    )
    for rank, nxt in ((0, 1), (1, 2)):
        cheap = cheapest_steady(t[rank])
        if cheap is None:
            print(f"[{rank + 3}] ランク{rank}で 1 位 70% 以上の改造が無い")
            continue
        print(
            f"[{rank + 3}] ランク{rank}で 1 位 {t[rank][cheap][1]:.0%} の最安 {cheap}(費用 {cost_of(cheap)})"
            f" → ランク{nxt} 3位以内 {t[nxt][cheap][0]:.0%}"
            f"（目標 {'40〜60%' if nxt == 1 else '20% 未満'}）"
        )
    full = (MAX_LEVEL,) * 3
    print(f"[5] 全て Lv{MAX_LEVEL} 上級 1 位 {t[2][full][1]:.0%}（目標 5〜15%）")


def apply_overrides():
    """環境変数でパラメータを差し替える（調整の試行用）。
    COM_RANGES="0.9,1.1;1.0,1.2;1.1,1.3"  COM_DROPS="0.005,0.005,0.005"
    賞金は差し替えない（main.RANKS のまま）"""
    ranges = os.environ.get("COM_RANGES")
    if ranges:
        pairs = [tuple(float(v) for v in r.split(",")) for r in ranges.split(";")]
        main.RANKS = tuple(
            rank._replace(com_range=pair) for rank, pair in zip(main.RANKS, pairs)
        )
    drops = os.environ.get("COM_DROPS")
    if drops:
        main.COM_DROP_BY_RANK = tuple(float(v) for v in drops.split(","))


if __name__ == "__main__":
    apply_overrides()
    report(int(sys.argv[1]) if len(sys.argv) > 1 else 300)

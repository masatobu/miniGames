"""要件 3.10 のゲームバランスの目標を、固定シードのシミュレーションで確認する。

シミュレーションは tools/balance_sim.py（GameCore を描画なしで直接動かす）。
改造の組み合わせ（エンジン, 車体, タイヤ の Lv）は、balance_sim.py の全探索で選ばれたもの。
パラメータを変えたら、`myenv/bin/python tools/balance_sim.py` で選び直して、ここを更新する。
"""

import unittest

from src.main import INITIAL_MONEY
from tools.balance_sim import cost_of, rates

RACES = 600  # 状況ごとのレース数（シードを固定しているので、結果は毎回同じ）
ABOUT_HALF = (0.40, 0.60)  # 「約 50%」
ABOUT_ONE_IN_TEN = (0.05, 0.15)  # 「約 10%」（10 回に 1 回ほど）
CONSTANT_WIN = 0.70  # 「コンスタントに 1 位」
SAMPLING_MARGIN = 0.05  # 600 回のレースの割合の誤差（標準偏差は最大 2%）への余裕

BEGINNER, INTERMEDIATE, ADVANCED = 0, 1, 2
INITIAL = (1, 1, 1)  # 何も改造しない
# 改造の組み合わせ（エンジン, 車体, タイヤ）の Lv は、従来の Lv1〜Lv5 と同じ性能になる Lv に置き換えた
# （従来の Lv2・3・4・5 → Lv26・50・75・99。m が 1・2・3・4 にほぼ等しい）
ALL_IN = (26, 26, 1)  # 所持金 1000 以内で、初級で最も 3 位以内に入りやすい改造
BEGINNER_STEADY = (26, 50, 26)  # 初級で 1 位が 70% 以上になる、最も安い改造
INTERMEDIATE_STEADY = (75, 75, 1)  # 中級で 1 位が 70% 以上になる、最も安い改造
MAXED = (99, 99, 99)  # 全ての部品が Lv99（性能は従来の Lv5 と同じ）


class TestBalanceTargets(unittest.TestCase):
    def assert_about_half(self, rate):
        low, high = ABOUT_HALF
        self.assertTrue(
            low <= rate <= high, f"{rate:.1%} が {low:.0%}〜{high:.0%} の外"
        )

    def test_no_upgrade_mostly_loses_in_beginner(self):
        """FR1.1 何も改造しないと、初級で 3 位以内に入る割合が 30% 未満"""
        top3, _ = rates(INITIAL, BEGINNER, RACES)
        self.assertLess(top3, 0.30)

    def test_spending_initial_money_is_about_half_in_beginner(self):
        """FR1.2 初期の所持金（1000）を改造に注ぎ込むと、初級で 3 位以内が約 50%"""
        self.assertLessEqual(cost_of(ALL_IN), INITIAL_MONEY)
        top3, _ = rates(ALL_IN, BEGINNER, RACES)
        self.assert_about_half(top3)

    def test_beginner_steady_winner_is_about_half_in_intermediate(self):
        """FR1.3 初級でコンスタントに 1 位になれる改造で、中級の 3 位以内が約 50%"""
        _, win = rates(BEGINNER_STEADY, BEGINNER, RACES)
        self.assertGreaterEqual(win, CONSTANT_WIN - SAMPLING_MARGIN)
        top3, _ = rates(BEGINNER_STEADY, INTERMEDIATE, RACES)
        self.assert_about_half(top3)

    def test_intermediate_steady_winner_rarely_places_in_advanced(self):
        """FR1.4 中級でコンスタントに 1 位になれる改造では、上級の 3 位以内が 20% 未満"""
        _, win = rates(INTERMEDIATE_STEADY, INTERMEDIATE, RACES)
        self.assertGreaterEqual(win, CONSTANT_WIN - SAMPLING_MARGIN)
        top3, _ = rates(INTERMEDIATE_STEADY, ADVANCED, RACES)
        self.assertLess(top3, 0.20)

    def test_maxed_car_wins_about_one_in_ten_in_advanced(self):
        """FR1.5 全ての部品を Lv99 にすると、上級で 1 位になる割合が約 10%（5〜15%）"""
        _, win = rates(MAXED, ADVANCED, RACES)
        low, high = ABOUT_ONE_IN_TEN
        self.assertTrue(low <= win <= high, f"{win:.1%} が {low:.0%}〜{high:.0%} の外")


if __name__ == "__main__":
    unittest.main()

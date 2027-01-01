import unittest

from src.scroll import Scroll


def frames(scroll):
    """到着するまでの advance() の回数"""
    count = 1
    while not scroll.advance():
        count += 1
    return count


class TestScroll(unittest.TestCase):
    """移動中の視界の中心と、移動時間（要件 §2.3）"""

    def test_the_time_grows_with_the_distance(self):
        """距離 100 は 100 / 4 = 25 フレーム、距離 (90, 120) = 150 は切り上げて 38"""
        self.assertEqual(100 // 4, frames(Scroll("A", (0, 0), (100, 0))))
        self.assertEqual(38, frames(Scroll("A", (10, 10), (100, 130))))

    def test_a_near_move_takes_the_minimum_time(self):
        self.assertEqual(8, frames(Scroll("A", (0, 0), (14, 0))))

    def test_a_far_move_takes_the_maximum_time(self):
        self.assertEqual(60, frames(Scroll("A", (0, 0), (900, 0))))

    def test_the_center_moves_from_the_start_to_the_end_at_a_constant_speed(self):
        """距離 100 を 25 フレーム。1 フレームに 4 進む"""
        scroll = Scroll("A", (10.5, 20.0), (110.5, 20.0))
        centers = [scroll.center]
        for _ in range(25):
            scroll.advance()
            centers.append(scroll.center)
        self.assertEqual([(10.5 + 4 * step, 20.0) for step in range(26)], centers)

    def test_the_center_is_shifted_by_whole_pixels(self):
        """ノード同士の相対位置が揺れないように、出発地からのずれは整数にする"""
        scroll = Scroll("A", (0.25, 0.75), (10.25, 30.75))
        scroll.advance()  # 8 フレーム中の 1
        self.assertEqual((0.25 + round(10 / 8), 0.75 + round(30 / 8)), scroll.center)

    def test_it_keeps_the_destination_word(self):
        self.assertEqual("US", Scroll("US", (0, 0), (1, 1)).word)

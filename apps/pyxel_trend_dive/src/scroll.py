"""移動先までのスクロール。画面と Pyxel に依存しない。

座標は配置の座標（1 = 1 画素）で、時間はフレーム数（30 fps）。
"""

from math import ceil, dist

SPEED = 4  # 1 フレームに進む画素
MIN_FRAMES, MAX_FRAMES = 8, 60  # 移動時間の下限と上限


class Scroll:
    """start（今の語の座標）から end（移動先 word の座標）へ、一定の速度で中心を動かす"""

    def __init__(self, word, start, end):
        self.word = word
        self._start = start
        self._shift = (end[0] - start[0], end[1] - start[1])
        frames = ceil(dist(start, end) / SPEED)
        self._frames = min(max(frames, MIN_FRAMES), MAX_FRAMES)
        self._elapsed = 0

    def advance(self):
        """1 フレーム進めて、到着したら True"""
        self._elapsed += 1
        return self._elapsed >= self._frames

    @property
    def center(self):
        """視界の中心。ノード同士の相対位置が揺れないように、整数画素だけずらす"""
        rate = self._elapsed / self._frames
        return tuple(
            begin + round(shift * rate)
            for begin, shift in zip(self._start, self._shift)
        )

"""1 回のプレイで変わる情報と、移動のルール。画面と Pyxel に依存しない。

起動時に作ったマップ（エッジ）は読むだけで、変えない。
"""

from math import dist
from random import choice

try:
    from field_of_view import neighbors  # パッケージ版は src/ が起点
except ImportError:
    from src.field_of_view import neighbors


def reachable(edges, start):
    """start からエッジをたどって届く語（start は含まない）"""
    found, frontier = {start}, [start]
    while frontier:
        new = neighbors(edges, frontier.pop()) - found
        found |= new
        frontier.extend(new)
    return found - {start}


def choose_goal(start, nodes, edges, pick=choice):
    """start から届く語のうち、タイトルの記事数（nodes）が最も少ない語から 1 つ選ぶ。

    1 回の移動で届く語は、ほかに候補があれば除く。
    """
    targets = reachable(edges, start)
    counts = {word: count for word, count in nodes if word in targets}
    fewest = min(counts.values())
    candidates = [word for word, count in counts.items() if count == fewest]
    near = neighbors(edges, start)
    return pick([word for word in candidates if word not in near] or candidates)


class Play:
    """現在地、移動済みの語、ゴールの語。ゴールが None なら閲覧モード"""

    def __init__(self, start, edges, goal):
        self._edges = edges
        self.goal = goal
        self.current = start
        self.visited = {start}

    def candidates(self):
        """現在地とつながる語。ゲームモードは、まだ移動していない語だけ"""
        linked = neighbors(self._edges, self.current)
        return linked if self.goal is None else linked - self.visited

    def is_clear(self):
        """ゴールの語に着いたか"""
        return self.current == self.goal

    def is_complete(self):
        """閲覧モードで、現在地からたどれる全ての語に到達したか"""
        return (
            self.goal is None and reachable(self._edges, self.current) <= self.visited
        )

    def is_over(self):
        """ゴールの前に、移動先の候補が視界の外も含めて無くなったか"""
        return not self.is_clear() and not self.candidates()

    def move(self, word):
        """word が候補なら移動して True。候補でないか、クリアの後は何も変えない"""
        if self.is_clear() or word not in self.candidates():
            return False
        self.current = word
        self.visited.add(word)
        return True


def nearest(targets, point, radius):
    """{語: 座標} のうち、point から radius 以内で最も近い語（同じ距離は語の順）"""
    near = [(dist(at, point), word) for word, at in targets.items()]
    return min((pair for pair in near if pair[0] <= radius), default=(None, None))[1]

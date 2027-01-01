"""共起記事数をもとに、重み付きバネモデルでノードを二次元に配置する。

座標は画面と切り離した座標系で持つ（原点は中心の付近）。乱数は使わないので、
同じエッジからは同じ配置になる。
"""

from itertools import combinations
from math import cos, hypot, inf, log2, pi, sin

MIN_DISTANCE = 14.0  # ノード同士の最小の距離
EDGE_CLEARANCE = 6.0  # 無関係なエッジの線分から離す距離

# バネ。共起記事数が多いほど、目標距離を短く、強さを強くする
LONGEST, SHORTEST = 160.0, 40.0  # 目標距離（記事数の最少、最多）
WEAKEST, STRONGEST = 0.05, 0.5  # バネの強さ（記事数の最少、最多）
SKEW = 0.6  # 記事数の対数の位置（0〜1）にかける指数

REPULSION = 250.0  # 反発力。REPULSION / 距離
REPULSION_RANGE = inf  # 反発力が届く距離
GRAVITY = 0.3  # 中心への力
DAMPING = 0.8  # 速度の減衰率
TIME_STEP = 0.3  # 1 回の反復で、力を速度に足す割合
MAX_MOVE = 10.0  # 1 回の反復で動かす上限
MAX_ITERATIONS = 1500  # 力の計算の上限
SETTLED_MOVE = 0.1  # どのノードも、移動と力がこれより小さければ、力の計算を終える
TYPICAL_ITERATIONS = 250  # 進み具合の前半（50%）にあてる、力の計算の回数の目安

# 仕上げ。エッジに近いノードを、周りの候補の位置へずらす
NUDGE_PASSES = 4  # 全ノードを順に調べる回数
NUDGE_RADII = (3.0, 7.0, 12.0, 20.0, 30.0, 44.0)  # 近い候補から調べる
NUDGE_DIRECTIONS = 12
SETTLE_LIMIT = 100  # 押し離す回数の上限


def springs(edges):
    """[(語, 語, 共起記事数)] を、[(語, 語, 目標距離, 強さ)] にする"""
    logs = [log2(1 + articles) for *_, articles in edges]
    low, high = min(logs, default=0.0), max(logs, default=0.0)
    result = []
    for (first, second, _), value in zip(edges, logs):
        # すべて同じ記事数なら、中間の強さにする
        weight = ((value - low) / (high - low)) ** SKEW if high > low else 0.5
        length = LONGEST - (LONGEST - SHORTEST) * weight
        stiffness = WEAKEST + (STRONGEST - WEAKEST) * weight
        result.append((first, second, length, stiffness))
    return result


def segment_offset(point, start, end):
    """線分から点までの (距離, 単位ベクトル)。点が線上なら、ベクトルは線分の法線"""
    dx, dy = end[0] - start[0], end[1] - start[1]
    x, y = point[0] - start[0], point[1] - start[1]
    squared = dx * dx + dy * dy
    if squared:
        ratio = min(max((x * dx + y * dy) / squared, 0.0), 1.0)
        x, y = x - ratio * dx, y - ratio * dy
    distance = hypot(x, y)
    if distance > 1e-9:
        return distance, (x / distance, y / distance)
    length = hypot(dx, dy)
    return 0.0, (-dy / length, dx / length) if length else (1.0, 0.0)


class ForceLayout:
    """エッジを持つノードの配置。step() で少しずつ進め、done になったら完成。

    力の計算（安定するか、上限の回数まで）、重なりの解消、エッジに近いノードを
    1 回に 1 つずつずらす仕上げ、の順に進める。
    """

    def __init__(self, edges):
        self._springs = springs(edges)
        words = sorted({word for first, second, _ in edges for word in (first, second)})
        # 語の順に円周へ並べて始める
        radius = MIN_DISTANCE * len(words) / (2 * pi) + MIN_DISTANCE
        self.positions = {
            word: (
                radius * cos(2 * pi * i / len(words)),
                radius * sin(2 * pi * i / len(words)),
            )
            for i, word in enumerate(words)
        }
        self._velocities = dict.fromkeys(words, (0.0, 0.0))
        # 力の計算の回数の上限 + 重なりの解消 + ずらす回数 + 最後の重なりの解消
        self._total = MAX_ITERATIONS + NUDGE_PASSES * len(words) + 2
        self._iteration = 0 if edges else self._total

    @property
    def done(self):
        return self._iteration >= self._total

    @property
    def progress(self):
        """進み具合（%）。前半は力の計算、後半は仕上げ。戻らず 100 で終わる"""
        if self.done:
            return 100
        if self._iteration < MAX_ITERATIONS:
            return min(self._iteration, TYPICAL_ITERATIONS) * 50 // TYPICAL_ITERATIONS
        rest = self._total - MAX_ITERATIONS
        return 50 + (self._iteration - MAX_ITERATIONS) * 50 // rest

    def step(self, iterations):
        for _ in range(iterations):
            if self.done:
                return
            if self._iteration < MAX_ITERATIONS:
                if self._simulate() < SETTLED_MOVE:
                    self._iteration = MAX_ITERATIONS
                    continue
            elif MAX_ITERATIONS < self._iteration < self._total - 1:
                words = list(self.positions)
                self.nudge(words[(self._iteration - MAX_ITERATIONS - 1) % len(words)])
            else:
                self._settle()
            self._iteration += 1

    def _simulate(self):
        """反発力、バネの力、中心への力で 1 回動かして、残る動きの大きさを返す"""
        forces = {
            word: [-GRAVITY * x, -GRAVITY * y]
            for word, (x, y) in self.positions.items()
        }
        for first, second in combinations(self.positions, 2):
            distance, unit = self._between(first, second)
            if distance < REPULSION_RANGE:
                push = -REPULSION / max(distance, 1.0)
                self._apply(forces, first, second, unit, push)
        for first, second, length, stiffness in self._springs:
            distance, unit = self._between(first, second)
            self._apply(forces, first, second, unit, stiffness * (distance - length))
        return max(self._accelerate(word, force) for word, force in forces.items())

    def _accelerate(self, word, force):
        """力を速度に足して、減衰させた速度で動かす。

        移動量と、力が次に加える移動量の大きいほうを返す。振動の折り返しで
        速度が小さくなっても、力が残る間は安定としない。
        """
        x, y = (
            DAMPING * speed + TIME_STEP * part
            for speed, part in zip(self._velocities[word], force)
        )
        size = hypot(x, y)
        if size > MAX_MOVE:
            x, y, size = x * MAX_MOVE / size, y * MAX_MOVE / size, MAX_MOVE
        self._velocities[word] = (x, y)
        self._move(word, x, y)
        return max(size, TIME_STEP * hypot(*force))

    def nudge(self, word):
        """エッジに近すぎる箇所が減る位置が周りにあれば、word を動かす"""
        x, y = self.positions[word]
        fewest = self._crowding(word, (x, y), inf)
        for radius in NUDGE_RADII:
            for turn in range(NUDGE_DIRECTIONS):
                if not fewest:
                    return
                angle = 2 * pi * turn / NUDGE_DIRECTIONS
                point = (x + radius * cos(angle), y + radius * sin(angle))
                count = self._crowding(word, point, fewest)
                if count < fewest:
                    fewest, self.positions[word] = count, point

    def _crowding(self, word, point, limit):
        """word を point に置いたときの、エッジとノードが近すぎる箇所の数。

        word が、無関係なエッジに近い箇所と、word のエッジが他のノードに近い箇所を
        数える。ほかのノードと重なる位置と、limit 以上になる位置は inf にする。
        """
        others = [other for name, other in self.positions.items() if name != word]
        if any(hypot(a - point[0], b - point[1]) < MIN_DISTANCE for a, b in others):
            return inf
        count = 0
        for first, second, *_ in self._springs:
            if word in (first, second):
                end = second if word == first else first
                count += sum(
                    self._is_near(other, point, self.positions[end])
                    for name, other in self.positions.items()
                    if name not in (word, end)
                )
            else:
                count += self._is_near(
                    point, self.positions[first], self.positions[second]
                )
            if count >= limit:
                return inf
        return count

    @staticmethod
    def _is_near(point, start, end):
        return segment_offset(point, start, end)[0] < EDGE_CLEARANCE

    def separate(self):
        """最小の距離より近い組を押し離す。押し離した組があれば True"""
        moved = False
        for first, second in combinations(self.positions, 2):
            distance, (x, y) = self._between(first, second)
            if distance >= MIN_DISTANCE:
                continue
            moved = True
            push = (MIN_DISTANCE - distance) / 2 + 0.01
            self._move(first, -x * push, -y * push)
            self._move(second, x * push, y * push)
        return moved

    def _settle(self):
        """最小の距離を保証する。押し離しきれないときは、全体を広げる"""
        for _ in range(SETTLE_LIMIT):
            if not self.separate():
                return
        nearest = min(
            self._between(first, second)[0]
            for first, second in combinations(self.positions, 2)
        )
        if 0 < nearest < MIN_DISTANCE:
            scale = MIN_DISTANCE / nearest
            self.positions = {
                word: (x * scale, y * scale) for word, (x, y) in self.positions.items()
            }

    def _between(self, first, second):
        """(距離, first から second への単位ベクトル)"""
        (ax, ay), (bx, by) = self.positions[first], self.positions[second]
        distance = hypot(bx - ax, by - ay)
        if distance < 1e-9:
            return 0.0, (1.0, 0.0)
        return distance, ((bx - ax) / distance, (by - ay) / distance)

    @staticmethod
    def _apply(forces, first, second, unit, pull):
        """pull が正なら引き合い、負なら反発する"""
        x, y = unit[0] * pull, unit[1] * pull
        forces[first][0] += x
        forces[first][1] += y
        forces[second][0] -= x
        forces[second][1] -= y

    def _move(self, word, x, y):
        px, py = self.positions[word]
        self.positions[word] = (px + x, py + y)

"""現在地の決定と、視界の中身の計算。画面と Pyxel に依存しない。

座標は、現在地を原点にした配置の座標。
"""

from collections import namedtuple
from functools import partial

# 道の種類
OPEN = "open"  # 現在地から移動できる道
OTHER = "other"  # 現在地を通らない道
INVALID = "invalid"  # 現在地以外の移動済みの語が端にある、無効な道
RETURN = "return"  # 現在地から移動済みの語へ、移動できる道（閲覧モード）

# points: 視界の中のノード {語: (x, y)}
# lines: 両端が視界の中にあるエッジ [(始点, 終点, 道の種類)]
# exits: 片端が視界の外のエッジ [(中の端点, 枠で切った点, 道の種類)]
View = namedtuple("View", "points lines exits")


def start_node(nodes, edges):
    """エッジを持つ語のうち、nodes（タイトルの記事数の多い順、同数は語の順）で最初の語"""
    linked = {word for first, second, _ in edges for word in (first, second)}
    return next((word for word, _ in nodes if word in linked), None)


def neighbors(edges, current):
    """current とエッジで直接つながる語"""
    return {
        second if first == current else first
        for first, second, _ in edges
        if current in (first, second)
    }


def cut_at_frame(start, end, half_width, half_height):
    """枠の中の start から外の end への線が、枠と交わる点"""
    ratios = [
        (limit if to > 0 else -limit, begin, to)
        for limit, begin, to in zip((half_width, half_height), start, end)
        if abs(to) > limit
    ]
    ratio = min((edge - begin) / (to - begin) for edge, begin, to in ratios)
    return tuple(begin + (to - begin) * ratio for begin, to in zip(start, end))


def road_kind(ends, current, passed, browse=False):
    """両端の語が ends の道の種類。passed は現在地以外の移動済みの語。

    ゲームモードは、片方でも passed なら無効な道。閲覧モード（browse）は、
    両端がともに移動済み（現在地を含む）の道だけを、戻れる道か無効な道にする。
    """
    passed_ends = passed.intersection(ends)
    if passed_ends:
        if not browse:
            return INVALID
        if current in ends:
            return RETURN
        if len(passed_ends) == len(ends):
            return INVALID
    return OPEN if current in ends else OTHER


def split_edges(edges, kind_of, offsets, points, frame):
    """エッジを、視界の中の線と、枠で切る出口に分ける。両端が外のエッジは捨てる"""
    lines, exits = [], []
    for first, second, _ in edges:
        kind = kind_of((first, second))
        if first in points and second in points:
            lines.append((points[first], points[second], kind))
        elif first in points or second in points:
            inside, outside = (first, second) if first in points else (second, first)
            start = points[inside]
            exits.append((start, cut_at_frame(start, offsets[outside], *frame), kind))
    return lines, exits


def look(
    positions,
    edges,
    current,
    half_width,
    half_height,
    *,
    center=None,
    visited=(),
    browse=False,
):
    """center（省くと current）を中心にした枠の中の視界。

    visited は移動済みの語、browse は閲覧モードか。視界の外の語の名前は、結果に含めない。
    """
    center_x, center_y = center or positions[current]
    offsets = {word: (x - center_x, y - center_y) for word, (x, y) in positions.items()}
    frame = (half_width, half_height)
    points = {
        word: (x, y)
        for word, (x, y) in offsets.items()
        if abs(x) <= half_width and abs(y) <= half_height
    }
    passed = set(visited) - {current}
    kind_of = partial(road_kind, current=current, passed=passed, browse=browse)
    return View(points, *split_edges(edges, kind_of, offsets, points, frame))

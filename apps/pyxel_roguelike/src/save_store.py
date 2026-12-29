"""保存データの読み書き（暗号化・バージョン・ネイティブ実行での無効化）。"""

import base64
import binascii
import hashlib
import json
import sys
from typing import Optional


def _is_int(value) -> bool:
    """整数か。bool は整数として扱わない。"""
    return isinstance(value, int) and not isinstance(value, bool)


def to_save_data(
    floor: int,
    hp: int,
    max_hp: int,
    potions: int,
    attack: int,
    level: int,
    exp: int,
    field: dict,
    terrain,
    rooms,
) -> dict:
    """階数・HP・最大 HP・所持数・攻撃力・レベル・経験値と、フロアの状態（field）・地形（terrain: 行の文字列のリスト）・
    部屋の配置（rooms: (x, y, 幅, 高さ) のリスト）から、保存用の辞書を作る。"""
    return {
        "floor": floor,
        "hp": hp,
        "max_hp": max_hp,
        "potions": potions,
        "attack": attack,
        "level": level,
        "exp": exp,
        "field": field,
        "terrain": list(terrain),
        "rooms": [list(room) for room in rooms],
    }


def _parse_terrain(value) -> Optional[list]:
    """地形の行（文字列のリスト）を検べる。1 行以上で、各行は 1 文字以上の文字列で、行の長さが揃う
    ときだけ、行のリストにする。使えない形なら None。"""
    if (
        not isinstance(value, list)
        or not value
        or not all(isinstance(row, str) and row for row in value)
        or len({len(row) for row in value}) != 1
    ):
        return None
    return list(value)


def _parse_rooms(value, terrain) -> Optional[list]:
    """部屋の配置（[x, y, 幅, 高さ] のリスト）を検べて、タプルのリストにする。幅と高さは 1 以上で、
    地形に収まること。使えない形なら None。"""
    if not isinstance(value, list):
        return None
    rooms = []
    for room in value:
        if (
            not isinstance(room, list)
            or len(room) != 4
            or not all(_is_int(v) for v in room)
        ):
            return None
        x, y, width, height = room
        if not (0 <= x < x + width <= len(terrain[0])) or not (
            0 <= y < y + height <= len(terrain)
        ):
            return None
        rooms.append((x, y, width, height))
    return rooms


def _parse_layout(data) -> Optional[tuple]:
    """地形の行と部屋の配置を (terrain, rooms) にする。どちらかが使えなければ None。"""
    terrain = _parse_terrain(data.get("terrain"))
    if terrain is None:
        return None
    rooms = _parse_rooms(data.get("rooms"), terrain)
    return None if rooms is None else (terrain, rooms)


def _parse_visited(values, room_count) -> Optional[dict]:
    """検べ済みの敵の一覧から、{マス: 到達した部屋の番号の集合} を作る。使えなければ None。"""
    visited = {}
    for value in values:
        rooms = value.get("visited")
        if not isinstance(rooms, list) or not all(
            _is_int(index) and 0 <= index < room_count for index in rooms
        ):
            return None
        visited[tuple(value["pos"])] = set(rooms)
    return visited


def _parse_pos(value, floor_map) -> Optional[tuple]:
    """[x, y] を (x, y) にする。床のマスでなければ None。"""
    if (
        not isinstance(value, list)
        or len(value) != 2
        or not all(_is_int(v) for v in value)
        or not floor_map.is_floor(*value)
    ):
        return None
    return tuple(value)


def _parse_pos_list(values, floor_map) -> Optional[list]:
    if not isinstance(values, list):
        return None
    parsed = [_parse_pos(value, floor_map) for value in values]
    return None if None in parsed else parsed


def _parse_enemies(values, floor_map) -> Optional[dict]:
    """[{"pos": [x, y], "hp": n}, ...] を {(x, y): n} にする。使えない形なら None。"""
    if not isinstance(values, list):
        return None
    enemies = {}
    for value in values:
        if not isinstance(value, dict):
            return None
        pos = _parse_pos(value.get("pos"), floor_map)
        hp = value.get("hp")
        if pos is None or not _is_int(hp) or hp <= 0:
            return None
        enemies[pos] = hp
    return enemies


def _parse_field(field, floor_map, room_count) -> Optional[dict]:
    """フロアの状態を検べて、使える形のときだけ、値の辞書にする。使えなければ None。"""
    if not isinstance(field, dict):
        return None
    player_pos = _parse_pos(field.get("player_pos"), floor_map)
    explored = _parse_pos_list(field.get("explored"), floor_map)
    enemies = _parse_enemies(field.get("enemies"), floor_map)
    potions = _parse_pos_list(field.get("potion_tiles"), floor_map)
    weapons = _parse_pos_list(field.get("weapon_tiles"), floor_map)
    if None in (player_pos, explored, enemies, potions, weapons):
        return None
    visited = _parse_visited(field["enemies"], room_count)
    if visited is None:
        return None
    return {
        "player_pos": player_pos,
        "explored": set(explored),
        "enemies": enemies,
        "visited": visited,
        "potion_tiles": set(potions),
        "weapon_tiles": set(weapons),
    }


def from_save_data(data, make_floor, required_exp) -> Optional[dict]:
    """保存用の辞書から、階数・HP・最大 HP・所持数・攻撃力・レベル・経験値・地形・フロアの状態（field）を復元する。

    make_floor(rows, rooms) は、保存した地形の行と部屋の配置から、地形（is_floor(x, y) を持つもの）を作る。
    作った地形は、結果の "floor_map" に入れ、フロアの状態は、その地形に対して検べる。
    required_exp(level) は、そのレベルの必要経験値を返す。
    復元できない値（辞書でない、キーが無い、整数でない、階数が 1 未満、
    HP が 1 以上最大 HP 以下でない、所持数が負、攻撃力が 1 未満、レベルが 1 未満、
    経験値が 0 以上かつ必要経験値未満でない、地形・部屋の配置が使えない形、
    フロアの状態が使えない形）は None。
    """
    if not isinstance(data, dict):
        return None
    keys = ("floor", "hp", "max_hp", "potions", "attack", "level", "exp")
    values = [data.get(key) for key in keys]
    if not all(_is_int(value) for value in values):
        return None
    floor, hp, max_hp, potions, attack, level, exp = values
    if not (
        floor >= 1
        and 1 <= hp <= max_hp
        and min(potions, attack - 1, level - 1) >= 0
        and 0 <= exp < required_exp(level)
    ):
        return None
    layout = _parse_layout(data)
    if layout is None:
        return None
    floor_map = make_floor(*layout)
    field = _parse_field(data.get("field"), floor_map, len(layout[1]))
    if field is None:
        return None
    return {
        "floor": floor,
        "hp": hp,
        "max_hp": max_hp,
        "potions": potions,
        "attack": attack,
        "level": level,
        "exp": exp,
        "terrain": layout[0],
        "floor_map": floor_map,
        "field": field,
    }


class SaveStore:
    """保存データの入出力を担う。

    入出力先は引数で差し替えられる。enabled が None のときは、
    ブラウザ版（emscripten）の実行のときだけ有効になる。
    保存・読み込みの失敗は例外にせず、戻り値（False／None）で伝える。
    """

    VERSION = 7  # 保存データの形式を変えたら上げる。古い版の保存データは読み込まない（互換は持たない）
    SECRET = "pyxel roguelike game secret"

    def __init__(
        self,
        load_path: str = "/load_data.txt",
        save_path: str = "/save_data.txt",
        enabled: Optional[bool] = None,
    ):
        self.load_path = load_path
        self.save_path = save_path
        self.enabled = enabled
        self._key = hashlib.sha256(self.SECRET.encode("utf-8")).digest()

    def is_enabled(self) -> bool:
        """保存が有効か。enabled が None のときはブラウザ版のときだけ有効。"""
        if self.enabled is None:
            return sys.platform == "emscripten"
        return self.enabled

    def save(self, data: dict) -> bool:
        """data にバージョンを付けて暗号化し保存する。成功なら True。

        無効のとき、または書き込みに失敗したときは、何も例外を出さず False。
        """
        if not self.is_enabled():
            return False
        try:
            text = self._encrypt(json.dumps({**data, "version": self.VERSION}))
            with open(self.save_path, "w", encoding="ascii") as f:
                f.write(text)
        except (OSError, TypeError, ValueError):
            return False
        return True

    def load(self) -> Optional[dict]:
        """保存データを読み込む。「無し」（無効・無い・壊れている・版違い）は None。"""
        if not self.is_enabled():
            return None
        try:
            with open(self.load_path, "r", encoding="ascii") as f:
                dump = json.loads(self._decrypt(f.read()))
        except (OSError, ValueError, binascii.Error):
            return None
        if not isinstance(dump, dict) or dump.get("version") != self.VERSION:
            return None
        del dump["version"]
        return dump

    def _xor(self, data: bytes) -> bytes:
        return bytes(b ^ self._key[i % len(self._key)] for i, b in enumerate(data))

    def _encrypt(self, text: str) -> str:
        return base64.b64encode(self._xor(text.encode("utf-8"))).decode("ascii")

    def _decrypt(self, text: str) -> str:
        return self._xor(base64.b64decode(text.encode("ascii"))).decode("utf-8")

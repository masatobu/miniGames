"""保存データの読み書き（暗号化・バージョン・ネイティブ実行での無効化）。"""

import base64
import binascii
import hashlib
import json
import os
import sys
from typing import Optional


def _is_int(value) -> bool:
    """整数か。bool は整数として扱わない。"""
    return isinstance(value, int) and not isinstance(value, bool)


def to_save_data(money: int, part_levels: list, first_places: list) -> dict:
    """所持金、部品の段階（部品の番号の順）、ランクごとの 1 位の記録（ランクの順）から、
    保存用の辞書を作る。"""
    return {
        "money": money,
        "part_levels": list(part_levels),
        "first_places": list(first_places),
    }


def from_save_data(
    data, part_count: int, max_level: int, rank_count: int
) -> Optional[tuple]:
    """保存用の辞書から (所持金, 部品の段階のリスト, 1 位の記録のリスト) を復元する。

    復元できない値（辞書でない、キーが無い、所持金が 0 以上の整数でない、
    段階が part_count 個の 1 以上 max_level 以下の整数でない、
    1 位の記録が rank_count 個の真偽値でない）は None。
    """
    if not isinstance(data, dict):
        return None
    money = data.get("money")
    levels = data.get("part_levels")
    places = data.get("first_places")
    valid = (
        _is_int(money)
        and money >= 0
        and isinstance(levels, list)
        and len(levels) == part_count
        and all(_is_int(level) and 1 <= level <= max_level for level in levels)
        and isinstance(places, list)
        and len(places) == rank_count
        and all(isinstance(place, bool) for place in places)
    )
    if not valid:
        return None
    return money, list(levels), list(places)


def initial_save_state(initial_money: int, part_count: int, rank_count: int) -> tuple:
    """初期状態 (所持金, 部品の段階のリスト, 1 位の記録のリスト) を返す。
    全部品 Lv1、1 位の記録なし。"""
    return initial_money, [1] * part_count, [False] * rank_count


class SaveStore:
    """保存データの入出力を担う。

    入出力先は引数で差し替えられる。enabled が None のときは、
    ブラウザ版（emscripten）の実行のときだけ有効になる。
    保存・読み込みの失敗は例外にせず、戻り値（False／None）で伝える。
    """

    VERSION = 2  # 2: 1 位の記録（first_places）を追加。古い版の保存データは読み込まない
    SECRET = "pyxel car race game secret"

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

    def clear(self) -> None:
        """読込元と保存先のデータを消す。無効のとき、データが無いとき、失敗したときは何もしない。"""
        if not self.is_enabled():
            return
        for path in (self.load_path, self.save_path):
            try:
                os.remove(path)
            except OSError:
                pass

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

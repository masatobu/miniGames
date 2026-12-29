import base64
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

from src.save_store import SaveStore, from_save_data, to_save_data

ROWS = (
    "#######",
    "#..P..#",
    "#.E...#",
    "#######",
)


ROOMS = ((1, 1, 2, 2), (3, 1, 3, 2))


class FakeFloor:
    """is_floor(x, y) だけを持つ、地形の代わり（rows の . P E が床）。"""

    def __init__(self, rows):
        self.rows = rows

    def is_floor(self, x, y):
        return (
            0 <= y < len(self.rows)
            and 0 <= x < len(self.rows[y])
            and self.rows[y][x] in ".PE"
        )


def required_exp(level):
    """レベル level の必要経験値の代わり（検査の境界を分かりやすくする）"""
    return 10 * level


def make_floor(rows, _rooms=()):
    return FakeFloor(rows)


def valid_field():
    return {
        "player_pos": [1, 1],
        "explored": [[1, 1], [2, 1]],
        "enemies": [{"pos": [2, 2], "hp": 3, "visited": [0]}],
        "potion_tiles": [[3, 1]],
        "weapon_tiles": [[4, 1]],
    }


def valid_data():
    return to_save_data(2, 7, 10, 3, 5, 4, 6, valid_field(), list(ROWS), ROOMS)


class TestSaveStore(unittest.TestCase):
    """SaveStore のテスト。入出力先は一時ディレクトリのパスを引数で渡して差し替える。"""

    def setUp(self):
        self._tmp_name = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self._tmp_name)
        self.path = os.path.join(self._tmp_name, "data.txt")

    def make_store(self, enabled=True):
        """保存先と読込元を同じファイルにした SaveStore を作る。"""
        return SaveStore(load_path=self.path, save_path=self.path, enabled=enabled)

    def write_raw(self, text):
        with open(self.path, "w", encoding="ascii") as f:
            f.write(text)

    def read_raw(self):
        with open(self.path, "r", encoding="ascii") as f:
            return f.read()

    def encode_like_store(self, text):
        """SaveStore と同じ方式（SHA-256 の鍵で XOR、Base64）で text を暗号化する。"""
        key = hashlib.sha256(SaveStore.SECRET.encode("utf-8")).digest()
        xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(text.encode("utf-8")))
        return base64.b64encode(xored).decode("ascii")

    def test_round_trip(self):
        """save したものを load すると元の辞書に戻る（version は含まない）。"""
        store = self.make_store()
        data = valid_data()
        self.assertTrue(store.save(data))
        self.assertEqual(store.load(), data)

    def test_saved_text_is_encrypted_and_versioned(self):
        """保存された文字列は平文で読めず、復号すると version が付いている。"""
        store = self.make_store()
        store.save({"hp": 987654321})
        raw = self.read_raw()
        self.assertNotIn("987654321", raw)
        self.assertNotIn("hp", raw)
        key = hashlib.sha256(SaveStore.SECRET.encode("utf-8")).digest()
        xored = base64.b64decode(raw.encode("ascii"))
        plain = bytes(b ^ key[i % len(key)] for i, b in enumerate(xored))
        self.assertEqual(
            json.loads(plain.decode("utf-8")),
            {"hp": 987654321, "version": SaveStore.VERSION},
        )

    def test_load_returns_none_when_no_file(self):
        """保存データが無いときは None。"""
        self.assertIsNone(self.make_store().load())

    def test_load_returns_none_when_corrupted(self):
        """壊れている（復号・JSON の解釈ができない）ときは None。"""
        store = self.make_store()
        for broken in ("not base64!!", self.encode_like_store("{broken json")):
            self.write_raw(broken)
            self.assertIsNone(store.load())

    def test_load_returns_none_when_not_a_dict(self):
        """辞書でない JSON は None。"""
        self.write_raw(self.encode_like_store(json.dumps([1, 2, 3])))
        self.assertIsNone(self.make_store().load())

    def test_load_returns_none_when_version_mismatch(self):
        """版が違うデータは None（版が無いものも含む。古い形式との互換は持たない）。"""
        store = self.make_store()
        for body in (
            {**valid_data(), "version": SaveStore.VERSION + 1},
            {**valid_data(), "version": SaveStore.VERSION - 1},
            valid_data(),
        ):
            self.write_raw(self.encode_like_store(json.dumps(body)))
            self.assertIsNone(store.load())

    def test_save_returns_false_when_cannot_write(self):
        """書き込めない場所は、例外を出さず False。"""
        store = SaveStore(
            load_path=self.path,
            save_path=os.path.join(self._tmp_name, "no_such_dir", "data.txt"),
            enabled=True,
        )
        self.assertFalse(store.save(valid_data()))

    def test_save_returns_false_when_not_serializable(self):
        """JSON にできない値は、例外を出さず False（ファイルは作らない）。"""
        self.assertFalse(self.make_store().save({"hp": object()}))
        self.assertFalse(os.path.exists(self.path))

    def test_disabled_store_does_nothing(self):
        """enabled=False は、ファイルを作らず save は False。既存のデータも load は None。"""
        store = self.make_store(enabled=False)
        self.assertFalse(store.save(valid_data()))
        self.assertFalse(os.path.exists(self.path))
        self.write_raw(
            self.encode_like_store(json.dumps({"version": SaveStore.VERSION}))
        )
        self.assertIsNone(store.load())

    def test_enabled_none_follows_platform(self):
        """enabled=None のときは、ブラウザ版（emscripten）だけ有効。"""
        store = SaveStore(load_path=self.path, save_path=self.path)
        with patch("src.save_store.sys.platform", "linux"):
            self.assertFalse(store.is_enabled())
            self.assertFalse(store.save(valid_data()))
            self.assertFalse(os.path.exists(self.path))
        with patch("src.save_store.sys.platform", "emscripten"):
            self.assertTrue(store.is_enabled())
            self.assertTrue(store.save(valid_data()))
            self.assertEqual(store.load(), valid_data())

    def test_default_paths_are_browser_data_files(self):
        """既定のパスは、ブラウザ版の読み込み・保存用のファイル（フック HTML が使う）。"""
        store = SaveStore()
        self.assertEqual(store.load_path, "/load_data.txt")
        self.assertEqual(store.save_path, "/save_data.txt")


class TestSaveFormat(unittest.TestCase):
    """保存形式（純粋関数）のテスト。"""

    def test_to_save_data(self):
        """階数・HP・最大 HP・所持数・攻撃力・フロアの状態から保存用の辞書を作る。"""
        field = valid_field()
        self.assertEqual(
            to_save_data(2, 7, 10, 3, 5, 4, 6, field, ROWS, ROOMS),
            {
                "floor": 2,
                "hp": 7,
                "max_hp": 10,
                "potions": 3,
                "attack": 5,
                "level": 4,
                "exp": 6,
                "field": field,
                "terrain": list(ROWS),
                "rooms": [[1, 1, 2, 2], [3, 1, 3, 2]],
            },
        )

    def test_round_trip(self):
        """辞書にして復元すると、元の状態に戻る（位置はタプル、集合・辞書にする）。"""
        restored = from_save_data(valid_data(), make_floor, required_exp)
        self.assertEqual(
            (restored["floor"], restored["hp"], restored["max_hp"]), (2, 7, 10)
        )
        self.assertEqual(restored["potions"], 3)
        self.assertEqual(restored["attack"], 5)
        self.assertEqual((restored["level"], restored["exp"]), (4, 6))
        field = restored["field"]
        self.assertEqual(field["player_pos"], (1, 1))
        self.assertEqual(field["explored"], {(1, 1), (2, 1)})
        self.assertEqual(field["enemies"], {(2, 2): 3})
        self.assertEqual(field["potion_tiles"], {(3, 1)})
        self.assertEqual(field["weapon_tiles"], {(4, 1)})

    def test_boundaries_are_valid(self):
        """HP は 1 と最大 HP、所持数 0、階数 1 は有効。"""
        for floor, hp, max_hp, potions in ((1, 1, 1, 0), (5, 10, 10, 0)):
            data = to_save_data(
                floor, hp, max_hp, potions, 1, 1, 0, valid_field(), ROWS, ROOMS
            )
            self.assertIsNotNone(from_save_data(data, make_floor, required_exp))

    def test_invalid_data_returns_none(self):
        """復元できない値は None（呼び出し側は新しく始められる）。
        有効なデータの 1 項目だけを壊して、その項目が理由で None になることを確かめる。"""
        valid = valid_data()
        field = valid["field"]
        overrides = [
            {"floor": 0},
            {"floor": True},
            {"floor": 1.5},
            {"hp": 0},
            {"hp": 11},
            {"hp": "7"},
            {"max_hp": None},
            {"potions": -1},
            {"attack": 0},
            {"attack": True},
            {"attack": "5"},
            {"level": 0},
            {"level": True},
            {"level": "4"},
            {"exp": -1},
            {"exp": True},
            {"exp": "6"},
            {"exp": required_exp(4)},
            {"field": None},
            {"field": []},
            {"field": {**field, "player_pos": [0, 0]}},
            {"field": {**field, "player_pos": [1]}},
            {"field": {**field, "player_pos": [True, 1]}},
            {"field": {**field, "explored": "x"}},
            {"field": {**field, "explored": [[0, 0]]}},
            {"field": {**field, "enemies": [{"pos": [2, 2], "hp": 0}]}},
            {"field": {**field, "enemies": [{"pos": [0, 0], "hp": 3}]}},
            {"field": {**field, "potion_tiles": [[9, 9]]}},
            {"field": {**field, "weapon_tiles": [[0, 0]]}},
            {"field": {**field, "weapon_tiles": None}},
        ]
        for override in overrides:
            with self.subTest(override=override):
                self.assertIsNone(
                    from_save_data({**valid, **override}, make_floor, required_exp)
                )
        for missing in (
            "floor",
            "hp",
            "max_hp",
            "potions",
            "attack",
            "level",
            "exp",
            "field",
            "terrain",
        ):
            with self.subTest(missing=missing):
                data = {k: v for k, v in valid.items() if k != missing}
                self.assertIsNone(from_save_data(data, make_floor, required_exp))
        self.assertIsNone(from_save_data("not a dict", make_floor, required_exp))
        self.assertIsNone(from_save_data(None, make_floor, required_exp))

    def test_restores_the_saved_terrain(self):
        """保存した地形（rows）から、make_floor で地形を作って返す。"""
        restored = from_save_data(valid_data(), make_floor, required_exp)
        self.assertEqual(restored["terrain"], list(ROWS))
        self.assertIsInstance(restored["floor_map"], FakeFloor)
        self.assertEqual(restored["floor_map"].rows, list(ROWS))

    def test_unusable_terrain_returns_none(self):
        """地形が使えない形のとき（FR4）は、フロアの状態が正しくても None。"""
        valid = valid_data()
        broken_terrains = [
            None,
            "#######",
            [],
            [""],
            [1, 2],
            ["#######", "#..P..", "#.E...#", "#######"],
            ["#######", ["#", "#"], "#.E...#", "#######"],
            ["#####", "#####", "#####", "#####"],
        ]
        for terrain in broken_terrains:
            with self.subTest(terrain=terrain):
                data = {**valid, "terrain": terrain}
                self.assertIsNone(from_save_data(data, make_floor, required_exp))

    def test_field_is_validated_against_the_saved_terrain(self):
        """フロアの状態は、保存した地形に対して検べる（壁のマスのプレイヤー位置は None）。"""
        valid = valid_data()
        walled = ["#######", "#.....#", "#.E...#", "#######"]
        walled[1] = "#.#P..#"  # (2, 1) は壁
        field = {**valid["field"], "explored": [[1, 1], [2, 1]]}
        data = {**valid, "terrain": walled, "field": field}
        self.assertIsNone(from_save_data(data, make_floor, required_exp))

    def test_terrain_is_independent_of_the_floor_number(self):
        """地形は階数から作らず、保存した rows をそのまま使う。"""
        seen = []

        def spy(rows, _rooms):
            seen.append(rows)
            return FakeFloor(rows)

        from_save_data(valid_data(), spy, required_exp)
        self.assertEqual(seen, [list(ROWS)])

    def test_version_is_seven(self):
        """保存の形式を変えたので、版は 7。版 6 以前のデータは読み込まない。"""
        self.assertEqual(SaveStore.VERSION, 7)

    def test_restored_field_has_no_turn_state(self):
        """復元するフロアの状態は、位置・探索済み・敵・アイテムだけ（ターンの途中は持たない）。"""
        restored = from_save_data(valid_data(), make_floor, required_exp)
        self.assertEqual(
            {
                "player_pos",
                "explored",
                "enemies",
                "visited",
                "potion_tiles",
                "weapon_tiles",
            },
            set(restored["field"]),
        )

    def test_restores_the_rooms_and_visited_rooms(self):
        """部屋の配置は make_floor に渡し、敵の到達した部屋はマスごとに返す。"""
        seen = []

        def spy(rows, rooms):
            seen.append(rooms)
            return FakeFloor(rows)

        restored = from_save_data(valid_data(), spy, required_exp)
        self.assertEqual([list(ROOMS)], seen)
        self.assertEqual({(2, 2): {0}}, restored["field"]["visited"])

    def test_unusable_rooms_or_visited_return_none(self):
        """部屋が地形に収まる 4 つの整数でない、到達が部屋の番号でないときは None。"""
        valid = valid_data()
        field = valid["field"]
        enemy = field["enemies"][0]
        overrides = [
            {"rooms": None},
            {"rooms": [[1, 1, 2]]},
            {"rooms": [[1, 1, 0, 2]]},
            {"rooms": [[1, 1, 2, True]]},
            {"rooms": [[6, 1, 2, 2]]},
            {"rooms": [[1, 3, 2, 2]]},
        ]
        for visited in (None, [2], [-1], [True], "0"):
            overrides.append(
                {"field": {**field, "enemies": [{**enemy, "visited": visited}]}}
            )
        for override in overrides:
            with self.subTest(override=override):
                self.assertIsNone(
                    from_save_data({**valid, **override}, make_floor, required_exp)
                )


if __name__ == "__main__":
    unittest.main()

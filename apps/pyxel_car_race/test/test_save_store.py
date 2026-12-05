import base64
import hashlib
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

from src.main import INITIAL_MONEY, MAX_LEVEL, PART_LABELS, RANKS
from src.save_store import (
    SaveStore,
    from_save_data,
    initial_save_state,
    to_save_data,
)

PART_COUNT = len(PART_LABELS)
RANK_COUNT = len(RANKS)
NO_FIRST = [False] * RANK_COUNT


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
        """FR1.1/FR1.2/FR1.3: save したものを load すると元の辞書に戻る（version は含まない）。"""
        store = self.make_store()
        data = {"money": 1234, "part_levels": [1, 2, 3]}
        self.assertTrue(store.save(data))
        self.assertEqual(store.load(), data)

    def test_saved_text_is_encrypted_and_versioned(self):
        """FR1.1/FR1.6: 保存された文字列は平文で読めず、復号すると version が付いている。"""
        store = self.make_store()
        store.save({"money": 987654321})
        raw = self.read_raw()
        self.assertNotIn("987654321", raw)
        self.assertNotIn("money", raw)
        key = hashlib.sha256(SaveStore.SECRET.encode("utf-8")).digest()
        xored = base64.b64decode(raw.encode("ascii"))
        plain = bytes(b ^ key[i % len(key)] for i, b in enumerate(xored))
        self.assertEqual(
            json.loads(plain.decode("utf-8")),
            {"money": 987654321, "version": SaveStore.VERSION},
        )

    def test_load_returns_none_when_no_file(self):
        """FR1.4: 保存データが無いときは None。"""
        self.assertIsNone(self.make_store().load())

    def test_load_returns_none_when_corrupted(self):
        """FR1.4: 壊れている（復号・JSON の解釈ができない）ときは None。"""
        store = self.make_store()
        for broken in ("not base64!!", self.encode_like_store("{broken json")):
            self.write_raw(broken)
            self.assertIsNone(store.load())

    def test_load_returns_none_when_not_a_dict(self):
        """FR1.4: 辞書でない JSON は None。"""
        self.write_raw(self.encode_like_store(json.dumps([1, 2, 3])))
        self.assertIsNone(self.make_store().load())

    def test_load_returns_none_when_version_mismatch(self):
        """FR1.4: 版が違うデータは None（版が無いものも含む）。"""
        store = self.make_store()
        for body in (
            {"money": 1, "version": SaveStore.VERSION + 1},
            {"money": 1},
        ):
            self.write_raw(self.encode_like_store(json.dumps(body)))
            self.assertIsNone(store.load())

    def test_load_ignores_previous_format_version(self):
        """ID-030: 1 位の記録が無い版 1 のデータは読み込まない（版を上げた）。"""
        self.assertGreaterEqual(SaveStore.VERSION, 2)
        self.write_raw(self.encode_like_store(json.dumps({"money": 1, "version": 1})))
        self.assertIsNone(self.make_store().load())

    def test_save_returns_false_when_cannot_write(self):
        """FR1.5/NFR2: 書き込めない場所は、例外を出さず False。"""
        store = SaveStore(
            load_path=self.path,
            save_path=os.path.join(self._tmp_name, "no_such_dir", "data.txt"),
            enabled=True,
        )
        self.assertFalse(store.save({"money": 1}))

    def test_save_returns_false_when_not_serializable(self):
        """FR1.5/NFR2: JSON にできない値は、例外を出さず False（ファイルは作らない）。"""
        self.assertFalse(self.make_store().save({"money": object()}))
        self.assertFalse(os.path.exists(self.path))

    def test_disabled_store_does_nothing(self):
        """FR1.7: enabled=False は、ファイルを作らず save は False。既存のデータも load は None。"""
        store = self.make_store(enabled=False)
        self.assertFalse(store.save({"money": 1}))
        self.assertFalse(os.path.exists(self.path))
        self.write_raw(self.encode_like_store(json.dumps({"version": 1})))
        self.assertIsNone(store.load())

    def test_enabled_none_follows_platform(self):
        """FR1.7: enabled=None のときは、ブラウザ版（emscripten）だけ有効。"""
        store = SaveStore(load_path=self.path, save_path=self.path)
        with patch("src.save_store.sys.platform", "linux"):
            self.assertFalse(store.is_enabled())
            self.assertFalse(store.save({"money": 1}))
            self.assertFalse(os.path.exists(self.path))
        with patch("src.save_store.sys.platform", "emscripten"):
            self.assertTrue(store.is_enabled())
            self.assertTrue(store.save({"money": 1}))
            self.assertEqual(store.load(), {"money": 1})

    def test_default_paths_are_browser_data_files(self):
        """既定のパスは、ブラウザ版の読み込み・保存用のファイル。"""
        store = SaveStore()
        self.assertEqual(store.load_path, "/load_data.txt")
        self.assertEqual(store.save_path, "/save_data.txt")


def restore(data):
    """ゲームの定数（部品の数・段階の上限）を渡して復元する。"""
    return from_save_data(data, PART_COUNT, MAX_LEVEL, RANK_COUNT)


class TestSaveFormat(unittest.TestCase):
    """所持金と部品の段階の保存形式（純粋関数）のテスト。"""

    def test_to_save_data(self):
        """FR2.1: 所持金と部品の段階（PART_LABELS の順）から保存用の辞書を作る。"""
        data = to_save_data(1234, [2, 3, 4], [True, False, False])
        self.assertEqual(
            data,
            {
                "money": 1234,
                "part_levels": [2, 3, 4],
                "first_places": [True, False, False],
            },
        )

    def test_to_save_data_copies_levels(self):
        """FR2.1: 部品の段階はコピーされ、元のリストの変更が辞書に影響しない。"""
        levels = [1, 2, 3]
        data = to_save_data(0, levels, NO_FIRST)
        levels[0] = MAX_LEVEL
        self.assertEqual(data["part_levels"], [1, 2, 3])

    def test_round_trip(self):
        """FR2.2: 辞書にして復元すると、元の状態に戻る。"""
        levels = [MAX_LEVEL, 1, 3]
        self.assertEqual(
            restore(to_save_data(700, levels, [False, True, True])),
            (700, levels, [False, True, True]),
        )

    def test_boundaries_are_valid(self):
        """FR2.3: 所持金 0 と、段階の下限 1・上限 MAX_LEVEL は有効。"""
        self.assertEqual(
            restore(
                {"money": 0, "part_levels": [1, MAX_LEVEL, 1], "first_places": NO_FIRST}
            ),
            (0, [1, MAX_LEVEL, 1], NO_FIRST),
        )

    def test_invalid_data_returns_none(self):
        """FR2.3: 復元できない値は None（呼び出し側は初期状態で始められる）。
        有効なデータの 1 項目だけを壊して、その項目が理由で None になることを確かめる。"""
        valid = {
            "money": 100,
            "part_levels": [1] * PART_COUNT,
            "first_places": NO_FIRST,
        }
        levels = valid["part_levels"]
        overrides = [
            {"money": -1},
            {"money": 1.5},
            {"money": "100"},
            {"money": True},
            {"money": None},
            {"part_levels": None},
            {"part_levels": tuple(levels)},
            {"part_levels": levels[:-1]},
            {"part_levels": levels + [1]},
            {"part_levels": [0] + levels[1:]},
            {"part_levels": [MAX_LEVEL + 1] + levels[1:]},
            {"part_levels": [1.0] + levels[1:]},
            {"part_levels": [True] + levels[1:]},
            {"first_places": None},
            {"first_places": tuple(NO_FIRST)},
            {"first_places": NO_FIRST[:-1]},
            {"first_places": NO_FIRST + [False]},
            {"first_places": [1] + NO_FIRST[1:]},
            {"first_places": ["True"] + NO_FIRST[1:]},
        ]
        invalid = [None, [], "text", {}]
        invalid += [{**valid, **override} for override in overrides]
        for key in valid:  # キーが無い（1 位の記録が無い古い形式を含む）
            invalid.append({k: v for k, v in valid.items() if k != key})
        for data in invalid:
            with self.subTest(data=data):
                self.assertIsNone(restore(data))

    def test_valid_data_is_restored(self):
        """FR2.3: 上の壊した項目を戻したデータは、復元できる（None の理由が項目にあることの裏付け）。"""
        valid = {
            "money": 100,
            "part_levels": [1] * PART_COUNT,
            "first_places": NO_FIRST,
        }
        self.assertEqual(restore(valid), (100, [1] * PART_COUNT, NO_FIRST))

    def test_initial_state(self):
        """FR2.4: 初期状態は、初期の所持金と、全部品 Lv1。"""
        self.assertEqual(
            initial_save_state(INITIAL_MONEY, PART_COUNT, RANK_COUNT),
            (INITIAL_MONEY, [1] * PART_COUNT, NO_FIRST),
        )

    def test_round_trip_through_save_store(self):
        """FR2.2/FR1.3: SaveStore で保存して読み込み、復元すると元の状態に戻る。"""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "data.txt")
            store = SaveStore(load_path=path, save_path=path, enabled=True)
            self.assertTrue(
                store.save(to_save_data(550, [2, 1, MAX_LEVEL], [True, False, True]))
            )
            self.assertEqual(
                restore(store.load()), (550, [2, 1, MAX_LEVEL], [True, False, True])
            )


class TestSaveStoreClear(unittest.TestCase):
    """ID-017 u1: 保存データの消去（FR3.1）"""

    def setUp(self):
        self._tmp_name = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self._tmp_name)
        self.load_path = os.path.join(self._tmp_name, "load.txt")
        self.save_path = os.path.join(self._tmp_name, "save.txt")

    def make_store(self, enabled):
        return SaveStore(self.load_path, self.save_path, enabled=enabled)

    def test_clear_removes_saved_data_when_enabled(self):
        """有効のとき、読込元と保存先のデータを消す。消した後の load は None"""
        store = self.make_store(True)
        store.save(to_save_data(2000, [3] * PART_COUNT, NO_FIRST))
        shutil.copy(self.save_path, self.load_path)
        store.clear()
        self.assertFalse(os.path.exists(self.load_path))
        self.assertFalse(os.path.exists(self.save_path))
        self.assertIsNone(store.load())

    def test_clear_does_nothing_when_disabled(self):
        """無効（ネイティブ実行）のとき、何も起こらず、例外にもしない"""
        with open(self.load_path, "w", encoding="ascii") as f:
            f.write("keep")
        self.make_store(False).clear()
        self.assertTrue(os.path.exists(self.load_path))

    def test_clear_without_files_is_not_an_error(self):
        """消すデータが無くても、例外にしない"""
        self.make_store(True).clear()


if __name__ == "__main__":
    unittest.main()

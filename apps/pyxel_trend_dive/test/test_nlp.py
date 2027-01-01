"""同梱した NLTK の読み込みを、小さい zip と NLTK のモックで確かめる"""

import os
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import MagicMock, patch

from src import nlp


class TestLoad(unittest.TestCase):
    def setUp(self):
        self.vendor = tempfile.TemporaryDirectory()  # pylint: disable=R1732
        self.addCleanup(self.vendor.cleanup)
        self.nltk = MagicMock()
        modules = {
            "nltk": self.nltk,
            "nltk.tokenize": self.nltk.tokenize,
        }
        for patcher in (
            patch.dict(sys.modules, modules),
            patch.object(sys, "path", list(sys.path)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _make_vendor(self):
        for name, member in (
            ("nltk.bin", "nltk/__init__.py"),
            ("nltk_data.bin", "taggers/tagger.json"),
        ):
            with zipfile.ZipFile(os.path.join(self.vendor.name, name), "w") as zf:
                zf.writestr(member, "")

    def test_extracts_runs_of_proper_nouns(self):
        self._make_vendor()
        self.nltk.pos_tag.return_value = [
            ("Detroit", "NNP"),
            ("Lions", "NNPS"),
            ("beat", "VBD"),
            ("the", "DT"),
            ("team", "NN"),
            ("in", "IN"),
            ("Chicago", "NNP"),
        ]

        extract = nlp.load(self.vendor.name)

        self.assertEqual(["Detroit Lions", "Chicago"], extract("title"))

    def test_uses_bundled_library_and_data_without_download(self):
        self._make_vendor()

        nlp.load(self.vendor.name)

        root = sys.path[0]
        self.assertTrue(os.path.exists(os.path.join(root, "nltk", "__init__.py")))
        data_dir = self.nltk.data.path.insert.call_args.args[1]
        self.assertTrue(
            os.path.exists(os.path.join(data_dir, "taggers", "tagger.json"))
        )
        self.nltk.download.assert_not_called()

    def test_missing_bundle_raises(self):
        with self.assertRaises(OSError):
            nlp.load(self.vendor.name)


class TestBundledLicense(unittest.TestCase):
    """同梱して配るファイルが、ライセンスの条件を満たすこと"""

    def test_the_tagger_model_carries_the_mit_copyright_and_permission(self):
        with zipfile.ZipFile(os.path.join(nlp.VENDOR_DIR, "nltk_data.bin")) as zf:
            notice = zf.read("taggers/NOTICE.txt").decode()

        self.assertIn("Copyright 2013 Matthew Honnibal", notice)
        self.assertIn("Permission is hereby granted, free of charge", notice)
        self.assertIn(
            "The above copyright notice and this permission notice shall be included",
            notice,
        )
        self.assertIn('THE SOFTWARE IS PROVIDED "AS IS"', notice)


if __name__ == "__main__":
    unittest.main()

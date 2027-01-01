"""同梱した NLTK と学習済みデータで、英文から固有名詞を取り出す

vendor/ の中身は、zip の拡張子を .bin にしたもの（pyxel package は .zip を除外する）。
  nltk.bin      : NLTK のパッケージ（Apache-2.0）
  nltk_data.bin : 品詞タグ付けの学習済みデータ（MIT License）
NLTK が使う regex はコンパイル済みのため同梱せず、ブラウザ版では Pyodide の
配布から読み込む（.vscode/build.sh）。
"""

import os
import sys
import tempfile
import zipfile
from itertools import groupby

VENDOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
PROPER_TAGS = frozenset(("NNP", "NNPS"))  # 固有名詞の品詞タグ


def load(vendor_dir=VENDOR_DIR):
    """同梱ファイルを展開して、抽出関数を返す。通信はしない。

    抽出関数は、英文を受け取り、固有名詞（固有名詞のタグが続く語のまとまり）の
    リストを返す。
    読み込めないときは、例外（OSError、ImportError など）で知らせる。
    """
    target = tempfile.mkdtemp()
    for name in ("nltk.bin", "nltk_data.bin"):
        with zipfile.ZipFile(os.path.join(vendor_dir, name)) as bundle:
            bundle.extractall(target)
    sys.path.insert(0, target)

    # nltk は同梱ファイルを展開するまで読み込めず、開発環境にも入れない
    # pylint: disable=import-outside-toplevel, import-error
    import nltk
    from nltk.tokenize import TreebankWordTokenizer

    # pylint: enable=import-outside-toplevel, import-error

    nltk.data.path.insert(0, target)
    tokenizer = TreebankWordTokenizer()

    def extract(text):
        tagged = nltk.pos_tag(tokenizer.tokenize(text))
        return [
            " ".join(word for word, _ in run)
            for proper, run in groupby(tagged, key=lambda item: item[1] in PROPER_TAGS)
            if proper
        ]

    return extract

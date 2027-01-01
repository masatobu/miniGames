"""タイトルから取り出した固有名詞を、ゲームに使う一覧にする"""

from collections import Counter

try:
    from ranking import STOP_WORDS, sort_words  # パッケージ版は src/ が起点
except ImportError:
    from src.ranking import STOP_WORDS, sort_words

MARKS = " .,:;!?\"'`()[]{}<>*#|/\\-_"
TOKEN_MARKS = MARKS + "…“”‘’«»"  # 本文の語は、曲がった引用符なども除く


def _to_word(name):
    """表示する形にする。使わない語は None"""
    word = name.strip(MARKS).upper()
    if len(word) < 2 or not word.isascii() or any(c.isdigit() for c in word):
        return None
    # 曜日や月、見出しで大文字になる一般的な語だけのものは使わない
    return None if set(word.lower().split()) <= STOP_WORDS else word


def count_proper_nouns(found_per_title):
    """タイトルごとの固有名詞から [(語, 含むタイトルの数)] を返す。

    件数の多い順（同数は語の順）に並べる。
    """
    counts = Counter()
    for found in found_per_title:
        words = {_to_word(name) for name in found}
        words.discard(None)
        counts.update(words)
    return sort_words(counts)


def clean_token(token):
    """本文と照合する形にする。前後の記号と所有格を除く。大文字小文字は変えない"""
    word = token.strip(TOKEN_MARKS).removesuffix("'s").removesuffix("’s")
    return word.strip(TOKEN_MARKS)


def surface_forms(found_per_title):
    """タイトルの表記（語の組）から、表示する語への対応を返す。使わない語は含めない"""
    forms = {}
    for found in found_per_title:
        for name in found:
            word = _to_word(name)
            tokens = tuple(filter(None, map(clean_token, name.split())))
            if word is not None and tokens:
                forms[tokens] = word
    return forms

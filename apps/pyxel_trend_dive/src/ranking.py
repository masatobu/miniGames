"""GDELT Web NGrams から、ニュースの頻出語ランキングを作る"""

import gzip
import json
from collections import Counter

MIN_LENGTH = 3
# どのニュースにも出て、話題にならない語
STOP_WORDS = frozenset("""
    about above after again against ago all almost also although always among
    and another any are around ask asked away back became because become been
    before being below best better between big both but came can cannot come
    comes coming could day days did does doing done down during each early
    end enough even every far few find first five follow following for found
    four from full further gave get gets getting give given gives going good
    got great had has have having held her here hers herself high him himself
    his how however included including into its itself just keep know known
    last late later latest least left less let like likely little long look
    made make makes making many may mean means might more most much must near
    need needs never new news next night non not now number off often old
    once one only onto open other others our ours out over own page part past
    people per place put read really recent right said same saw say saying
    says second see seen set several shall she should show shows since some
    something still such take taken takes taking than that the their theirs
    them themselves then there these they thing things think this those though
    three through thus time times today together told too took top two under
    until upon use used using very via want was way ways week weeks well went
    were what when where whether which while who whole whom whose why will
    with within without work would year years yes yet you your yours yourself
    january february march april june july august september october november
    december monday tuesday wednesday thursday friday saturday sunday
    according across along already area available based city continue country
    help home information life local major national order provide public report
    reported share state support team work working world
    jan feb mar apr jun jul aug sep sept oct nov dec expected announced
""".split())


def _lines(data):
    try:
        return gzip.decompress(data).decode("utf-8", errors="replace").split("\n")
    except (OSError, EOFError) as error:
        raise ValueError("gzip のデータではありません") from error


def _english_records(toc_bytes):
    """TOC（1 行 1 記事の JSON）から、英語の記事を順に返す"""
    for line in _lines(toc_bytes):
        if line.strip():
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("TOC の形式が違います")
            if record.get("lang") == "en":
                yield record


def english_article_ids(toc_bytes):
    """英語の記事の ID を返す"""
    return {record.get("ID") for record in _english_records(toc_bytes)}


def english_dates(toc_bytes):
    """英語の記事の日時（"2026-12-30T02:02:00.000Z" の形）を返す。無い記事は飛ばす"""
    dates = (record.get("date") for record in _english_records(toc_bytes))
    return [date for date in dates if isinstance(date, str) and date[10:11] == "T"]


def english_titles(toc_bytes):
    """英語の記事のタイトルを返す"""
    titles = (record.get("title") for record in _english_records(toc_bytes))
    return [title for title in titles if isinstance(title, str) and title]


def _to_word(token):
    """ランキングに載せる形にする。載せない語は None"""
    word = token.strip(".,:;!?\"'()[]{}<>*#|/\\-_…“”‘’«»").lower()
    word = word.removesuffix("'s").removesuffix("’s")
    if len(word) < MIN_LENGTH or not word.isascii() or not word.isalpha():
        return None
    return None if word in STOP_WORDS else word.upper()


def rank_words(ngrams_bytes, article_ids, top):
    """対象の記事で、語を含む記事の数が多い順に [(語, 記事数)] を返す（top が None なら全部）。

    ngrams は「記事 ID<タブ>フレーズ<タブ>出現回数」の行。出現回数は使わない。
    """
    keys = {str(i) for i in article_ids}
    tokens = {}
    for line in _lines(ngrams_bytes):
        columns = line.split("\t")
        if len(columns) == 3 and columns[0] in keys:
            tokens.setdefault(columns[0], set()).update(columns[1].split())
    counts = Counter()
    words = {}  # 同じ語の変換は 1 回だけにする
    for article in tokens.values():
        found = set()
        for token in article:
            if token not in words:
                words[token] = _to_word(token)
            found.add(words[token])
        found.discard(None)
        counts.update(found)
    return sort_words(counts)[:top]


def sort_words(counts):
    """{語: 記事数} を、記事数の多い順（同数は語の順）の [(語, 記事数)] にする"""
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def ngram_lines(data):
    """ngrams を展開して、行のリストを返す"""
    return _lines(data)

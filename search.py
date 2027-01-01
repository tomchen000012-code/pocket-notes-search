"""Search UTF-8 note collections locally, with an optional in-memory index."""

import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import unicodedata

try:
    import sqlite3
except ImportError:
    sqlite3 = None

SAMPLE = Path(__file__).with_name("sample.json")
FIELDS = {"id", "library", "title", "body", "tags", "date"}


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).lower().split())


def day(value):
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except (TypeError, ValueError):
        pass
    raise ValueError("日期须为有效的 YYYY-MM-DD")


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("一条笔记中出现了重复字段")
    return obj


def validate(note):
    if not isinstance(note, dict) or set(note) != FIELDS:
        raise ValueError("每条笔记须包含且仅包含 id、library、title、body、tags、date")
    if not isinstance(note["tags"], list):
        raise ValueError("tags 须为数组")
    for text in [note["id"], note["library"], note["title"], *note["tags"]]:
        if not isinstance(text, str) or not text.strip() or not text.isprintable():
            raise ValueError("编号、库名、标题和各标签须为非空可显示字符串")
    body = note["body"]
    if not isinstance(body, str) or any(
        not c.isprintable() and c not in "\n\r\t" for c in body
    ):
        raise ValueError("正文须为文本，可使用换行和制表符")
    day(note["date"])


def load(paths):
    """Merge identical copies by stable ID and keep their library names."""
    merged = {}
    for number, path in enumerate(paths, 1):
        try:
            path = Path(path)
            if not path.is_file():
                raise ValueError("需要本地文件")
            entries = json.loads(path.read_text(encoding="utf-8-sig"),
                                 object_pairs_hook=unique_fields)
        except (OSError, ValueError, RecursionError):
            raise ValueError(f"第 {number} 个文件不可读或 JSON 格式无效") from None
        if not isinstance(entries, list):
            raise ValueError(f"第 {number} 个文件须为笔记数组")
        for index, note in enumerate(entries, 1):
            try:
                validate(note)
                library = note.pop("library")
                key = note["id"]
                if key in merged:
                    previous = merged[key]
                    if any(previous[k] != v for k, v in note.items()):
                        raise ValueError("同一 id 对应不同内容，请核对编号或版本")
                    if library not in previous["libraries"]:
                        previous["libraries"].append(library)
                else:
                    merged[key] = dict(note, libraries=[library])
            except ValueError as problem:
                raise ValueError(f"第 {number} 个文件第 {index} 条笔记，{problem}") from None
    return list(merged.values())


def candidates(fields, terms):
    """Use the longest literal phrase as a prefilter, never as the final test."""
    phrase = max(terms, key=len, default="")
    if len(phrase) >= 3 and sqlite3 is not None and fields:
        try:
            with closing(sqlite3.connect(":memory:")) as db:
                db.execute("PRAGMA temp_store=MEMORY")
                db.execute("CREATE VIRTUAL TABLE notes USING fts5("
                           "content, tokenize='trigram case_sensitive 1')")
                db.executemany("INSERT INTO notes(rowid, content) VALUES (?, ?)",
                               ((i, "\n".join(parts)) for i, parts in enumerate(fields, 1)))
                literal = '"' + phrase.replace('"', '""') + '"'
                return [i - 1 for i, in db.execute(
                    "SELECT rowid FROM notes WHERE notes MATCH ?", (literal,))]
        except sqlite3.Error:
            # SQLite builds without the trigram tokenizer use the same literal scan.
            pass
    return range(len(fields))


def search(notes, words=(), *, library=None, tag=None, since=None, until=None,
           oldest=False, limit=None):
    if since is not None:
        day(since)
    if until is not None:
        day(until)
    if since and until and since > until:
        raise ValueError("起始日期不能晚于截止日期")
    if limit is not None and limit < 1:
        raise ValueError("显示条数须为正整数")
    terms = [normalize(word) for word in words]
    if "" in terms:
        raise ValueError("关键词不能为空")
    rows, fields = [], []
    for note in notes:
        if since and note["date"] < since or until and note["date"] > until:
            continue
        if library is not None and normalize(library) not in map(normalize, note["libraries"]):
            continue
        tags = list(map(normalize, note["tags"]))
        if tag is not None and normalize(tag) not in tags:
            continue
        rows.append(note)
        fields.append([normalize(note["title"]), normalize(note["body"]), *tags])
    hits = [rows[i] for i in candidates(fields, terms)
            if all(any(term in part for part in fields[i]) for term in terms)]
    hits.sort(key=lambda note: note["id"])
    hits.sort(key=lambda note: note["date"], reverse=not oldest)
    return hits[:limit]


def main():
    parser = argparse.ArgumentParser(prog="search.py", description="离线检索本地笔记")
    parser.add_argument("words", nargs="*", help="标题、正文或标签须合计包含全部关键词")
    parser.add_argument("--file", type=Path, action="append", help="本地 JSON，可重复指定，默认只读样例")
    parser.add_argument("--library", help="按完整库名筛选")
    parser.add_argument("--tag", help="按完整标签筛选")
    parser.add_argument("--since", help="起始日期，包含当天")
    parser.add_argument("--until", help="截止日期，包含当天")
    parser.add_argument("--oldest", action="store_true", help="最早的笔记优先")
    parser.add_argument("--limit", type=int, help="最多显示多少条")
    parser.add_argument("--json", action="store_true", help="输出 JSON 数组")
    args = parser.parse_args()
    try:
        hits = search(load(args.file or [SAMPLE]), args.words,
                      library=args.library, tag=args.tag, since=args.since,
                      until=args.until, oldest=args.oldest, limit=args.limit)
    except ValueError as problem:
        parser.error(str(problem))
    if args.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
        return
    print(f"找到 {len(hits)} 条笔记" if args.limit is None else f"显示 {len(hits)} 条笔记")
    for note in hits:
        print(f"\n{note['date']}  {note['title']}  [{note['id']}]")
        print(" · ".join(note["libraries"]), " ".join("#" + tag for tag in note["tags"]))
        print(note["body"])


if __name__ == "__main__":
    main()

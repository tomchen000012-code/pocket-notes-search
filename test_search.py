"""Offline checks for the synthetic sample and the command line."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import search


def note(**updates):
    row = dict(id="leaf", title="纸页标本", body="Ｇｒｅｅｎ\n  tea 和纸盒",
               tags=["日记", "手作"], library="草木", date="2099-10-01")
    return dict(row, **updates)


def read(*arrays):
    texts = [json.dumps(data, ensure_ascii=False) for data in arrays]
    with patch.object(Path, "read_text", side_effect=texts):
        return search.load([search.SAMPLE] * len(arrays))


def ids(rows):
    return [n["id"] for n in rows]


class NoteTests(unittest.TestCase):
    def test_sample(self):
        rows = search.load([search.SAMPLE])
        self.assertEqual(len(rows), 12)
        self.assertEqual(len(search.search(rows, ["薄荷"])), 3)
        hits = search.search(rows, ["薄荷", "柠檬"])
        self.assertEqual(ids(hits), ["n06", "n09"])
        self.assertCountEqual(hits[0]["libraries"], ["阳台花园", "厨房实验"])

    def test_multiple_inputs(self):
        rows = read([note()], [note(library="图集"), note(), note(id="other")])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["libraries"], ["草木", "图集"])
        self.assertEqual(search.search(rows, library="图集"), rows[:1])
        self.assertEqual(search.search(rows, library="图"), [])

    def test_conflict_is_an_error_even_across_libraries(self):
        for field in (dict(body="改过的正文"), dict(tags=[]), dict(date="2099-10-02")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                read([note()], [note(library="图集", **field)])

    def test_original_text_and_literal_matches(self):
        rows = read([note()])
        self.assertEqual(search.search(rows, ["Green   tea", "标本", "手作"]), rows)
        self.assertEqual(rows[0]["body"], note()["body"])
        self.assertEqual(search.search(rows, ["草木"]), [])
        self.assertEqual(search.search(rows, ["绿茶"]), [])
        self.assertEqual(search.search(rows, ["纸盒 日记"]), [])
        self.assertEqual(search.search(rows, tag="手作"), rows)
        self.assertEqual(search.search(rows, tag="手"), [])

    def test_index_and_scan_return_the_same_results(self):
        rows = read([note(), note(id="blue", body='A "OR" B，玻璃瓶和叶子')])
        for words in [['"OR"'], ["OR"], ["玻璃瓶", "叶"], ["纸页标本", "tea"],
                      ["ＧＲＥＥＮ"], ["(x*)"], [], ["瓶"], ["不存在"]]:
            with self.subTest(words=words):
                indexed = search.search(rows, words)
                with patch.object(search, "sqlite3", None):
                    self.assertEqual(indexed, search.search(rows, words))
        self.assertEqual(ids(search.search(rows, ['"OR"'])), ["blue"])

    def test_dates_sort_limit(self):
        rows = read([note(id="z"), note(id="a"), note(id="b", date="2099-10-02")])
        self.assertEqual(ids(search.search(rows)), ["b", "a", "z"])
        self.assertEqual(ids(search.search(rows, oldest=True, limit=2)), ["a", "z"])
        self.assertEqual(ids(search.search(rows, since="2099-10-01", until="2099-10-01")),
                         ["a", "z"])
        for bad in [dict(limit=0), dict(since="2099-02-30"),
                    dict(since="2099-11-01", until="2099-10-01")]:
            with self.assertRaises(ValueError):
                search.search(rows, **bad)

    def test_bad_records(self):
        for bad in [note(title=" "), note(id=""), note(library="\t"), note(body=1),
                    note(title=None), note(tags="手作"), note(tags=[""]),
                    note(tags=[None]), note(date="2099-09-31"), note(date="20990901"),
                    note(extra="x"), {}, None]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                read([bad])
        with self.assertRaises(ValueError):
            read(note())

    def test_cli_uses_only_supplied_files(self):
        args = ["search.py", "--file", "a.json", "--file", "b.json", "--json"]
        texts = [json.dumps([note()]), json.dumps([note(library="图集")])]
        out = io.StringIO()
        with patch("sys.argv", args), patch.object(Path, "is_file", return_value=True), \
             patch.object(Path, "read_text", side_effect=texts), redirect_stdout(out):
            search.main()
        records = json.loads(out.getvalue())
        self.assertEqual(ids(records), ["leaf"])
        self.assertEqual(records[0]["libraries"], ["草木", "图集"])

    def test_read_errors_do_not_print_file_names(self):
        err = io.StringIO()
        with patch("sys.argv", ["search.py", "--file", "not-found.json"]), \
             patch.object(Path, "is_file", return_value=False), redirect_stderr(err), \
             self.assertRaises(SystemExit):
            search.main()
        self.assertNotIn("not-found.json", err.getvalue())


if __name__ == "__main__":
    unittest.main()

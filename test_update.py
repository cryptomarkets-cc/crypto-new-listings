"""python3 -m unittest"""
import unittest
import update as u


class Rows(unittest.TestCase):
    item = {"exchange": "Upbit", "assets": ["DIA", "GEN"], "moreAssets": 1, "market": "spot", "effectiveAt": None, "publishedAt": "2026-12-23T06:50:00.000Z", "title": "Market Support for DIA | [x]", "url": "https://u/1", "page": "https://c/1"}

    def test_table_and_merge(self):
        r = u.row(self.item)
        self.assertIn("| Dec 23, 2026, 06:50 UTC | Upbit | DIA, GEN and 1 more | spot | [Market Support for DIA \\| \\[x\\]](https://u/1) | [details](https://c/1) |", u.table([r])[-1])
        self.assertEqual(len(u.merge([r], [r])), 1)

    def test_a_new_pair_is_no_listing(self):
        rows = [u.row({**self.item, "title": t}) for t in ("XRP-INR, SUI-INR Markets Open", "New Pair Now Available: HYPE/EUR", "Market Support for DIA")]
        self.assertEqual([r["title"] for r in u.crypto(rows)], ["Market Support for DIA"])


if __name__ == "__main__":
    unittest.main()

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ctn_caption_20261231 as c


class CaptionTest(unittest.TestCase):
    def test_scope(self):
        cfg = json.loads(c.CONFIG.read_text(encoding="utf8"))
        rows = c.validate(c.CONFIG, cfg)
        self.assertEqual([t["media"] for t in rows], [1728, 1579, 3761])
        for t in rows:
            self.assertIn(f'ct{t["id"]}-01', t["ids"])
        other = copy.deepcopy(cfg)
        other["targets"][0]["edits"][0][2] += "!"
        with self.assertRaises(ValueError):
            c.validate(c.CONFIG, other)

    def test_linked_paragraph(self):
        bid = "ct3608-01"
        page = ('<div data-id="ct3608-01"><a>【CTN一括車査定】</a></div>'
                '<p class="has-text-align-center has-small-font-size">' + c.NEW + '</p>')
        c.check_caption(page, bid)
        c.check_caption(page.replace("<br>", "<br />"), bid)
        for bad in (page * 2, page.replace(bid, "ct3950-01"),
                    page.replace(c.NEW, c.OLD) + "<p>" + c.NEW + "</p>",
                    page.replace("center", "left"), page.replace("<br>", "")):
            with self.assertRaises(ValueError):
                c.check_caption(bad, bid)


if __name__ == "__main__":
    unittest.main()

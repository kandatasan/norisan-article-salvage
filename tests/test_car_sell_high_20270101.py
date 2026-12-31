import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import car_sell_high_20270101 as story
from ctn_caption_20261231 import NEW


class SellHighTest(unittest.TestCase):
    def test_only_reviewed_story(self):
        cfg = json.loads(story.CONFIG.read_text(encoding="utf8"))
        target = story.validate(story.CONFIG, cfg)
        self.assertEqual(target["id"], 3614)
        self.assertEqual(target["ids"], ["ct3614-02", "ct3614-01"])
        target["slug"] = "ux-resale"
        with self.assertRaises(ValueError):
            story.validate(story.CONFIG, cfg)

    def test_caption_and_order(self):
        def slot(bid):
            return (f'<div data-id="{bid}"><a>【CTN一括車査定】</a></div>'
                    '<p class="has-text-align-center has-small-font-size">' + NEW + '</p>')

        page = ('カップ麺、まだできてません。' + slot(story.IDS[0]) +
                '<b>今の車を渡せる日</b>' + slot(story.IDS[1]) +
                '絞れてない。<a href="https://tsurikue.com/ux-resale/">交渉記</a>')
        story.check_public(page)
        for bad in (page.replace(NEW, "", 1), page.replace("今の車を渡せる日", ""),
                    page.replace("ux-resale", "else"), page.replace(story.IDS[1], story.IDS[0])):
            with self.assertRaises(ValueError):
                story.check_public(bad)


if __name__ == "__main__":
    unittest.main()

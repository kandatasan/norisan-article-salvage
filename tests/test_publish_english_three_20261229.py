import copy
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import publish_english_three_20261229 as p


class Publication(unittest.TestCase):
    def setUp(self):
        src = p.ROOT/"config.json"
        self.plan = p.load_plan(src, json.loads(src.read_text(encoding="utf8")))
        self.wp, self.pages, self.writes, self.media = {}, {}, [], []
        for t in self.plan:
            i = t["id"]
            mock = "<!-- draft -->\n" + t["body"]
            t["before"] = p.sha(mock)
            form = '<section data-tsurikue-drive-check>less than three months abroad ' + ''.join(
                f'<input name="{field}">' for field in ["arrival","issuer","reentry","documents","validity"]
            ) + '</section><script>clearAnswer tsurikueDriveDecide</script>'
            self.wp[i] = dict(id=i, slug=t["slug"], title={"raw":t["title"]}, author=2, categories=[49],
                              modified_gmt="original", status="draft", featured_media=t["media"],
                              content={"raw":mock, "rendered":form if i == 4568 else ""}, link=t["url"])
            alternates = (f'<link hreflang="en" href="{t["url"]}"><link hreflang="ja" href="{t["ja"]}">'
                          '<nav class="tsurikue-en-language-switch"></nav>')
            self.pages[t["url"]] = '<html lang="en">' + alternates + t["body"].replace(p.SHORT, form)
            if t["ja"]:
                self.pages[t["ja"]] = alternates
            self.media.extend({"id":m, "source_url":re.search('src="([^"]+)"', image).group(1)}
                              for m, image in zip(t["images"], p.photos(t["body"])))

    def live(self):
        return {i for i, r in self.wp.items() if r["status"] == "publish"}

    def get(self, url, auth):
        q = parse_qs(urlsplit(url).query)
        path = urlsplit(url).path
        if path.endswith("/media"):
            return self.media, {}
        if "categories" in q:
            return [{"id":i, "author":1} for i in p.ENGLISH | self.live()], {}
        if "slug" in q:
            return [{"id":i} for i, r in self.wp.items() if r["slug"] == q["slug"][0]], {}
        return copy.deepcopy(self.wp[int(path.split("/")[-1])]), {}

    def post(self, url, auth, data):
        self.assertEqual(set(data), {"status","content","author"})
        i = int(url.split("/")[-1])
        self.assertIn(i, p.ORDER)
        self.writes.append(i)
        self.wp[i].update(status=data["status"], author=data["author"])
        self.wp[i]["content"]["raw"] = data["content"]
        return copy.deepcopy(self.wp[i])

    def apply(self):
        api = self.get, self.post, lambda _:dict(published_posts=147+len(self.live()),published_pages=9), p.SITE
        with tempfile.TemporaryDirectory() as d, patch.object(p.time, "sleep"):
            p.run(self.plan, None, api, lambda u:self.pages[u.split("?")[0]], Path(d)/"summary.md")

    def test_publish_then_read_only(self):
        self.apply()
        self.apply()
        self.assertEqual(self.writes, list(p.ORDER))

    def test_stop_before_writes(self):
        self.wp[4434]["content"]["raw"] += "human edit"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes, [])

    def test_missing_media(self):
        self.media.pop()
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes, [])

    def test_missing_js(self):
        self.pages[self.plan[0]["url"]] = self.pages[self.plan[0]["url"]].replace("clearAnswer", "")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes, [4568,4568])
        self.assertFalse(self.live())

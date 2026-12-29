import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import publish_english_travel_26 as p


class PublishTravel(unittest.TestCase):
    def setUp(self):
        src = p.ROOT/"config.json"
        self.items = p.plan(src,json.loads(src.read_text(encoding="utf-8")))
        self.wp,self.html,self.writes = {},{},[]
        for t in self.items:
            i,j = t["id"],t["jaid"]
            self.wp[i] = dict(id=i,slug=t["slug"],title={"raw":t["title"]},author=2,link=t["url"],categories=[49],
                              modified_gmt="draft",status="draft",featured_media=t["media"],content={"raw":t["body"]})
            source = '<img alt=""/>' if j == 2657 else "<!-- original -->" + t["body"]
            t["jasrc"] = p.sha(source)
            self.wp[j] = dict(id=j,slug=t["jaslug"],title={"raw":"Source"},author=1,link=t["ja"],categories=[5],
                              modified_gmt="same",status="publish",featured_media=t["japic"],content={"raw":source})
            both = (f'<link hreflang="en" href="{t["url"]}"><link hreflang="ja" href="{t["ja"]}">'
                    '<nav class="tsurikue-en-language-switch"></nav>')
            page = f'<html lang="en"><link rel="canonical" href="{t["url"]}">'+both+t["body"]
            if t["car"]:
                page = page.replace('<a href="'+p.CAR+'"','<aside data-tsurikue-en-driving="v1"></aside>'
                                     '<a class="tsurikue-en-rental-button" href="'+p.CAR+'"')
            self.html[t["url"]] = page
            self.html[t["ja"]] = both

    def live(self):
        return {i for i in p.IDS if self.wp[i]["status"] == "publish"}

    def get(self,url,auth):
        if "categories=49" in url:
            return [{"id":i,"author":1} for i in p.OLD | self.live()],{}
        return copy.deepcopy(self.wp[int(urlsplit(url).path.rsplit("/",1)[1])]),{}

    def post(self,url,auth,data):
        i = int(url.rsplit("/",1)[1])
        self.assertIn(i,p.IDS)
        self.assertEqual(set(data),{"status","author"})
        self.wp[i].update(data)
        self.writes.append(i)
        return copy.deepcopy(self.wp[i])

    def apply(self):
        api = self.get,self.post,lambda _:dict(published_posts=153+len(self.live()),published_pages=9),p.SITE
        with tempfile.TemporaryDirectory() as d,patch.object(p.time,"sleep"):
            p.run(self.items,None,api,lambda u:self.html[u.split("?")[0]],Path(d)/"audit.md")

    def test_publish_once(self):
        self.apply()
        self.apply()
        self.assertEqual(self.writes,list(p.IDS))

    def test_changed_source(self):
        self.wp[2657]["content"]["raw"] += "human change"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

    def test_pending_edit(self):
        self.wp[5129]["content"]["raw"] += "new text"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

    def test_missing_notice_restores_only_bad_post(self):
        url = self.items[1]["url"]
        self.html[url] = self.html[url].replace('data-tsurikue-en-driving="v1"',"")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.live(),{5129})
        self.assertEqual(self.writes,[5129,5131,5131])

    def test_missing_ticket_disclosure(self):
        url = self.items[0]["url"]
        self.html[url] = self.html[url].replace("Affiliate link. If you book through the link below","")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.live(),set())
        self.assertEqual(self.writes,[5129,5129])

    def test_missing_totoya_plan(self):
        url = self.items[2]["url"]
        self.html[url] = self.html[url].replace("149271.html","other.html")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.live(),{5129,5131})
        self.assertEqual(self.writes,[5129,5131,5130,5130])

    def test_changed_photo(self):
        self.items[2]["photos"] = [1945]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

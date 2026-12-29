import copy
import re
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
import publish_english_travel_29 as p
from publish_english_travel_23 import CAR


class PublishTravel(unittest.TestCase):
    def setUp(self):
        src = p.ROOT/"config.json"
        self.items = p.plan(src,json.loads(src.read_text(encoding="utf-8")))
        self.wp,self.html,self.writes = {},{},[]
        for t in self.items:
            i,j = t["id"],t["jaid"]
            self.wp[i] = dict(id=i,slug=t["slug"],title={"raw":t["title"]},author=2,link=t["url"],categories=[49],
                              modified_gmt="draft",status="draft",featured_media=t["media"],content={"raw":t["body"]})
            source = "<!-- original -->" + t["body"]
            t["jasrc"] = p.sha(source)
            self.wp[j] = dict(id=j,slug=t["jaslug"],title={"raw":"Source"},author=1,link=t["ja"],categories=[5],
                              modified_gmt="same",status="publish",featured_media=t["japic"],content={"raw":source})
            both = (f'<link hreflang="en" href="{t["url"]}"><link hreflang="ja" href="{t["ja"]}">'
                    '<nav class="tsurikue-en-language-switch"></nav>')
            page = f'<html lang="en"><link rel="canonical" href="{t["url"]}">'+both+t["body"]
            if t["car"]:
                page = page.replace('<a href="'+CAR+'"','<aside data-tsurikue-en-driving="v1"></aside>'
                                     '<a class="tsurikue-en-rental-button" href="'+CAR+'"')
            for link in re.findall(r'href="(https://tsurikue.com/[^"]+)"',t["body"]):
                self.html.setdefault(link, "<html><h1>Trip</h1></html>")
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
        api = self.get,self.post,lambda _:dict(published_posts=156+len(self.live()),published_pages=9),p.SITE
        with tempfile.TemporaryDirectory() as d,patch.object(p.time,"sleep"):
            p.run(self.items,None,api,lambda u:self.html[u.split("?")[0]],Path(d)/"audit.md",lambda t:None)

    def test_publish_once(self):
        self.apply()
        self.apply()
        self.assertEqual(self.writes,list(p.IDS))

    def test_changed_source(self):
        self.wp[4162]["content"]["raw"] += "human change"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

    def test_pending_edit(self):
        self.wp[5137]["content"]["raw"] += "new text"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

    def test_missing_notice_restores_only_bad_post(self):
        url = self.items[1]["url"]
        self.html[url] = self.html[url].replace('data-tsurikue-en-driving="v1"',"")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.live(),{5137})
        self.assertEqual(self.writes,[5137,5135,5135])

    def test_missing_video(self):
        url = self.items[0]["url"]
        self.html[url] = self.html[url].replace(".mov","")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.live(), set())
        self.assertEqual(self.writes,[5137,5137])

    def test_missing_related_page(self):
        self.html[p.SITE+"/en/sera-day-trip/"] = "not found"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

    def test_missing_disclosure(self):
        url = self.items[2]["url"]
        self.html[url] = self.html[url].replace("This is an affiliate link","")
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.live(),{5137,5135})
        self.assertEqual(self.writes,[5137,5135,5136,5136])

    def test_wrong_featured_photo(self):
        self.wp[5135]["featured_media"] = 0
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.writes,[])

    def test_reject_unapproved_target(self):
        path = p.ROOT/"config.json"
        config = json.loads(path.read_text(encoding="utf8"))
        config["targets"][1]["id"] = 1911
        with self.assertRaises(ValueError):
            p.plan(path,config)

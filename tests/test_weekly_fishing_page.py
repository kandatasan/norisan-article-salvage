import copy
import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

base = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/"scripts"))
import weekly_fishing_page as wf


class TestWeekly(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((base/wf.ROOT/"config.json").read_text(encoding="utf-8"))
        self.data = self.cfg["data"]
        self.now = datetime.fromisoformat(self.data["updated_at"])
        self.body = wf.render(self.data,self.now)
        self.writes = []
        self.row = None
        self.pageid = self.cfg["page_id"] or 5555
        self.api = (self.get,self.post,lambda a:dict(published_posts=47,published_pages=7),wf.SITE)

    def get(self,url,auth):
        if '/users/1?' in url:
            return {"id":1,"name":"のりさん"},{}
        if '/posts?' in url:
            return [],{}
        if '/pages?' in url:
            return ([{"id":self.pageid}] if self.row else []),{}
        self.assertIn(f'/pages/{self.pageid}?',url)
        return copy.deepcopy(self.row),{}

    def post(self,url,auth,payload):
        self.writes.append(set(payload))
        if not self.row:
            self.assertEqual(url,wf.SITE+'/wp-json/wp/v2/pages')
            self.assertEqual(payload['status'],'draft')
            self.row = dict(id=self.pageid,parent=0,link=wf.URL)
        else:
            self.assertTrue(url.endswith('/pages/'+str(self.pageid)))
        for k,v in payload.items():
            self.row[k] = {"raw":v} if k in ('title','content') else v
        return copy.deepcopy(self.row)

    def publish(self,fetch=None):
        return wf.run(self.cfg,"",self.api,self.now,fetch or (lambda url:wf.TITLE+self.body.replace("wp:html","")))

    def existing(self):
        previous = (datetime.fromisoformat(self.data['weekend_start'])-timedelta(days=7)).date()
        old = self.body.replace(self.data["weekend_start"],str(previous))
        self.row = dict(id=self.pageid,parent=0,slug=wf.SLUG,link=wf.URL,author=1,status="publish",
                        title={"raw":wf.TITLE},content={"raw":old})
        self.cfg.update(page_id=self.pageid,previous_sha256=wf.digest(old))

    def test_new_then_replay(self):
        if self.cfg["page_id"]:
            self.existing()
        self.publish()
        self.assertEqual(self.row["author"],1)
        self.assertEqual(self.row["status"],"publish")
        n=len(self.writes)
        self.publish()
        self.assertEqual(len(self.writes),n)

    def test_future_update_only_writes_content(self):
        self.existing()
        self.publish()
        self.assertEqual(self.writes,[{"content"}])

    def test_manual_edit_is_protected(self):
        self.existing()
        self.row["content"]["raw"]+="changed"
        with self.assertRaises(ValueError):
            self.publish()
        self.assertFalse(self.writes)

    def test_wrong_owner_is_protected(self):
        self.existing()
        self.row['author']=2
        with self.assertRaises(ValueError):
            self.publish()
        self.assertFalse(self.writes)

    @patch('weekly_fishing_page.time.sleep')
    def test_rollback(self,sleep):
        self.existing()
        old=copy.deepcopy(self.row)
        with self.assertRaises(ValueError):
            self.publish(lambda url:"broken")
        self.assertEqual(old,self.row)

    def test_bad_records(self):
        for op in [
            lambda d:d.update(mode="review"),
            lambda d:d.update(weekend_end=d["weekend_start"]),
            lambda d:d["regions"].pop(),
            lambda d:d.update(intro="[unsafe]"),
            lambda d:d["regions"][0].update(status="conditional",candidates=[]),
            lambda d:d.update(updated_at="2000-01-01T00:00:00+09:00")]:
            data=copy.deepcopy(self.data)
            op(data)
            with self.assertRaises(ValueError):
                wf.render(data,self.now)
        with self.assertRaises(ValueError):
            wf.render(self.data,self.now+timedelta(days=7))

    def test_sources_and_ratings(self):
        for op in [lambda c:c.update(sources=[]),lambda c:c['sources'][0].update(url="javascript:void(0)"),
                   lambda c:c.update(id="wrong"), lambda c:c.update(status="hold",rating="5/5")]:
            d=copy.deepcopy(self.data)
            places=[c for r in d["regions"] for c in r["candidates"]]
            if not places:
                return
            op(places[0])
            with self.assertRaises(ValueError):
                wf.render(d,self.now)

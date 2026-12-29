import copy
import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path
from urllib.parse import parse_qs,urlparse
import sys
sys.path.insert(0,"scripts")
import holiday_reading_20261229 as mod

class TestReading(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.report=Path(self.temp.name)/"summary.md"
        self.posts={}
        self.plan=[]
        self.writes=[]
        self.api=(self.get,self.save,lambda _:{"posts":2},mod.SITE)
        for i in (10,20):
            slug="story"+str(i)
            a="<p>My visit. A lovely walk by the sea.</p>"
            b=a.replace("My visit.","The penguins came over.")
            self.posts[i]=dict(id=i,slug=slug,status="publish",title={"raw":"Trip"},featured_media=9,content={"raw":a})
            t=dict(id=i,type="post",url=f"{mod.SITE}/{slug}/",slug=slug,title="Trip",media=9,source=mod.sha(a))
            c=dict(id=i,before=mod.sha(a),after=mod.sha(b),sample="thepenguins",edits=[[3,12,"The penguins came over."]])
            self.plan.append((t,c))
    def get(self,url,_):
        u=urlparse(url)
        sel=parse_qs(u.query).get("include")
        data=[self.posts[int(i)] for i in sel[0].split(',')] if sel else self.posts[int(u.path.split('/')[-1])]
        return copy.deepcopy(data),{}
    def save(self,url,_,payload):
        self.assertEqual(list(payload),["content"])
        i=int(url.split('/')[-1])
        self.writes.append(i)
        self.posts[i]["content"]["raw"]=payload["content"]
        return copy.deepcopy(self.posts[i])
    def public(self,url):
        return self.posts[int(urlparse(url).path[-3:-1])]["content"]["raw"]
    def try_run(self):
        return mod.run(self.plan,"",self.api,self.public,self.report)
    def test_package(self):
        path=mod.ROOT/"config.json"
        self.assertEqual(len(mod.read_plan(path,json.loads(path.read_text()))),150)
    def test_exact_proof(self):
        path = mod.PROOF/"config.json"
        cfg = json.loads(path.read_text())
        self.assertEqual(len(mod.read_proof(path,cfg)),26)
        with self.assertRaises(ValueError):
            mod.read_proof(path,dict(cfg,changes=[]))
    def test_spacing_witness(self):
        s = "<p>The penguins came over.</p>"
        a = s+"<p></p>"
        c = dict(edits=[[len(s),len(a),""]],before=mod.sha(a),after=mod.sha(s),sample="thepenguins")
        with self.assertRaises(ValueError):
            mod.build(a,c)
        self.assertEqual(mod.build(a,c,proof=True),s)
    def test_idempotent(self):
        self.try_run()
        self.try_run()
        self.assertEqual(self.writes,[10,20])
    def test_stale_body(self):
        self.posts[20]["content"]["raw"]+="new"
        with self.assertRaises(ValueError): self.try_run()
        self.assertFalse(self.writes)
    def test_featured_media(self):
        self.posts[20]["featured_media"]=10
        with self.assertRaises(ValueError): self.try_run()
        self.assertFalse(self.writes)
    def test_rollback(self):
        before=copy.deepcopy(self.posts)
        with mock.patch.object(mod,"check_public",side_effect=ValueError):
            with self.assertRaises(ValueError):self.try_run()
        self.assertEqual(self.writes,[10,20,20,10])
        self.assertEqual(self.posts,before)
    def test_avoid_overwrite(self):
        def changed(t,c,fetch):
            self.posts[20]["content"]["raw"]="Author changed this"
            raise ValueError
        with mock.patch.object(mod,"check_public",side_effect=changed):
            with self.assertRaises(ValueError):self.try_run()
        self.assertEqual(self.writes,[10,20,10])
        self.assertEqual(self.posts[20]["content"]["raw"],"Author changed this")
    def test_guard(self):
        for tag in ('<img src="ok.jpg">','<style>b{color:red}</style>', '[blog_parts id="1234"]', '<a href="https://px.a8.net/example">Ad</a>','<!-- wp:paragraph -->'):
            with self.assertRaises(ValueError):mod.guard("Here is a text that is long enough.","Here is a text that is long enough."+tag)

if __name__=="__main__":unittest.main()

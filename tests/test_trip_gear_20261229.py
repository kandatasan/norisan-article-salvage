import json
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,"scripts")
import trip_gear_20261229 as m


class TravelGear(unittest.TestCase):
    def test_allowlist(self):
        p=m.ROOT/"config.json"
        cfg=json.loads(p.read_text())
        self.assertEqual(len(m.validate(p,cfg)),31)
        with self.assertRaises(ValueError):
            m.validate(p, dict(cfg,targets=cfg["targets"][:1]))

    def test_idempotence_source_collision(self):
        a,b="<p>before</p>","<p>after</p>"
        t=dict(id=3,ids=[],english=False,edits=[[0,len(a),b]],before=m.sha(a),after=m.sha(b),sample="after")
        self.assertEqual(m.build(a,t),b)
        self.assertEqual(m.build(b,t),b)
        with self.assertRaises(ValueError):
            m.build(a+"!",t)

    def test_licence_order(self):
        intro='<aside data-tsurikue-en-driving="v1">Licence</aside>'
        body=f'A Small Note from Me This is an affiliate link. <a class="tsurikue-en-rental-button" href="{m.DC}">Trip</a>'
        m.english(intro+body)
        for bad in [body, body+intro, intro+intro+body, intro+body+body]:
            with self.assertRaises(ValueError):
                m.english(bad)

    def test_disclosure(self):
        code='<!-- wp:loos/button {"isCount":true} -->\n<div class="swell-block-button -html green_" data-id="am1-01">'
        ad='<a href="https://www.amazon.co.jp/s?k=gear&amp;tag=tsurikue-22" rel="sponsored nofollow noopener noreferrer">gear</a></div>\n<!-- /wp:loos/button -->'
        ok=code+ad+m.AA
        t={"ids":["am1-01"]}
        self.assertEqual(len(m.button_links(ok,t)),1)
        for bad in [code+ad, ok.replace('tsurikue-22','other'),ok.replace('true','false'),ok+ok]:
            with self.assertRaises(ValueError):
                m.button_links(bad,t)

    def test_conflict(self):
        base=dict(id=42,slug="test",title={"raw":"title"},content={"raw":"body"},modified_gmt="A")
        attempted=[]
        with patch.object(m,'read',return_value=dict(base,modified_gmt="B")),self.assertRaises(ValueError):
            m.save_one({"id":42},base,"result",None,None,None,None,attempted)
        self.assertFalse(attempted)

import json, sys, unittest
sys.path.insert(0,"scripts")
import final_voices_20261229 as v
from holiday_reading_20261229 import sha


class Voices(unittest.TestCase):
    def test_locked(self):
        f=v.ROOT/"config.json"
        cfg=json.loads(f.read_text())
        rows=v.validate(f,cfg)
        self.assertEqual(len(rows),105)
        self.assertEqual(sum(len(r["ids"]) for r in rows),105)
        with self.assertRaises(ValueError):
            v.validate(f,dict(cfg,count=1))

    def test_repeat_and_source_conflict(self):
        a,b="<p>old paragraph</p>","<p>improved paragraph</p>"
        row=dict(ids=[],fresh=True,english=False,sample="improvedpara",before=sha(a),
                 after=sha(b),edits=[[0,len(a),b]])
        self.assertEqual(v.candidate(a,row),b)
        self.assertEqual(v.candidate(b,row),b)
        with self.assertRaises(ValueError):
            v.candidate(a+"newer version",row)

    def test_immutable(self):
        a="<p>old paragraph</p>"
        for x in ['<a href="https://example.org/">Link</a>', '<img src="photo.jpg">',
                  '<!-- STAY:test -->','[blog_parts id="99"]']:
            b="<p>improved paragraph</p>"+x
            t=dict(ids=[],fresh=True,english=False,sample="improvedpara",before=sha(a),
                   after=sha(b),edits=[[0,len(a),b]])
            with self.assertRaises(ValueError):
                v.candidate(a,t)

    def test_missing_counter(self):
        with self.assertRaises(ValueError):
            v.button_links("",{"ids":["gu2329-01"]})

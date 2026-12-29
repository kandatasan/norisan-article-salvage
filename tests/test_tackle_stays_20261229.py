import json, sys, unittest
sys.path.insert(0,"scripts")
import tackle_stays_20261229 as t
from holiday_reading_20261229 import sha


class TackleStays(unittest.TestCase):
    def test_pinned_inventory(self):
        f=t.ROOT/"config.json"
        cfg=json.loads(f.read_text())
        seq=t.validate(f,cfg)
        self.assertEqual(len(seq),13)
        self.assertEqual(sum(len(r["ids"]) for r in seq),7)
        with self.assertRaises(ValueError):
            t.validate(f,dict(cfg,targets=seq[:5]))

    def test_unchanged_and_conflict(self):
        before,after="<p>before</p>","<p>after</p>"
        row=dict(id=2657,ids=[],sample="after",before=sha(before),after=sha(after),
                 edits=[[0,len(before),after]],english=False)
        self.assertEqual(t.candidate(before,row),after)
        self.assertEqual(t.candidate(after,row),after)
        with self.assertRaises(ValueError):
            t.candidate(before+"user",row)

    def test_no_temporary_booking_link_or_stub(self):
        before="<p>before</p>"
        for s in ['<!-- STAY:demo -->','<a href="https://travel.rakuten.co.jp/">test</a>',
                  '<a href="https://example.org/">test</a>']:
            after="<p>after</p>"+s
            row=dict(id=2657,ids=[],sample="after",before=sha(before),after=sha(after),
                     edits=[[0,len(before),after]],english=False)
            with self.assertRaises(ValueError):
                t.candidate(before,row)

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, "scripts")
import ctn_measurement_20261229 as m


class TestCTNMeasurement(unittest.TestCase):
    def test_manifest(self):
        path = m.ROOT/"config.json"
        plan = json.loads(path.read_text())
        self.assertEqual(len(m.validate(path, plan)), 42)
        with self.assertRaises(ValueError):
            m.validate(path, dict(plan, targets=plan["read_only"]))

    def test_bytes_and_collision(self):
        src = 'before'+m.SHORT+'after'
        part = ('<!-- wp:loos/button {"btnSize":"l"} -->\n<div class="swell-block-button -size-l">'
                '<a href="https://example.org">【CTN一括車査定】</a><img src="pixel"></div>\n<!-- /wp:loos/button -->')
        slot = part.replace('l"}', 'l","isCount":true}').replace('l"><a', 'l" data-id="ct20-02"><a')
        dest = 'before'+slot+'after'
        t = dict(id=20, button='ct20-02', before=m.sha(src), after=m.sha(dest))
        self.assertEqual(m.build(src,t,part), dest)
        self.assertEqual(m.buttons(dest,t,"https://example.org"), ["ct20-02"])
        for bad in (src+m.SHORT, src+'ct20-02', 'changed'+src):
            with self.assertRaises(ValueError):
                m.build(bad,t,part)
        with self.assertRaises(ValueError):
            m.build(src,t,part.replace("pixel","other"))
        with self.assertRaises(ValueError):
            m.buttons(dest.replace('"isCount":true','"isCount":false'),t,"https://example.org")

    def test_both_slots_and_sidebar(self):
        ad = "https://example.org"
        element = '<div data-id="ct12-01"><a href="https://example.org">【CTN一括車査定】</a></div>'
        pair = element.replace("01","02")+element
        keys = ["ct12-02","ct12-01"]
        m.visible(pair+'<aside><a href="https://example.org">【CTN一括車査定】</a></aside>',keys,ad)
        for bad in (element, pair+element, pair.replace("02","01"), pair.replace(ad,"other"), pair.replace("CTN","")):
            with self.assertRaises(ValueError):
                m.visible(bad,keys,ad)

    def test_rollback_and_concurrent_edit(self):
        t = {"id":77, "slug":"example", "type":"post"}
        orig = dict(id=77,slug='example',title={"raw":"story"},status='publish',
                    content={"raw":"old"},modified_gmt="ts")
        db = copy.deepcopy(orig)
        def post(u,auth,body):
            self.assertEqual(set(body), {"content"})
            db["content"]["raw"] = body["content"]
            return db
        def check(conflict):
            def fail(*args):
                if conflict:
                    db["content"]["raw"] = "manual change"
                raise ValueError("public mismatch")
            with patch.object(m,"prepare",return_value=("ad",{77:orig},{77:"new"})), \
                 patch.object(m,"creative"), patch.object(m,"read",side_effect=lambda *a:copy.deepcopy(db)), \
                 patch.object(m,"verify",side_effect=fail), tempfile.TemporaryDirectory() as temp:
                with self.assertRaisesRegex(ValueError,"public mismatch"):
                    m.run({"read_only":[],"targets":[t]},[t],None,(None,post,lambda _:1,m.SITE),None,Path(temp)/'audit.md')
        check(False)
        self.assertEqual(db["content"]["raw"],"old")
        check(True)
        self.assertEqual(db["content"]["raw"],"manual change")

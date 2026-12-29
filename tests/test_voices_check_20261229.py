import json,sys,unittest
sys.path.insert(0,'scripts')
import voices_check_20261229 as v


class CheckPublishedStories(unittest.TestCase):
    def test_scope_and_revision(self):
        f = v.ROOT/'config.json'
        cfg = json.loads(f.read_text())
        edits,posts = v.validate(f,cfg)
        self.assertEqual(len(edits),6)
        self.assertEqual(len(posts),147)
        self.assertTrue(all(t["type"]=="post" for t in posts))
        with self.assertRaises(ValueError):
            v.validate(f,dict(cfg,final={}))

    def test_read_only_audit_rejects_changes(self):
        f = v.ROOT/'config.json'
        cfg = json.loads(f.read_text())
        _,posts = v.validate(f,cfg)
        t = posts[0]
        def get(url,auth):
            return [dict(id=t["id"],slug=t["slug"],status="publish",featured_media=t["media"],
                         title=dict(raw=t["title"]),content=dict(raw="concurrent change"))],{}
        with self.assertRaisesRegex(ValueError,"read-only audit"):
            v.verify_all(posts,cfg["final"],'',get)

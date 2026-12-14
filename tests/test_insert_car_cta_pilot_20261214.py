import copy, json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from insert_car_cta_pilot_20261214 import build, sha, check_rendered
class PilotTest(unittest.TestCase):
    def setUp(self):
        root=Path(__file__).resolve().parents[1]
        self.cfg=json.loads((root/"editorial/car-cta-pilot-fj-20261214/config.json").read_text(encoding="utf-8"))
        self.original="before\n"+self.cfg["anchor"]+"\nafter\n"+"\n".join(x[0] for x in self.cfg["text_edits"])
        self.candidate=self.original.replace(self.cfg["anchor"],self.cfg["anchor"]+self.cfg["insert_after"],1)
        for before,after in self.cfg["text_edits"]:
            self.candidate=self.candidate.replace(before,after,1)
        self.cfg.update(source_sha256=sha(self.original),candidate_sha256=sha(self.candidate))
    def test_exact_reversible_insertion(self):
        self.assertEqual(build(self.original,self.cfg),self.candidate)
        check_rendered(self.candidate,self.cfg)
    def test_source_drift(self):
        with self.assertRaises(RuntimeError): build(self.original+"!",self.cfg)
    def test_duplicate_anchor(self):
        bad=self.original+self.cfg["anchor"]
        self.cfg["source_sha256"]=sha(bad)
        with self.assertRaises(RuntimeError): build(bad,self.cfg)
    def test_bad_rendering(self):
        with self.assertRaises(RuntimeError): check_rendered(self.original,self.cfg)
    def test_candidate_drift(self):
        self.cfg["candidate_sha256"]="0"*64
        with self.assertRaises(RuntimeError): build(self.original,self.cfg)

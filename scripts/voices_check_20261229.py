"""Six reviewed follow-ups. The ending inventory check is read-only."""
import json
import re
from pathlib import Path
from holiday_reading_20261229 import FIELDS, SITE, PUBLIC_MANIFEST, ROOT as ORIGINAL, sha, require, identity
from final_voices_20261229 import run
from insert_car_cta_pilot_20261214 import public_html

ROOT = Path("editorial/voices-check-20261229")
PLAN = "9d76e22dc468d6c831369f000b2809580c7b9886679520f959a44c4385d6e712"


def validate(path, cfg):
    require(path.resolve() == (ROOT/"config.json").resolve(), "package")
    raw = path.read_text(encoding="utf8")
    require(sha(raw) == PLAN and json.loads(raw) == cfg, "revision")
    rows = cfg["targets"]
    require(len(rows) == 6 and {r["id"] for r in rows} == {2874,2881,2956,3608,3816,4256}, "scope")
    source = (ORIGINAL/"published.json").read_text(encoding="utf8")
    require(sha(source) == PUBLIC_MANIFEST, "manifest")
    posts = {t["id"]: t for t in json.loads(source) if t["type"] == "post"}
    require(len(posts) == 147 and set(map(str, posts)) == set(cfg["final"]), "post inventory")
    for r in rows:
        require(all(r[k] == posts[r["id"]][k] for k in ("id","type","slug","url","media","title"))
                and cfg["final"][str(r["id"])] == r["after"], "target")
    return rows, list(posts.values())


def verify_all(posts, expected, auth, get):
    slots = []
    for start in range(0,len(posts),6):
        group = posts[start:start+6]
        ids = ",".join(str(t["id"]) for t in group)
        data,_ = get(SITE+"/wp-json/wp/v2/posts?context=edit&status=publish&per_page=6&_fields="+FIELDS+"&include="+ids,auth)
        result = {r["id"]:r for r in data}
        for t in group:
            i = t["id"]
            row = result[i]
            body = row["content"]["raw"]
            require(identity(row,t) and sha(body) == expected[str(i)], f"read-only audit {i}")
            found = re.findall(r'<div class="swell-block-button [^"]*" data-id="([^"]+)">',body)
            require(len(found) == body.count("<!-- wp:loos/button "), f"slot count {i}")
            slots.extend(found)
            print("POST_MATCH",i,sha(body),flush=True)
    require(len(slots) == len(set(slots)) == 134, "button inventory")
    return len(slots)


def apply(path,cfg,auth,api):
    rows,posts = validate(path,cfg)
    report = Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    run(rows,auth,api,public_html,report)
    slots = verify_all(posts,cfg["final"],auth,api[0])
    line = f"Final read-only WordPress comparison: {len(posts)} published posts, {slots} unique SWELL button IDs."
    print(line,flush=True)
    with report.open("a",encoding="utf8") as f:
        f.write("\n"+line+"\n")

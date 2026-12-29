"""Polish existing stories. Only content can change; all links and tracked material are immutable."""
import html
import json
import re
import time
from pathlib import Path
from collections import Counter

from holiday_reading_20261229 import FIELDS, SITE, sha, require, identity, read, same, url, build
from trip_gear_20261229 import links, visible
from insert_car_cta_pilot_20261214 import public_html

ROOT = Path("editorial/final-voices-20261229")
PLAN = "d0f41ef38b29a2a28b27473876edaef3dcd866e83da40427ebbc400bf1628e51"
SLOT = (r'<!-- wp:loos/button (.*?) -->\s*<div class="swell-block-button [^"]*" '
        r'data-id="([^"]+)">(.*?)</div>\s*<!-- /wp:loos/button -->')
FIXED = [r'<a\b.*?</a>', r'<!-- wp:embed\b.*?<!-- /wp:embed -->', r'<figure\b.*?</figure>',
         r'<!-- (?!/?wp:).*?-->', r'\b(?:href|src)="[^"]+"']


def validate(path, cfg):
    require(path.resolve() == (ROOT/"config.json").resolve(), "wrong package")
    body = path.read_text(encoding="utf8")
    require(sha(body) == PLAN and json.loads(body) == cfg, "unreviewed revision")
    items = []
    for n, digest in enumerate(cfg["files"]):
        text = (ROOT/f"edits-{n:02d}.json").read_text(encoding="utf8")
        require(sha(text) == digest, "unreviewed file")
        items.extend(json.loads(text))
    require(len(items) == len({t["id"] for t in items}) == cfg["count"], "scope")
    ids = [k for t in items for k in t["ids"]]
    require(len(ids) == len(set(ids)) == cfg["buttons"], "inventory")
    for t in items:
        require(t["type"] == "post" and t["url"].startswith(SITE+"/") and
                t["before"] != t["after"], "identity")
    return items


def button_links(body, t):
    slots = re.findall(SLOT, body, re.S)
    require([k for _,k,_ in slots] == t["ids"] and len(slots) == body.count("<!-- wp:loos/button "), "slot order")
    buttons = {}
    for attrs, k, content in slots:
        require(json.loads(attrs)["isCount"] is True and body.count('data-id="'+k+'"') == 1, "counter")
        href, = links(content)
        buttons[k] = html.unescape(href)
    return buttons


def candidate(raw, t):
    if sha(raw) == t["after"]:
        result = raw
    else:
        result = build(raw, t, proof=not t["fresh"])
        for pat in FIXED:
            require(Counter(re.findall(pat, raw, re.I|re.S)) ==
                    Counter(re.findall(pat, result, re.I|re.S)), "immutable content")
    require("<!-- STAY:" not in result, "unpublished marker")
    require(t["english"] == ("discovercars.com/" in result), "rental note")
    button_links(result, t)
    return result


def prepare(items,get,auth):
    schema,_=get(SITE+"/wp-json/wp/v2/block-types/loos/button?context=edit",auth)
    attrs=schema["attributes"]
    require(attrs["isCount"]["type"]=="boolean" and attrs["btnId"]["attribute"]=="data-id","SWELL schema")
    rows={}
    candidates={}
    for idx in range(0,len(items),6):
        group=items[idx:idx+6]
        ids=",".join(str(t['id']) for t in group)
        data,_=get(SITE+"/wp-json/wp/v2/posts?context=edit&status=publish&per_page=6&_fields="+FIELDS+"&include="+ids,auth)
        source={r["id"]:r for r in data}
        for t in group:
            i=t['id']
            row=source[i]
            require(identity(row,t),f"metadata {i}")
            rows[i]=row
            candidates[i]=candidate(row["content"]["raw"],t)
    return rows,candidates


def save_one(t,base,result,get,post,auth,fetch,attempted):
    i=t["id"]
    fresh=read(t,get,auth)
    require(same(fresh,base) and fresh["modified_gmt"]==base["modified_gmt"]
            and fresh["content"]["raw"]==base["content"]["raw"],f"concurrent change {i}")
    if fresh["content"]["raw"]!=result:
        attempted.append(t)
        resp=post(url(t),auth,{"content":result})
        require((resp["id"],resp["slug"],resp["status"])==(i,t["slug"],"publish"),"write identity")
    row=read(t,get,auth)
    require(same(row,base) and row["content"]["raw"]==result, f"saved content {i}")
    buttons=button_links(result,t)
    visible(row["content"]["rendered"],t,buttons,False)
    for n in range(3):
        try:
            page=fetch(t["url"]+"?tsq_voice="+t["after"][:14]+"-"+str(n))
            visible(page,t,buttons,True)
            positions = [page.index('data-id="'+k+'"') for k in buttons]
            require(positions == sorted(positions), "live order")
            return
        except (ValueError, OSError, RuntimeError):
            if n==2:
                raise
            time.sleep(n+2)


def run(items,auth,api,fetch,report):
    get,post,counts,site=api
    require(site==SITE,"site")
    before=counts(auth)
    rows,candidates=prepare(items,get,auth)
    print("VOICES_PRECHECK",len(rows),before,flush=True)
    completed=[]
    for pos in range(0,len(items),4):
        group=items[pos:pos+4]
        attempted=[]
        try:
            for t in group:
                i=t["id"]
                print("CHECKING",i,flush=True)
                save_one(t,rows[i],candidates[i],get,post,auth,fetch,attempted)
            require(counts(auth)==before,"public totals changed")
        except Exception:
            for t in reversed(attempted):
                i=t["id"]
                try:
                    cur=read(t,get,auth)
                    base=rows[i]
                    if same(cur,base) and cur["content"]["raw"]==candidates[i]:
                        post(url(t),auth,{"content":base["content"]["raw"]})
                        cur=read(t,get,auth)
                        require(same(cur,base) and cur["content"]["raw"]==base["content"]["raw"],"restore review")
                        print("RESTORED",i,flush=True)
                    else:
                        print("NO_ROLLBACK_WRITE",i,flush=True)
                except Exception:
                    print("NEEDS_REVIEW",i,flush=True)
            raise
        for t in group:
            slots=",".join(t["ids"]) or "editorial"
            print("VOICES_VERIFIED",t["id"],t["after"],slots,flush=True)
            completed.append(f'- {t["id"]} {t["slug"]} publish · media {t["media"]} · {slots} · {t["after"][:16]}')
        report.write_text(f"# Stories and FAQs 2026-12-29\n\n{len(completed)} public posts verified. {before}\n\n"+"\n".join(completed)+"\n",encoding="utf8")
    print("VOICES_DONE",len(completed),flush=True)


def apply(path,cfg,auth,api):
    items=validate(path,cfg)
    report=Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    run(items,auth,api,public_html,report)

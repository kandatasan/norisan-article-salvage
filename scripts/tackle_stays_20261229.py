"""Publish the five tackle edits and eight accommodation stories from the reviewed baseline."""
import html
import json
import re
from pathlib import Path
from collections import Counter

from holiday_reading_20261229 import FIELDS, SITE, sha, require, identity, read, same, url
from trip_gear_20261229 import build, button_links, save_one, links
from insert_car_cta_pilot_20261214 import public_html

ROOT = Path("editorial/tackle-stays-20261229")
PLAN = "0716358debe4b7c4abdafd08a37e4101659f70caa2f4d563a8a0556ea7af2ba2"
TACKLE = {1883, 2157, 2622, 2630, 2653}
STORIES = {1939, 2456, 2635, 2657, 2658, 2664, 3384, 4138}
EXISTING = {2456:["hf2456-01"], 2664:["av2664-01"]}
EXTRA = {1939:SITE+"/tottori-drive/", 3384:"https://hoshinoresorts.com/ja/hotels/omo7kochi/"}


def validate(path, cfg):
    require(path.resolve() == (ROOT/"config.json").resolve(), "wrong package")
    body = path.read_text(encoding="utf8")
    require(sha(body) == PLAN and json.loads(body) == cfg, "unreviewed revision")
    rows = cfg["targets"]
    require(len(rows)==13 and {t["id"] for t in rows} == TACKLE | STORIES, "scope")
    for t in rows:
        i=t["id"]
        require(t["type"]=="post" and t["url"]==SITE+"/"+t["slug"]+"/" and not t["english"], "post")
        require(t["ids"]==([f"am{i}-01"] if i in TACKLE else EXISTING.get(i,[])), "button inventory")
    return rows


def candidate(raw,t):
    out=build(raw,t)
    i=t["id"]
    require("STAY:" not in out and "travel.rakuten" not in out and "afl.rakuten" not in out, "no placeholders or unissued travel links")
    if raw==out:
        return out
    old=Counter(links(raw))
    new=Counter(links(out))
    added=[html.unescape(x) for x in (new-old).elements()]
    require(not old-new, "deleted link")
    if i in TACKLE:
        require(added == [button_links(out,t)[t["ids"][0]]], "unexpected fishing link")
    else:
        require(added == ([EXTRA[i]] if i in EXTRA else []), "unexpected travel link")
    for block in re.findall(r"<!-- wp:loos/button .*?<!-- /wp:loos/button -->",raw,re.S):
        require(out.count(block)==1,"existing button changed")
    return out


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


def run(items,auth,api,fetch,report):
    get,post,counts,site=api
    require(site==SITE,"site")
    before=counts(auth)
    rows,candidates=prepare(items,get,auth)
    print("TACKLE_PRECHECK",len(rows),before,flush=True)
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
            print("TACKLE_VERIFIED",t["id"],t["after"],slots,flush=True)
            completed.append(f'- {t["id"]} {t["slug"]} publish · media {t["media"]} · {slots} · {t["after"][:16]}')
        report.write_text(f"# Tackle and stays 2026-12-29\n\n{len(completed)} public posts verified. {before}\n\n"+"\n".join(completed)+"\n",encoding="utf8")
    print("TACKLE_DONE",len(completed),flush=True)


def apply(path,cfg,auth,api):
    items=validate(path,cfg)
    report=Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    run(items,auth,api,public_html,report)

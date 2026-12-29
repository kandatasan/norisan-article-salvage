"""Exact, reversible 2026-12-29 edit to published trip/food/fishing articles only."""
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from collections import Counter

from holiday_reading_20261229 import FIELDS, SITE, sha, require, read, identity, same, url, readable
from insert_car_cta_pilot_20261214 import public_html

ROOT = Path("editorial/trip-gear-20261229")
PLAN = "dcc0c5df2d3bd1db9a6de5d61400079168b2c25648d8f862ad25f58d156db549"
DC = 'https://www.discovercars.com/?a_aid=tsurikue'
AA = 'Amazonのアソシエイトとして、つりくえ！は適格販売により収入を得ています。'
HOSTS = {"am":"www.amazon.co.jp","av":"px.a8.net","hf":"www.hafh.com","rk":"item.rakuten.co.jp"}


def validate(path, cfg):
    require(path.resolve() == (ROOT/"config.json").resolve(), "wrong package")
    text = path.read_text(encoding="utf8")
    require(sha(text) == PLAN and json.loads(text) == cfg, "unreviewed package")
    items = cfg["targets"]
    require(len(items) == len({t["id"] for t in items}) == 31, "scope")
    require(sum(t["english"] for t in items) == 11, "English set")
    ids = [k for t in items for k in t["ids"]]
    require(len(set(ids)) == 17 and Counter(k[:2] for k in ids) == {"am":10,"av":5,"hf":1,"rk":1}, "slots")
    for t in items:
        require(t["type"] == "post" and t["url"].startswith(SITE+"/") and
                all(re.fullmatch(r'(am|av|hf|rk)'+str(t["id"])+r'-\d\d',k) for k in t["ids"]), "identity")
    return items


def links(body):
    return re.findall(r'<a\b[^>]*?href="([^"]+)"',body)


def button_links(body, t):
    boxes = re.findall(r'<!-- wp:loos/button (.*?) -->\s*<div class="swell-block-button [^"]*" data-id="([^"]+)">(.*?)</div>\s*<!-- /wp:loos/button -->',body,re.S)
    require([k for _,k,_ in boxes] == t["ids"] and body.count("<!-- wp:loos/button ") == len(boxes), "slot order")
    out = {}
    for attrs, bid, inner in boxes:
        href, = links(inner)
        href = html.unescape(href)
        u = urlsplit(href)
        require(json.loads(attrs)["isCount"] is True and body.count('data-id="'+bid+'"')==1, "untracked")
        require(u.scheme=="https" and u.netloc==HOSTS[bid[:2]], "wrong host")
        if bid.startswith("am"):
            params=parse_qs(u.query)
            require(u.path=="/s" and params.get("tag")==["tsurikue-22"] and params.get("k")
                    and 'rel="sponsored nofollow noopener noreferrer"' in inner and AA in body, "product disclosure")
        elif bid.startswith("rk"):
            require(href=="https://item.rakuten.co.jp/upis777/1444/", "rod variant")
        elif bid.startswith("hf"):
            require(href=="https://www.hafh.com/invite/PGFTCS?openExternalBrowser=1" and
                    "私にも特典" in body and "招待条件" in inner, "referral mismatch")
        elif bid.startswith("av"):
            require("a8ejpredirect=https%3A%2F%2Fwww.asoview.com%2F" in href and "広告" in body, "ticket")
        out[bid]=href
    return out


def build(s,t):
    if sha(s)==t["after"]:
        result=s
    else:
        require(sha(s)==t["before"],f'source drift {t["id"]}')
        pos=0
        parts=[]
        for a,b,new in t["edits"]:
            require(pos<=a<=b<=len(s), "edit bounds")
            parts.extend([s[pos:a],new])
            pos=b
        result="".join(parts)+s[pos:]
        require(sha(result)==t["after"],"revision")
        protected=r'<(?:img|source|audio|video|iframe|embed|form)\b[^>]*>|<(?:script|style)\b.*?</(?:script|style)>|\[blog_parts\b[^]]*\]'
        require(re.findall(protected,result,re.S|re.I)==re.findall(protected,s,re.S|re.I),"protected content")
        if t["english"]:
            require(re.findall('<[^>]*>',result)==re.findall('<[^>]*>',s), "English markup")
        if t["id"] in (2408,2927):
            ads=r'<a href="https://px\.a8\.net/[^"]+"[^>]*>.*?</a>'
            require(re.findall(ads,result,re.S)==re.findall(ads,s,re.S),"A8 material")
    require(t["sample"] in readable(result), "missing passage")
    button_links(result,t)
    return result


def english(page):
    normalized = html.unescape(page)
    parts = ['data-tsurikue-en-driving="v1"', 'A Small Note from Me',
             'This is an affiliate link.', 'tsurikue-en-rental-button', 'href="'+DC+'"']
    require(all(normalized.count(k)==1 for k in parts[:3]+[parts[-1]]) and parts[3] in normalized,
            "licence note, disclosure or booking link")
    require(normalized.index(parts[0])<normalized.index(parts[1])<normalized.index(parts[-1]),"licence note order")


def visible(page,t,buttons,public):
    require(t["sample"] in readable(page), "missing live text")
    for k,href in buttons.items():
        matches=re.findall(r'<div\b[^>]*\bdata-id="'+re.escape(k)+r'"[^>]*>(.*?)</div>',page,re.S)
        require(len(matches)==1 and [html.unescape(h) for h in links(matches[0])]==[href], "live slot "+k)
        if k.startswith("am"):
            require(AA in page,"disclosure "+k)
    if public and t["english"]:
        english(page)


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
            candidates[i]=build(row["content"]["raw"],t)
    original=button_links(candidates[2408],next(t for t in items if t["id"]==2408))
    require(list(original.values())[0] == button_links(candidates[2664],next(t for t in items if t["id"]==2664))["av2664-01"],"ticket URL")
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
            page=fetch(t["url"]+"?tsq_trip="+t["after"][:14]+"-"+str(n))
            visible(page,t,buttons,True)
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
    print("TRIP_PRECHECK",len(rows),before,flush=True)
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
            slots=",".join(t["ids"]) or ("licence + disclosure + DiscoverCars" if t["english"] else "editorial")
            print("TRIP_VERIFIED",t["id"],t["after"],slots,flush=True)
            completed.append(f'- {t["id"]} {t["slug"]} publish · media {t["media"]} · {slots} · {t["after"][:16]}')
        report.write_text(f"# Travel and gear 2026-12-29\n\n{len(completed)} public posts verified. {before}\n\n"+"\n".join(completed)+"\n",encoding="utf8")
    print("TRIP_DONE",len(completed),flush=True)


def apply(path,cfg,auth,api):
    items=validate(path,cfg)
    report=Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    run(items,auth,api,public_html,report)

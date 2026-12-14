"""Unify all existing counted Gulliver article captions, without touching buttons."""
import hashlib, html, json, re
from pathlib import Path
from car_cta_mobile_batch_20261214 import meta
from insert_car_cta_pilot_20261214 import public_html, check_rendered
from gulliver_copy_benefit_20261214 import COPY, CAPTION, AD

IDS={2329,2517,2870,2874,2881,2886,2897,2902,2907,2948,2956,2962,2975,3570,3601,3604,3606,3608,3611,3835,3863,3945,3965,3973,4004,4256,4264,4268,4261,3950,3934,3816}
MARK='4B65SD+8DUSHE+9QU+NVHCY'
CENTER=re.compile(r'(\n\n<!-- wp:paragraph \{"style":\{"typography":\{"textAlign":"center"\}\},"fontSize":"small"\} -->\n<p class="has-text-align-center has-small-font-size">)([^<]+)(</p>\n<!-- /wp:paragraph -->)')
CUSTOM=re.compile(r'\n\n<!-- wp:html -->\n<div class="tsq-cta-microcopy tsq-cta-bottom"[^>]*>.*?</div>\s*<!-- /wp:html -->',re.S)
PLAIN_EXPLICIT={4256:"gu4256-03",4264:"gu4264-03",4268:"gu4268-03",4261:"gu4261-01"}
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def blocks(body):
    found=[]
    for m in re.finditer(r'<!-- wp:loos/button\b.*?<!-- /wp:loos/button -->',body,re.S):
        if MARK not in m.group():continue
        a=re.search(r'data-id="([^"]+)"',m.group())
        if not a or AD not in m.group() or '"isCount":true' not in m.group(): raise RuntimeError("unrecognized Gulliver button")
        found.append((a.group(1),m))
    return found
def build(current,t):
    if sha(current)!=t["source_sha256"]: raise RuntimeError("source SHA drift "+str(t["post_id"]))
    found=blocks(current)
    if sorted(i for i,_ in found)!=sorted(t["button_ids"]):raise RuntimeError("button inventory drift")
    revised=current; changes=[]
    for bid,m in reversed(found):
        end=m.end(); suffix=current[end:]; old=""; mode=""
        center=CENTER.match(suffix); custom=CUSTOM.match(suffix)
        if center:
            old=center.group();mode="replace_centered"
            if center.group(2)==COPY: continue
        elif custom:
            if bid not in {"gu3945-03","gu3973-03"}:raise RuntimeError("unexpected custom caption")
            old=custom.group();mode="replace_custom"
        elif re.match(r'\n\n<!-- wp:heading\b',suffix):
            mode="insert_before_heading"
        elif PLAIN_EXPLICIT.get(t["post_id"])==bid and re.match(r'\n{1,2}<!-- wp:paragraph -->',suffix):
            mode="insert_preserve_note"
        else:raise RuntimeError("unrecognized caption boundary "+bid+" "+repr(suffix[:100]))
        revised=revised[:end]+CAPTION+revised[end+len(old):]
        changes.append((bid,mode,old))
    # Restore each changed caption by its original button ID and verify byte-for-byte equality.
    reverse=revised
    for bid,mode,old in changes:
        m=[m for i,m in blocks(reverse) if i==bid][0];end=m.end()
        if not reverse[end:].startswith(CAPTION):raise RuntimeError("reverse drift")
        reverse=reverse[:end]+old+reverse[end+len(CAPTION):]
    if reverse!=current or [m.group() for _,m in blocks(revised)]!=[m.group() for _,m in found]:raise RuntimeError("button or reverse mismatch")
    return revised,[(i,mode) for i,mode,_ in changes]
def inventory(cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    expected={t["post_id"]:sorted(t["button_ids"]) for t in cfg["targets"]}
    current={}; posts=[]
    for page in range(1,20):
        rows,headers=get(site+"/wp-json/wp/v2/posts?context=edit&status=publish&per_page=100&page="+str(page)+"&_fields=id,slug,content",auth)
        posts.extend(rows)
        for r in rows:
            b=blocks(r["content"]["raw"])
            if b:current[r["id"]]=sorted(i for i,_ in b)
        total=next((int(v) for k,v in headers.items() if k.lower()=="x-wp-totalpages"),None)
        if total is None:raise RuntimeError("pagination unavailable")
        if page>=total:break
    if current!=expected or len(posts)!=counts(auth)["published_posts"]:raise RuntimeError("published button inventory changed")
    print("ALL_GULLIVER_INVENTORY",json.dumps({"posts":len(current),"buttons":sum(map(len,current.values())),"published_posts":len(posts),"parts_4172_4507_refs":[r["id"] for r in posts if re.search(r'blog_parts\s+id=["\']?(?:4172|4507)\b',r["content"]["raw"])]}),flush=True)
def preflight(cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    targets=cfg["targets"]
    if cfg["text"]!=COPY or len(targets)!=32 or {t["post_id"] for t in targets}!=IDS or sum(len(t["button_ids"]) for t in targets)!=58:raise RuntimeError("target scope drift")
    inventory(cfg,auth,api)
    plans=[]
    for t in targets:
        row=fetch(t["post_id"],auth)
        if (row["id"],row["slug"],row["status"])!=(t["post_id"],t["slug"],"publish"):raise RuntimeError("identity drift")
        current=row["content"]["raw"]; updated,changes=build(current,t)
        plans.append((t,row,current,updated,changes))
        print("ALL_GULLIVER_PLAN",json.dumps({"post":t["post_id"],"changes":changes,"hash":sha(updated)},ensure_ascii=False),flush=True)
    if sum(len(p[4]) for p in plans)!=51:raise RuntimeError("expected 51 remaining caption edits")
    return plans
def verify(rendered,t):
    for bid in t["button_ids"]:
        check_rendered(rendered,{"button_id":bid,"ad_url":AD})
        m=re.search(r'<div\b[^>]*\bdata-id="'+re.escape(bid)+r'"[^>]*>.*?</div>\s*(?:<!--.*?-->\s*)*<p\b([^>]*)>(.*?)</p>',rendered,re.S)
        if not m or not all(c in m[1] for c in ("has-text-align-center","has-small-font-size")) or html.unescape(m[2]).strip()!=COPY:raise RuntimeError("caption rendering drift "+bid)
def apply(config_path,cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    plans=preflight(cfg,auth,api);before=counts(auth);reports=[]
    for t,row,current,updated,changes in plans:
        pid=t["post_id"]; attempted=False
        try:
            fresh=fetch(pid,auth)
            if not meta(fresh,row) or fresh["content"]["raw"]!=current:raise RuntimeError("concurrent edit")
            if changes:
                attempted=True
                response=post(site+"/wp-json/wp/v2/posts/"+str(pid),auth,{"content":updated})
                if (response["id"],response["slug"],response["status"])!=(pid,t["slug"],"publish"):raise RuntimeError("save identity")
            saved=fetch(pid,auth)
            if not meta(saved,row) or saved["content"]["raw"]!=updated or counts(auth)!=before:raise RuntimeError("readback drift")
            verify(saved["content"]["rendered"],t)
            verify(public_html(site+"/"+t["slug"]+"/?tsq_all_gulliver=20261214"),t)
            report={"post":pid,"slug":t["slug"],"buttons":t["button_ids"],"changed":len(changes),"public_html_verified":True,"after":sha(updated)}
            reports.append(report);print("ALL_GULLIVER_VERIFIED",json.dumps(report,ensure_ascii=False),flush=True)
        except Exception:
            if attempted:
                now=fetch(pid,auth)
                if meta(now,row) and now["content"]["raw"]==updated:
                    post(site+"/wp-json/wp/v2/posts/"+str(pid),auth,{"content":current})
                    restored=fetch(pid,auth)
                    if not meta(restored,row) or restored["content"]["raw"]!=current:raise RuntimeError("rollback failed")
                    print("ALL_GULLIVER_ROLLBACK",pid,flush=True)
                elif meta(now,row) and now["content"]["raw"]==current:print("ALL_GULLIVER_NO_WRITE",pid,flush=True)
                else:print("ALL_GULLIVER_ROLLBACK_SKIPPED_DRIFT",pid,flush=True)
            # Earlier independently verified posts remain applied; stop on the first failed post.
            raise
    out=Path("reports")/config_path.parent.name;out.mkdir(parents=True,exist_ok=True)
    (out/"summary.md").write_text("# Verified Gulliver captions\n\n"+json.dumps(reports,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return reports

"""Align the sixteen newly added CTN captions; preserve every other block."""
import hashlib, html, json, re
from pathlib import Path
from insert_car_cta_pilot_20261214 import public_html, check_rendered
from car_cta_mobile_batch_20261214 import meta

TARGETS={i:"ct"+str(i)+"-01" for i in (3950,3608,3778,3774,2329,2902,2874,3934,2907,2870,3816,2975,4268,3767,4261,3777)}
COPY="申込み後の連絡は最大3社から。"
AD="https://px.a8.net/svt/ejp?a8mat=3Z8YF4+7VEF1M+5I4S+5YRHE"
PLAIN='\n\n<!-- wp:paragraph -->\n<p>'+COPY+'</p>\n<!-- /wp:paragraph -->'
CAPTION='\n\n<!-- wp:paragraph {"style":{"typography":{"textAlign":"center"}},"fontSize":"small"} -->\n<p class="has-text-align-center has-small-font-size">'+COPY+'</p>\n<!-- /wp:paragraph -->'
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def build(current,t):
    if sha(current)!=t["source_sha256"]: raise RuntimeError("source drift")
    bid=t["button_id"]
    blocks=[m for m in re.finditer(r'<!-- wp:loos/button\b.*?<!-- /wp:loos/button -->',current,re.S) if 'data-id="'+bid+'"' in m.group()]
    if len(blocks)!=1 or AD not in blocks[0].group() or '"isCount":true' not in blocks[0].group(): raise RuntimeError("button drift")
    end=blocks[0].end()
    suffix=current[end:]
    if t["mode"]!="replace_plain": raise RuntimeError("unexpected mode")
    old=PLAIN
    if not suffix.startswith(old): raise RuntimeError("caption drift "+bid)
    updated=current[:end]+CAPTION+current[end+len(old):]
    if updated[:end]+old+updated[end+len(CAPTION):]!=current: raise RuntimeError("reverse failed")
    return updated

def preflight(cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    if cfg["text"]!=COPY or len(cfg["targets"])!=len(TARGETS) or {t["post_id"]:t["button_id"] for t in cfg["targets"]}!=TARGETS: raise RuntimeError("target drift")
    part,_=get(site+"/wp-json/wp/v2/blog_parts/4521?context=edit&_fields=id,status,content",auth)
    if (part["id"],part["status"])!=(4521,"publish") or AD not in part["content"]["raw"] or "【CTN一括車査定】" not in part["content"]["raw"]: raise RuntimeError("CTN material drift")
    plans=[]
    for t in cfg["targets"]:
        row=fetch(t["post_id"],auth)
        if (row["id"],row["slug"],row["status"],row["featured_media"],html.unescape(raw(row,"title")))!=(t["post_id"],t["slug"],"publish",t["featured_media"],t["title"]): raise RuntimeError("identity drift")
        current=row["content"]["raw"]; updated=build(current,t)
        plans.append((t,row,current,updated))
        print("CTN_ALIGN_PREFLIGHT",t["post_id"],sha(current),sha(updated),flush=True)
    return plans

def verify(rendered,t):
    bid=t["button_id"]
    check_rendered(rendered,{"button_id":bid,"ad_url":AD})
    match=re.search(r'<div\b[^>]*\bdata-id="'+re.escape(bid)+r'"[^>]*>.*?</div>\s*(?:<!--.*?-->\s*)*<p\b([^>]*)>(.*?)</p>',rendered,re.S)
    if not match or not all(c in match[1] for c in ("has-text-align-center","has-small-font-size")) or html.unescape(match[2]).strip()!=COPY: raise RuntimeError("rendered caption mismatch "+bid)

def apply(config_path,cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    plans=preflight(cfg,auth,api); before_counts=counts(auth); attempted=[]; reports=[]
    try:
        for t,row,current,updated in plans:
            pid=t["post_id"]
            fresh=fetch(pid,auth)
            if not meta(fresh,row) or fresh["content"]["raw"]!=current: raise RuntimeError("concurrent edit")
            attempted.append((t,row,current,updated))
            response=post(site+"/wp-json/wp/v2/posts/"+str(pid),auth,{"content":updated})
            if (response["id"],response["slug"],response["status"])!=(pid,t["slug"],"publish"): raise RuntimeError("save identity")
            saved=fetch(pid,auth)
            if not meta(saved,row) or saved["content"]["raw"]!=updated or counts(auth)!=before_counts: raise RuntimeError("readback drift")
            verify(saved["content"]["rendered"],t)
            verify(public_html(site+"/"+t["slug"]+"/?tsq_ctn_align=20261214"),t)
            report={"post_id":pid,"slug":t["slug"],"button_id":t["button_id"],"before":sha(current),"after":sha(updated),"public_html_verified":True,"public_counts":before_counts}
            reports.append(report); print("CTN_ALIGN_VERIFIED",json.dumps(report,ensure_ascii=False),flush=True)
        out=Path("reports")/config_path.parent.name;out.mkdir(parents=True,exist_ok=True)
        (out/"summary.md").write_text("# CTN caption alignment verified\n\n"+json.dumps(reports,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return reports
    except Exception:
        for t,row,current,updated in reversed(attempted):
            now=fetch(t["post_id"],auth)
            if meta(now,row) and now["content"]["raw"]==updated:
                post(site+"/wp-json/wp/v2/posts/"+str(t["post_id"]),auth,{"content":current})
                restored=fetch(t["post_id"],auth)
                if not meta(restored,row) or restored["content"]["raw"]!=current: raise RuntimeError("rollback failure")
                print("CTN_ALIGN_ROLLBACK",t["post_id"],flush=True)
            elif meta(now,row) and now["content"]["raw"]==current: print("CTN_ALIGN_NO_WRITE",t["post_id"],flush=True)
            else: print("CTN_ALIGN_ROLLBACK_SKIPPED_DRIFT",t["post_id"],flush=True)
        raise

"""Exact, reversible two-post CTA and copy edits. No non-target writes."""
import hashlib, html, json, re, urllib.request
from pathlib import Path
from insert_car_cta_pilot_20261214 import public_html, check_rendered

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

KEYS=("id","slug","status","featured_media","categories","author")
ALLOWED_BATCHES={"wave1b":{3950:"lexus-nx-regret",3608:"lexus-lbx-regret"},"wave1c":{3778:"landcruiser-fj-drawbacks",3774:"landcruiser-fj-review"},"wave1d":{2329:"ux300h",2902:"lexus-ux-rear-seat"},"wave1e":{2874:"lexus-ux-poor",3934:"lexus-lbx-interior",2907:"lexus-ux-cargo"},"wave2a":{2870:"lexus-ux-review",3816:"landcruiser-fj-cheap"},"wave2b":{2975:"lexus-ux-model-change",2948:"lexus-ux-used"},"wave2c":{4268:"lexus-nx-rival-suv",3767:"landcruiser-fj-price",4261:"landcruiser-fj-rivals"},"wave2d":{3964:"tanto-6year-review",3981:"tanto-four-adults-rear-seat",3979:"tanto-long-distance"},"wave2e":{3965:"tanto-6years-review",3991:"tanto-interior",3995:"tanto-size",4264:"tanto-rival-cars"},"wave2f":{2886:"lexus-ux-size",2897:"lexus-ux-interior",4256:"lexus-ux-rival-suv",3936:"lexus-lbx-price"},"wave2g":{2881:"lexus-ux-buyer",2240:"ux-mitsumori",2222:"ux-resale",3835:"goodbuy"},"wave2h":{3614:"car-sell-high",3822:"landcruiser-fj-cool",3827:"landcruiser-fj-guide"},"wave3a":{2517:"ux-koukai",3601:"lexus-ux250h-used-vs-ux300h",3606:"lexus-ux-vs-lbx"},"wave3b":{2956:"lexus-ux-price",2962:"lexus-ux-discount",3604:"lexus-ux-vs-nx"},"wave3c":{3611:"lexus-lbx-options",3863:"lexus-lbx-cheap",3945:"lexus-lbx-used",3570:"lexus-ux-emotional-explorer"},"wave3d":{2530:"lexus-spindle-grille-carwash",2575:"ccwatergold",3953:"lmdrive",3973:"tanto-used-best-year",3993:"tanto-tire-size",4004:"tanto-model-history",4026:"tanto-key-battery"}}
CTN="3Z8YF4+7VEF1M+5I4S+5YRHE"
GUL="4B65SD+8DUSHE+9QU+NVHCY"

def button_info(slot):
    mat=CTN if slot["kind"]=="CTN" else GUL
    return {"button_id":slot["id"],"ad_url":"https://px.a8.net/svt/ejp?a8mat="+mat,
            "pixel_url":"https://"+("www18" if mat==CTN else "www15")+".a8.net/0.gif?a8mat="+mat}

def build(current,t):
    if sha(current)!=t["source_sha256"]: raise RuntimeError("source SHA drift")
    revised=current
    for slot in t["patches"]:
        a,f=slot["anchor"],slot["insert_after"]
        b=button_info(slot)
        if revised.count(a)!=1 or b["button_id"] in revised or f.count("<div ")!=1 or f.count("</div>")!=1 or f.count(b["ad_url"])!=1 or f.count(b["pixel_url"])!=1 or f.count('data-id="'+b["button_id"]+'"')!=1 or '"isCount":true' not in f:
            raise RuntimeError("CTA anchor, material or structure drift")
        revised=revised.replace(a,a+f,1)
    for a,b in t["text_edits"]:
        if not a or not b or a==b or revised.count(a)!=1: raise RuntimeError("copy anchor drift")
        if re.findall(r"<[^>]+>",a)!=re.findall(r"<[^>]+>",b): raise RuntimeError("copy edit changes markup")
        revised=revised.replace(a,b,1)
    rev=revised
    for a,b in reversed(t["text_edits"]):
        if rev.count(b)!=1: raise RuntimeError("copy reversal ambiguity")
        rev=rev.replace(b,a,1)
    for slot in reversed(t["patches"]):
        f=slot["insert_after"]
        if rev.count(f)!=1: raise RuntimeError("CTA reversal ambiguity")
        rev=rev.replace(f,"",1)
    if rev!=current or sha(revised)!=t["candidate_sha256"]: raise RuntimeError("reverse or candidate SHA mismatch")
    return revised

def meta(row,original):
    return all(row.get(k)==original.get(k) for k in KEYS) and row["title"]["raw"]==original["title"]["raw"]

def verify_material(cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    part,_=get(site+"/wp-json/wp/v2/blog_parts/4521?context=edit&_fields=id,status,content",auth)
    if (part["id"],part["status"])!=(4521,"publish"): raise RuntimeError("CTN part drift")
    ctn=part["content"]["raw"]
    g=fetch(3608,auth)["content"]["raw"]
    schema,_=get(site+"/wp-json/wp/v2/block-types/loos/button?context=edit",auth)
    attrs=schema["attributes"]
    if attrs["isCount"]["type"]!="boolean" or attrs["btnId"]["attribute"]!="data-id": raise RuntimeError("SWELL schema drift")
    for t in cfg["targets"]:
        for slot in t["patches"]:
            info=button_info(slot); f=slot["insert_after"]
            source=ctn if slot["kind"]=="CTN" else g
            pixels=[x for x in re.findall(r"<img\b[^>]*>",source) if info["pixel_url"] in x]
            if not pixels or not any(x in f for x in pixels): raise RuntimeError("pixel material drift")
            links=[x for x in re.findall(r"<a\b[^>]*>.*?</a>",source,re.S) if info["ad_url"] in x]
            if not links: raise RuntimeError("ad link material drift")
            if slot["kind"]=="CTN" and not any(x in f for x in links): raise RuntimeError("fixed CTN copy drift")
            if slot["kind"]!="CTN" and not any(x.split(">")[0]+">" in f for x in links): raise RuntimeError("Gulliver link attributes drift")

def preflight(cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    if {t["post_id"]:t["slug"] for t in cfg["targets"]} not in ALLOWED_BATCHES.values() or len(cfg["targets"])!=len({t["post_id"] for t in cfg["targets"]}): raise RuntimeError("unexpected target set")
    verify_material(cfg,auth,api)
    result=[]
    for t in cfg["targets"]:
        row=fetch(t["post_id"],auth)
        if (row["id"],row["slug"],row["status"],row["featured_media"],html.unescape(raw(row,"title")))!=(t["post_id"],t["slug"],"publish",t["featured_media"],t["title"]): raise RuntimeError("identity drift")
        current=row["content"]["raw"]
        revised=build(current,t)
        if t["post_id"] in (ALLOWED_BATCHES["wave3a"] | ALLOWED_BATCHES["wave3b"] | ALLOWED_BATCHES["wave3c"] | ALLOWED_BATCHES["wave3d"]):
            if t["patches"]: raise RuntimeError("quality-only scope")
            ads=lambda body: re.findall(r'<!-- wp:loos/button\b.*?<!-- /wp:loos/button -->|<!-- wp:shortcode -->.*?<!-- /wp:shortcode -->',body,re.S)
            if ads(current)!=ads(revised): raise RuntimeError("existing ads or shortcode changed")
        result.append((t,row,current,revised))
        print("BATCH_PREFLIGHT_OK",t["post_id"],sha(current),sha(revised),flush=True)
    return result

def apply(config_path,cfg,auth,api):
    fetch,raw,counts,post,get,site=api
    plans=preflight(cfg,auth,api); before=counts(auth); attempted=[]; reports=[]
    try:
        for t,row,current,revised in plans:
            pid=t["post_id"]; url=site+"/"+t["slug"]+"/"
            old_public=public_html(url+"?tsq_cta_audit=20261214-before")
            if any(s["id"] in old_public for s in t["patches"]): raise RuntimeError("public CTA duplicate")
            fresh=fetch(pid,auth)
            if not meta(fresh,row) or fresh["content"]["raw"]!=current: raise RuntimeError("concurrent edit")
            attempted.append((t,row,current,revised))
            response=post(site+"/wp-json/wp/v2/posts/"+str(pid),auth,{"content":revised})
            if (response["id"],response["slug"],response["status"])!=(pid,t["slug"],"publish"): raise RuntimeError("response identity")
            after=fetch(pid,auth)
            if not meta(after,row) or after["content"]["raw"]!=revised or counts(auth)!=before: raise RuntimeError("saved content or metadata drift")
            visible=public_html(url+"?tsq_cta_audit=20261214-wave1b")
            for s in t["patches"]:
                info=button_info(s); check_rendered(after["content"]["rendered"],info); check_rendered(visible,info)
            if config_path.parent.name in ("car-cta-mobile-wave2d-20261214","car-cta-mobile-wave2e-20261215","car-cta-mobile-wave2f-20261215","car-cta-mobile-wave2g-20261215","car-cta-mobile-wave2h-20261215"):
                for slot in t["patches"]:
                    copy="申込み後の連絡は最大3社から。" if slot["kind"]=="CTN" else "ネット未掲載の中古車も探せる！"
                    for rendered in (after["content"]["rendered"],visible):
                        m=re.search(r'<div\b[^>]*\bdata-id="'+re.escape(slot["id"])+r'"[^>]*>.*?</div>\s*(?:<!--.*?-->\s*)*<p\b([^>]*)>(.*?)</p>',rendered,re.S)
                        if not m or not all(c in m[1] for c in ("has-text-align-center","has-small-font-size")) or html.unescape(m[2]).strip()!=copy: raise RuntimeError("caption render mismatch")
            if config_path.parent.name in ("car-quality-wave3a-20261215","car-quality-wave3b-20261215"):
                for rendered in (after["content"]["rendered"],visible):
                    for text in ("国内販売終了",):
                        if text not in html.unescape(rendered): raise RuntimeError("updated fact missing")
                    if pid==3606 and ("445万円" not in rendered or "482万円" not in rendered): raise RuntimeError("updated LBX price missing")
                    for b in re.finditer(r'<!-- wp:loos/button\b.*?<!-- /wp:loos/button -->',current,re.S):
                        bid=re.search(r'data-id="([^"]+)"',b.group())
                        mat=re.search(r'https://px\.a8\.net/svt/ejp\?a8mat=[^"]+',b.group())
                        if bid and mat: check_rendered(rendered,{"button_id":bid[1],"ad_url":mat[0]})
            if config_path.parent.name=="car-quality-wave3c-20261215":
                facts={3611:("改良前","485万6,300円"),3863:("445万円","482万円","改良前"),3945:("2026年9月","改良前"),3570:("616万円","ベンチレーション")}
                for rendered in (after["content"]["rendered"],visible):
                    if any(f not in html.unescape(rendered) for f in facts[pid]): raise RuntimeError("historical information missing")
                    for b in re.finditer(r'<!-- wp:loos/button\b.*?<!-- /wp:loos/button -->',current,re.S):
                        bid=re.search(r'data-id="([^"]+)"',b.group())
                        mat=re.search(r'https://px\.a8\.net/svt/ejp\?a8mat=[^"]+',b.group())
                        if bid and mat: check_rendered(rendered,{"button_id":bid[1],"ad_url":mat[0]})
            if config_path.parent.name=="car-quality-wave3d-20261215":
                for rendered in (after["content"]["rendered"],visible):
                    for old,new in t["text_edits"]:
                        if new not in html.unescape(rendered): raise RuntimeError("updated text missing")
                    for b in re.finditer(r'<!-- wp:loos/button\b.*?<!-- /wp:loos/button -->',current,re.S):
                        bid=re.search(r'data-id="([^"]+)"',b.group())
                        mat=re.search(r'https://px\.a8\.net/svt/ejp\?a8mat=[^"]+',b.group())
                        if bid and mat: check_rendered(rendered,{"button_id":bid[1],"ad_url":mat[0]})
            report={"post_id":pid,"slug":t["slug"],"status":"publish","title":t["title"],"featured_media":t["featured_media"],"source_sha256":sha(current),"candidate_sha256":sha(revised),"new_ids":[s["id"] for s in t["patches"]],"public_html_verified":True,"public_counts":before}
            reports.append(report); print("BATCH_VERIFIED",json.dumps(report,ensure_ascii=False),flush=True)
        out=Path("reports") / config_path.parent.name;out.mkdir(parents=True,exist_ok=True)
        (out/"summary.md").write_text("# Verified car CTA batch\n\n"+json.dumps(reports,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return reports
    except Exception:
        for t,row,current,revised in reversed(attempted):
            now=fetch(t["post_id"],auth)
            if meta(now,row) and now["content"]["raw"]==revised:
                post(site+"/wp-json/wp/v2/posts/"+str(t["post_id"]),auth,{"content":current})
                restored=fetch(t["post_id"],auth)
                if not meta(restored,row) or restored["content"]["raw"]!=current: raise RuntimeError("rollback verification failed")
                print("BATCH_ROLLBACK_VERIFIED",t["post_id"],flush=True)
            elif meta(now,row) and now["content"]["raw"]==current: print("BATCH_NO_WRITE",t["post_id"],flush=True)
            else: print("BATCH_ROLLBACK_SKIPPED_DRIFT",t["post_id"],flush=True)
        raise

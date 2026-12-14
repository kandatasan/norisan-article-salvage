"""Guarded single-published-post CTA insertion, first car pilot."""
import hashlib, html, json, re, urllib.request
from pathlib import Path

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

def build(current, cfg):
    anchor, fragment = cfg["anchor"], cfg["insert_after"]
    if sha(current) != cfg["source_sha256"] or current.count(anchor) != 1:
        raise RuntimeError("source or anchor drift")
    if cfg["button_id"] in current or current.count(cfg["ad_url"]) != 0:
        raise RuntimeError("CTA already present")
    updated = current.replace(anchor, anchor + fragment, 1)
    edits = cfg.get("text_edits", [])
    if len(edits) != 5:
        raise RuntimeError("expected five exact mobile copy edits")
    for before, after in edits:
        if not before or not after or before == after or any(c in before+after for c in "<>&") or updated.count(before)!=1 or after in updated:
            raise RuntimeError("mobile copy drift or unsafe text")
        updated=updated.replace(before,after,1)
    reversed_copy=updated
    for before,after in reversed(edits):
        if reversed_copy.count(after)!=1:
            raise RuntimeError("mobile copy not reversible")
        reversed_copy=reversed_copy.replace(after,before,1)
    if sha(updated) != cfg["candidate_sha256"] or reversed_copy.replace(anchor + fragment, anchor, 1) != current:
        raise RuntimeError("candidate hash or reverse check failed")
    if fragment.count("<div ") != 1 or fragment.count("</div>") != 1 or fragment.count('data-id="'+cfg["button_id"]+'"') != 1:
        raise RuntimeError("button markup invalid")
    if fragment.count(cfg["ad_url"]) != 1 or fragment.count(cfg["pixel_url"]) != 1 or '"isCount":true' not in fragment:
        raise RuntimeError("ad or measurement markup invalid")
    return updated

def public_html(url):
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 tsurikue-editorial-verification","Cache-Control":"no-cache"})
    with urllib.request.urlopen(req, timeout=30) as response:
        if response.status != 200: raise RuntimeError("public HTTP status")
        return response.read().decode("utf-8",errors="replace")

def check_rendered(content,cfg):
    pattern=r'<div\b[^>]*\bdata-id="'+re.escape(cfg["button_id"])+r'"[^>]*>.*?</div>'
    matches=re.findall(pattern,content,re.S)
    if len(matches)!=1 or cfg["ad_url"] not in html.unescape(matches[0]):
        raise RuntimeError("counted button missing in rendered content")

def apply(config_path, cfg, auth, api):
    fetch, raw_field, counts, post_json, get_json, site = api
    pid=cfg["post_id"]
    if pid != 3777 or cfg["slug"] != "landcruiser-fj-rear-seat":
        raise RuntimeError("pilot target only")
    keys=("id","slug","status","featured_media","categories","author")
    original=fetch(pid,auth)
    current=original["content"]["raw"]
    title=html.unescape(raw_field(original,"title"))
    if (original["id"],original["slug"],original["status"],original["featured_media"],title)!=(pid,cfg["slug"],"publish",3760,cfg["title"]):
        raise RuntimeError("identity or metadata drift")
    def same_meta(row):
        return all(row.get(k)==original.get(k) for k in keys) and html.unescape(raw_field(row,"title"))==title
    def verify_source():
        part,_=get_json(site+"/wp-json/wp/v2/blog_parts/4521?context=edit&_fields=id,status,content",auth)
        body=part["content"]["raw"]
        fragment=cfg["insert_after"]
        for tag in ("a","img"):
            pat=r'<a\b[^>]*>.*?</a>' if tag=="a" else r'<img\b[^>]*>'
            matching=[x for x in re.findall(pat,body,re.S) if (cfg["ad_url"] if tag=="a" else cfg["pixel_url"]) in x]
            if len(matching)!=1 or matching[0] not in fragment:
                raise RuntimeError("live approved material drift")
        if (part["id"],part["status"])!=(4521,"publish"):
            raise RuntimeError("source part identity drift")
        schema,_=get_json(site+"/wp-json/wp/v2/block-types/loos/button?context=edit",auth)
        attrs=schema["attributes"]
        if attrs["isCount"]["type"]!="boolean" or attrs["btnId"]["attribute"]!="data-id":
            raise RuntimeError("SWELL schema drift")
    verify_source()
    url=site+"/"+cfg["slug"]+"/"
    before_counts=counts(auth)
    if sha(current)==cfg["candidate_sha256"]:
        check_rendered(original["content"]["rendered"],cfg)
        check_rendered(public_html(url+"?tsq_cta_audit=20261214"),cfg)
        print("PILOT_ALREADY_VERIFIED",pid,flush=True)
        return
    updated=build(current,cfg)
    before_public=public_html(url+"?tsq_cta_audit=20261214-before")
    if cfg["button_id"] in before_public: raise RuntimeError("unexpected public button")
    latest=fetch(pid,auth)
    if not same_meta(latest) or latest["content"]["raw"]!=current:
        raise RuntimeError("concurrent edit")
    print("PILOT_PREFLIGHT_OK",pid,sha(current),flush=True)
    try:
        response=post_json(site+"/wp-json/wp/v2/posts/"+str(pid),auth,{"content":updated})
        if (response["id"],response["slug"],response["status"])!=(pid,cfg["slug"],"publish"):
            raise RuntimeError("save response identity mismatch")
        after=fetch(pid,auth)
        if not same_meta(after) or after["content"]["raw"]!=updated or counts(auth)!=before_counts:
            raise RuntimeError("post-save raw or metadata/count mismatch")
        check_rendered(after["content"]["rendered"],cfg)
        check_rendered(public_html(url+"?tsq_cta_audit=20261214-after"),cfg)
        report={"post_id":pid,"slug":cfg["slug"],"status":"publish","title":title,"featured_media":3760,"before_sha256":sha(current),"after_sha256":sha(updated),"button_id":cfg["button_id"],"public_counts":before_counts,"wordpress_write_count":1,"public_html_verified":True}
        out=Path("reports/car-cta-pilot-fj-20261214");out.mkdir(parents=True,exist_ok=True)
        (out/"result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        (out/"summary.md").write_text("# Car CTA pilot verified\n\n"+json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print("PILOT_VERIFIED",json.dumps(report,ensure_ascii=False),flush=True)
        return report
    except Exception:
        now=fetch(pid,auth)
        if same_meta(now) and now["content"]["raw"]==updated:
            post_json(site+"/wp-json/wp/v2/posts/"+str(pid),auth,{"content":current})
            restored=fetch(pid,auth)
            if not same_meta(restored) or restored["content"]["raw"]!=current:
                raise RuntimeError("rollback verification failed")
            print("PILOT_ROLLBACK_VERIFIED",pid,flush=True)
        elif same_meta(now) and now["content"]["raw"]==current:
            print("PILOT_NO_WRITE",pid,flush=True)
        else:
            print("PILOT_ROLLBACK_SKIPPED_DRIFT",pid,flush=True)
        raise

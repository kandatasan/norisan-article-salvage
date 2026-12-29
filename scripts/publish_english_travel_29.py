"""Publish only the three approved, matching translations created and checked in #995 and #996."""
import json
import re
import time
import urllib.request
from pathlib import Path

from insert_car_cta_pilot_20261214 import public_html, sha
from publish_english_three_20261229 import (
    SITE, alternate, check, endpoint, english,
    norm, read, snapshot,
)
from publish_english_travel_23 import (
    MEDIA, check_video_headers, identity, source, verify_http,
)
from publish_english_travel_26 import OLD as EARLY, IDS as PREVIOUS

ROOT = Path("editorial/publish-english-travel-29")
HASH = "04a4bfd2e654de87878095450f803201747b68481ee201035195529262554ea3"
OLD = EARLY | set(PREVIOUS)
IDS = (5137, 5135, 5136)


def plan(path, config):
    check(path.resolve() == (ROOT/"config.json").resolve(), "wrong file")
    raw = path.read_text(encoding="utf-8")
    check(sha(raw) == HASH and json.loads(raw) == config, "unexpected plan")
    targets = json.loads(raw)["targets"]
    check(tuple(t["id"] for t in targets) == IDS, "wrong post IDs")
    for t in targets:
        folder = ROOT.parent/t["slug"]
        cfg = json.loads((folder/"config.json").read_text(encoding="utf-8"))
        body = cfg["salvage_marker"]+"\n"+cfg["editorial_marker"]+"\n"+(folder/"content.html").read_text(encoding="utf8").strip()+"\n"
        check(sha(body) == t["bodyhash"] and t["title"] == cfg["title"], "unreviewed story")
        check(t["url"] == SITE+"/en/"+t["path"]+"/" and t["slug"] == t["path"]+"-english", "URL")
        check(t["media"] == cfg["featured_media"] and cfg["categories"] == [49], "metadata")
        for kind,key in (("image","photos"),("video","videos")):
            check([int(k) for tag,k in re.findall(MEDIA,body) if tag == kind] == t[key], "media IDs")
        t.update(body=body, images=t["photos"], sample=t["samples"][0], attachments=cfg["expected_media"])
        check(t["car"] and all(norm(sample) in norm(body) for sample in t["samples"]), "sample text")
    check([t["jaid"] for t in targets] == [2011,1911,4162], "wrong originals")
    check([len(t["photos"]) for t in targets] == [8,12,7] and
          [t["videos"] for t in targets] == [[2018],[],[]], "media counts")
    a,b,_ = targets
    check(a["url"] in b["body"] and b["url"] in a["body"], "missing return link")
    return targets


def media_files(t):
    check_video_headers(t)
    urls = re.findall(r'<img\b[^>]* src="([^"]+)"', t["body"])
    check(len(urls) == len(t["photos"]), "photo list")
    for mid, url in zip(t["photos"], urls):
        check(url.startswith(SITE+"/wp-content/uploads/") and ".." not in url, "photo scope")
        req = urllib.request.Request(url, headers={"Range":"bytes=0-63", "User-Agent":"Mozilla/5.0 tsurikue-photo-check"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = resp.read(64)
                    check(resp.status in (200,206) and len(data) == 64 and
                          resp.headers.get_content_maintype() == "image", f"photo response {mid}")
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(3)
    print("TRAVEL_PHOTOS",t["id"],len(urls),flush=True)


def check_links(items, fetch):
    batch = {t["url"] for t in items}
    urls = {link for t in items for link in re.findall(r'href="(https://tsurikue.com/[^"]+)"',t["body"])}
    check(batch.intersection(urls) == {items[0]["url"],items[1]["url"]}, "new related links")
    for url in sorted(urls-batch):
        page = fetch(url)
        check("<html" in page and "<h1" in page, "internal target "+url)
    print("TRAVEL_INTERNAL_LINKS", len(urls-batch), "existing pages", flush=True)


def run(items, auth, api, fetch, report, media=media_files):
    get,post,counts,site = api
    check(site == SITE, "site")
    before = counts(auth)
    rows, originals, already = {}, {}, set()
    for t in items:
        i = t["id"]
        r = read(t,get,auth)
        identity(r,t,r["status"])
        rows[i] = snapshot(r)
        if r["status"] == "publish":
            already.add(i)
        originals[i] = source(t,get,auth)
        media(t)
    check(english(get,auth) == OLD | already, "English Travel inventory drift")
    check_links(items,fetch)
    print("TRAVEL_PRECHECK",before, "English",len(OLD | already),"sources 3 photos 27 video 1",flush=True)
    lines = ["# English Travel · Yuki, Hiroshima Farm Gelato and Sakaiminato Day Trip", ""]
    for t in items:
        i = t["id"]
        check(snapshot(read(t,get,auth)) == rows[i], f"concurrent edit {i}")
        if i not in already:
            print("TRAVEL_PUBLISH",i,flush=True)
            saved = post(endpoint(t),auth,{"status":"publish","author":1})
            check(saved["id"] == i and saved["status"] == "publish", f"write {i}")
        latest = read(t,get,auth)
        identity(latest,t,"publish")
        try:
            verify_http(t,fetch)
        except Exception:
            if i not in already and snapshot(read(t,get,auth)) == snapshot(latest):
                post(endpoint(t),auth,{"status":"draft","author":2})
                identity(read(t,get,auth),t,"draft")
                print("TRAVEL_RESTORED",i,flush=True)
            raise
        print("TRAVEL_VERIFIED",i,t["url"],t["bodyhash"],"canon self lang en CTA",int(t["car"]),flush=True)
        lines.append(f'- [{t["title"]}]({t["url"]}) · {i} · {t["slug"]} · publish · author 1 · HTTP 200 · '
                     f'lang en · canonical self · featured {t["media"]} · {len(t["photos"])} images · '
                     f'{len(t["videos"])} videos · {int(t["car"])} rental CTA · {t["bodyhash"][:16]}')
        report.write_text("\n".join(lines)+"\n",encoding="utf8")
    for t in items:
        identity(read(t,get,auth),t,"publish")
        check(source(t,get,auth) == originals[t["id"]], "Japanese source changed")
        verify_http(t,fetch)
        jp = fetch(t["ja"]+"?travel_review="+str(time.time_ns()))
        check(alternate(jp,"en",t["url"]) and alternate(jp,"ja",t["ja"]) and
              "tsurikue-en-language-switch" in jp, "language switch on Japanese page")
        print("TRAVEL_BOTH_WAYS",t["jaid"],t["id"],flush=True)
    after = counts(auth)
    check(english(get,auth) == OLD | set(IDS), "published English Travel posts")
    check(after["published_posts"] == before["published_posts"]+len(IDS)-len(already)
          and after["published_pages"] == before["published_pages"], "published totals")
    lines += ["", "All three Japanese originals unchanged and linking back. 27 photos and one video responded. Driving tools, disclosures and related links checked.",
              f'English Travel {len(OLD|already)} → 29. Posts {before["published_posts"]} → {after["published_posts"]}. '
              f'Pages unchanged ({after["published_pages"]}).']
    report.write_text("\n".join(lines)+"\n",encoding="utf8")
    print("TRAVEL_DONE",after,"English 29",flush=True)


def apply(path,cfg,auth,api):
    items = plan(path,cfg)
    report = Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    run(items,auth,api,public_html,report)

"""Publish only the three approved, matching translations created and checked in #989 and #990."""
import html
import json
import re
import time
import urllib.request
from pathlib import Path

from insert_car_cta_pilot_20261214 import public_html, sha
from publish_english_three_20261229 import (
    ENGLISH, ORDER, SITE, alternate, check, endpoint, english, inspect_page,
    norm, read, snapshot,
)

ROOT = Path("editorial/publish-english-travel-23")
HASH = "ab22f04b8a1a3566dba4d3ca3d770217b3af9f02d90e173178d2e210887bd0d0"
OLD = ENGLISH | set(ORDER)
IDS = (5125, 5123, 5124)
CAR = "https://www.discovercars.com/?a_aid=tsurikue"
MEDIA = r'<!-- wp:(image|video) \{"id":(\d+)'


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
    return targets


def identity(row, t, state):
    i = t["id"]
    check(state in ("draft","publish") and row["status"] == state, f"status {i}")
    check(row["slug"] == t["slug"] and row["id"] == i and row["categories"] == [49], f"identity {i}")
    check(html.unescape(row["title"]["raw"]) == t["title"] and row["featured_media"] == t["media"], f"title/thumbnail {i}")
    check(row["author"] == (2 if state == "draft" else 1), f"author {i}")
    check(row["content"]["raw"] == t["body"] and row["link"] == t["url"], f"body or permalink {i}")


def source(t, get, auth):
    row = read({"id":t["jaid"]}, get, auth)
    check((row["id"],row["slug"],row["link"],row["status"]) ==
          (t["jaid"],t["jaslug"],t["ja"],"publish"), f'original {t["jaid"]}')
    check(sha(row["content"]["raw"]) == t["jasrc"] and row["featured_media"] == t["media"], "source drift")
    check(re.findall(MEDIA,row["content"]["raw"]) == re.findall(MEDIA,t["body"]), "media changed")
    return snapshot(row)


def check_html(t, page):
    check(inspect_page(t,page) == "self", "self canonical missing")
    check(norm(t["samples"][-1]) in norm(page), "ending missing")
    for v in t["videos"]:
        check(t["attachments"][str(v)] in page, "video URL missing")
    check('hreflang="ja"' in page and t["ja"] in page, "Japanese link")
    ads = [a for a in re.findall(r'<a\b[^>]*>',page,re.I) if 'href="'+CAR+'"' in a]
    check(len(ads) == int(t["car"]), "unexpected rental link count")
    check(page.count('data-tsurikue-en-driving="v1"') == len(ads), "driving note count")
    if ads:
        check("tsurikue-en-rental-button" in ads[0] and all(k in ads[0] for k in ("sponsored","nofollow","noopener")), "ad attributes")
        check(norm("This is an affiliate link") in norm(page) and SITE+"/can-i-drive-in-japan/" in page, "disclosure or checklist")


def verify_http(t, fetch):
    for attempt in range(3):
        try:
            suffix = "" if not attempt else "?travel_review=" + str(time.time_ns())
            check_html(t, fetch(t["url"]+suffix))
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2)


def check_video_headers(t):
    for mid in t["videos"]:
        path = t["attachments"][str(mid)]
        check(path.startswith("/wp-content/uploads/") and path.endswith((".mp4",".mov")), "media scope")
        req = urllib.request.Request(SITE+path, headers={"Range":"bytes=0-63","User-Agent":"Mozilla/5.0 tsurikue-media-check"})
        with urllib.request.urlopen(req,timeout=30) as resp:
            data = resp.read(64)
            check(resp.status in (200,206) and len(data)==64 and not data.lstrip().startswith(b"<"), f"video {mid}")
            print("TRAVEL_VIDEO", mid, resp.status, resp.headers.get("Content-Type"), flush=True)


def run(items, auth, api, fetch, report, media=check_video_headers):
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
    print("TRAVEL_PRECHECK",before, "English",len(OLD | already),"sources 3 media 26",flush=True)
    lines = ["# English Travel · Sakaiminato, Beppu Benten Pond and Oita", ""]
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
        jp = fetch(t["ja"]+"?travel_review="+str(time.time_ns()))
        check(alternate(jp,"en",t["url"]) and alternate(jp,"ja",t["ja"]) and
              "tsurikue-en-language-switch" in jp, "language switch on Japanese page")
        print("TRAVEL_BOTH_WAYS",t["jaid"],t["id"],flush=True)
    after = counts(auth)
    check(english(get,auth) == OLD | set(IDS), "published English Travel posts")
    check(after["published_posts"] == before["published_posts"]+len(IDS)-len(already)
          and after["published_pages"] == before["published_pages"], "published totals")
    lines += ["", "All three Japanese originals unchanged and linking back. Both video files responded.",
              f'English Travel {len(OLD|already)} → 23. Posts {before["published_posts"]} → {after["published_posts"]}. '
              f'Pages unchanged ({after["published_pages"]}).']
    report.write_text("\n".join(lines)+"\n",encoding="utf8")
    print("TRAVEL_DONE",after,"English 23",flush=True)


def apply(path,cfg,auth,api):
    items = plan(path,cfg)
    report = Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    run(items,auth,api,public_html,report)

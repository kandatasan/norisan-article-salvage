"""Publish only the three approved, matching translations created and checked in #992 and #993."""
import html
import json
import re
import time
from pathlib import Path

from insert_car_cta_pilot_20261214 import public_html, sha
from publish_english_three_20261229 import (
    ENGLISH, ORDER, SITE, alternate, check, endpoint, english, inspect_page,
    norm, read, snapshot,
)

ROOT = Path("editorial/publish-english-travel-26")
HASH = "fda2e83b6a30e45454f6c1b67304bebae86e05e80aceab3f6ecb41c3822d61a3"
OLD = ENGLISH | set(ORDER) | {5125, 5123, 5124}
IDS = (5129, 5131, 5130)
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
    check(sha(row["content"]["raw"]) == t["jasrc"] and row["featured_media"] == t["japic"], "source drift")
    if t["jaid"] == 2657:
        # Author approved the single photo of Totoya in the companion trip report (#1939).
        check(not re.findall(MEDIA,row["content"]["raw"]) and '<img alt=""/>' in row["content"]["raw"], "source placeholder")
        check(t["photos"] == [1944] and t["media"] == 1944 and t["japic"] == 0, "Totoya photo")
    else:
        check(re.findall(MEDIA,row["content"]["raw"]) == re.findall(MEDIA,t["body"]), "media changed")
    return snapshot(row)


def check_html(t, page):
    check(inspect_page(t,page) == "self", "self canonical missing")
    check(norm(t["samples"][-1]) in norm(page), "ending missing")
    if t["jaid"] == 2927:
        tickets = [a for a in re.findall(r'<a\b[^>]*>',page,re.I) if "EDmZ9rpZk5" in a and "px.a8.net/svt/ejp" in a]
        check(len(tickets) == 1 and all(k in tickets[0] for k in ("3T8PZU+5HNXMA+455G+BW0YB","nofollow","sponsored","noopener")), "ticket link")
        check('data-id="en-av2927-01"' in page and norm("Affiliate link. If you book through the link below") in norm(page), "ticket tracking or disclosure")
    if t["jaid"] == 2657:
        check("https://travel.rakuten.co.jp/HOTEL/149271/149271.html" in page, "Totoya plan link")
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


def run(items, auth, api, fetch, report):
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
    check(english(get,auth) == OLD | already, "English Travel inventory drift")
    print("TRAVEL_PRECHECK",before, "English",len(OLD | already),"sources 3 media 26",flush=True)
    lines = ["# English Travel · Dragon Quest Island, KULABO Taishokan and Hamamura Onsen Totoya", ""]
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
        print("TRAVEL_VERIFIED",i,t["url"],t["bodyhash"],"canon self lang en rental",int(t["car"]),flush=True)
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
    lines += ["", "All three Japanese originals unchanged and linking back. 26 inline photos, ticket and rental disclosures, and Totoya plan link verified in rendered HTML.",
              f'English Travel {len(OLD|already)} → 26. Posts {before["published_posts"]} → {after["published_posts"]}. '
              f'Pages unchanged ({after["published_pages"]}).']
    report.write_text("\n".join(lines)+"\n",encoding="utf8")
    print("TRAVEL_DONE",after,"English 26",flush=True)


def apply(path,cfg,auth,api):
    items = plan(path,cfg)
    report = Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    run(items,auth,api,public_html,report)

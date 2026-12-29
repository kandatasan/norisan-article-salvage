"""One reviewed English Travel publication. No creation, page writes or edits to live articles."""
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit, unquote

from insert_car_cta_pilot_20261214 import public_html, sha

ROOT = Path("editorial/english-three-20261229")
PLAN = "264f2fb267ccc8c4373ec5c9924a4e06fe5386c6303a8774d6c9a869dd0aa10b"
SITE = "https://tsurikue.com"
REST = SITE + "/wp-json/wp/v2/"
FIELDS = "id,slug,title,status,author,categories,featured_media,modified_gmt,link,content"
ORDER = (4568, 4433, 4434)
SHORT = "[tsurikue_can_drive_japan]"
ENGLISH = {4375,4380,4391,4392,4393,4402,4403,4408,4409,4410,4417,4418,4424,4425,4426,4427,4432}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def photos(s):
    return re.findall(r"<img\b[^>]*>", s, re.I)


def load_plan(path, cfg):
    check(path.resolve() == (ROOT/"config.json").resolve(), "wrong location")
    raw = path.read_text(encoding="utf8")
    check(sha(raw) == PLAN and cfg == json.loads(raw), "unexpected plan")
    items = cfg["targets"]
    check(tuple(t["id"] for t in items) == ORDER, "scope")
    for t in items:
        i = t["id"]
        t["body"] = (ROOT/f"{i}.html").read_text(encoding="utf8")
        s = t["body"]
        check(sha(s) == t["after"] and s.count(SHORT) == int(i == 4568), f"article {i}")
        check([int(n) for n in re.findall(r'wp-image-(\d+)', s)] == t["images"], "images")
        check(len(photos(s)) == len(t["images"]), "unexpected images")
        check(not re.search(r'<(?:script|form|iframe|style)\b|\son\w+=', s, re.I), "active HTML")
        stack = []
        for closing, name, tail in re.findall(r'<!-- (/?)wp:([\w/-]+)(.*?)-->', s, re.S):
            if closing:
                check(stack and stack.pop() == name, "block nesting")
            elif not tail.strip().endswith("/"):
                stack.append(name)
        check(not stack, "unclosed block")
    return items


def endpoint(t):
    return REST + "posts/" + str(t["id"])


def read(t, get, auth):
    row, _ = get(endpoint(t) + "?context=edit&_fields=" + FIELDS, auth)
    return row


def verify(row, t, status):
    i = t["id"]
    check(status in ("draft", "publish") and row["status"] == status, f"status {i}")
    check(row["id"] == i and row["slug"] == t["slug"], f"identity {i}")
    check(html.unescape(row["title"]["raw"]) == t["title"], f"title {i}")
    check(row["categories"] == [49] and row["featured_media"] == t["media"], f"metadata {i}")
    live = status == "publish"
    check(row["author"] == (1 if live else 2), f"byline {i}")
    old = row["content"]["raw"]
    check(sha(old) == t["after" if live else "before"], f"body or version {i}")
    check(photos(old) == photos(t["body"]) and old.count(SHORT) == int(i == 4568), f"media {i}")
    if live:
        check(row["link"] == t["url"], f"permalink {i}")
    if i == 4568:
        rendered = row["content"].get("rendered", "")
        check("data-tsurikue-drive-check" in rendered and "less than three months abroad" in rendered,
              "licence checker not ready")


def english(get, auth):
    rows, _ = get(REST + "posts?context=edit&status=publish&categories=49&per_page=100&_fields=id,slug,author", auth)
    check(all(r["author"] == 1 for r in rows), "confirm English Travel byline")
    return {r["id"] for r in rows}


def attachments(items, get, auth):
    expected = {}
    for t in items:
        for mid, img in zip(t["images"], photos(t["body"])):
            expected[mid] = re.search(r' src="([^"]+)"', img).group(1)
    check(len(expected) == 21, "attachment list")
    ids = ",".join(map(str, expected))
    media, _ = get(REST + "media?context=edit&per_page=100&include=" + ids + "&_fields=id,source_url", auth)
    check({m["id"] for m in media} == set(expected), "missing attachment")
    def path(url):
        return re.sub(r'-(?:scaled|\d+x\d+)(?=\.[a-z]+$)', '', unquote(urlsplit(url).path).lower())
    for m in media:
        check(path(m["source_url"]) == path(expected[m["id"]]), f"attachment {m['id']}")


def norm(text):
    return re.sub(r'[\W_]+', '', html.unescape(re.sub(r'<[^>]*>', ' ', text))).casefold()


def alternate(page, lang, url):
    return any('hreflang="'+lang+'"' in a and 'href="'+url+'"' in a
               for a in re.findall(r'<link\b[^>]*>', page, re.I))


def inspect_page(t, page):
    i = t["id"]
    check(norm(t["sample"]) in norm(page), f"public text {i}")
    check(re.search(r'<html\b[^>]*\slang=["\x27]en["\x27]', page, re.I), f"public language {i}")
    if i == 4568:
        check(len(re.findall(r'<section\b[^>]*data-tsurikue-drive-check', page)) == 1 and SHORT not in page,
              "public checker")
        check(all(k in page for k in ("clearAnswer","tsurikueDriveDecide","less than three months abroad",
                                        'name="arrival"', 'name="reentry"', 'name="documents"',
                                        'name="issuer"', 'name="validity"')), "public checker logic")
    else:
        check(alternate(page, "en", t["url"]) and alternate(page, "ja", t["ja"])
              and "tsurikue-en-language-switch" in page, f"language pair {i}")
        for mid, img in zip(t["images"], photos(t["body"])):
            base = Path(re.search(r' src="([^"]+)"', img).group(1)).stem
            check(f"wp-image-{mid}" in page or base in page, f"public photo {mid}")
    for url in re.findall(r'href="(https://tsurikue.com/[^"]*)"', t["body"]):
        check(url in page, f"internal link {i}")
    canonical = [a for a in re.findall(r'<link\b[^>]*>', page, re.I) if 'rel="canonical"' in a]
    if canonical:
        check(any(t["url"] in a for a in canonical), f"canonical {i}")
    return "self" if canonical else "not detected"


def public(t, fetch):
    for attempt in range(3):
        try:
            suffix = "" if not attempt else "?english_review=" + str(time.time_ns())
            return inspect_page(t, fetch(t["url"] + suffix))
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2)


def snapshot(row):
    return tuple(row[k] for k in ("id", "slug", "status", "modified_gmt", "author", "categories",
                                  "featured_media")) + (row["title"]["raw"], row["content"]["raw"])


def run(items, auth, api, fetch, report):
    get, post, counts, site = api
    check(site == SITE, "wrong site")
    before = counts(auth)
    sources = {}
    existing = set()
    for t in items:
        i = t["id"]
        row = read(t, get, auth)
        verify(row, t, row["status"])
        sources[i] = row
        if row["status"] == "publish":
            existing.add(i)
        else:
            twins, _ = get(REST + "posts?context=edit&status=any&slug=" + t["slug"] + "&_fields=id", auth)
            check({p["id"] for p in twins} == {i}, f"duplicate or missing slug {i}")
    check(english(get, auth) == ENGLISH | existing, "English Travel inventory")
    attachments(items, get, auth)
    print("EN3_PRECHECK", before, "English", len(ENGLISH | existing), "media 21", flush=True)
    lines = ["# English Travel 2026-12-29", "", "Verified WordPress REST, article bodies and public HTML.", ""]
    for t in items:
        i = t["id"]
        old = sources[i]
        check(snapshot(read(t, get, auth)) == snapshot(old), f"concurrent edit {i}")
        if i not in existing:
            print("EN3_PUBLISH", i, flush=True)
            result = post(endpoint(t), auth, {"status":"publish","content":t["body"],"author":1})
            check(result["id"] == i and result["status"] == "publish", f"publication {i}")
        current = read(t, get, auth)
        verify(current, t, "publish")
        try:
            canonical = public(t, fetch)
        except Exception:
            # Revert only this exact transition, never a previous live article or a human change.
            if i not in existing and snapshot(read(t, get, auth)) == snapshot(current):
                post(endpoint(t), auth, {"status":"draft", "content":old["content"]["raw"], "author":old["author"]})
                verify(read(t, get, auth), t, "draft")
                print("EN3_RESTORED", i, flush=True)
            raise
        evidence = "checker v1.3.0, five questions, JS" if i == 4568 else "en + ja alternates, language switch"
        print("EN3_VERIFIED", i, t["url"], t["after"], "canonical", canonical, evidence, flush=True)
        lines.append(f'- [{t["title"]}]({t["url"]}) · {i} · {t["slug"]} · publish · author 1 · '
                     f'featured {t["media"]} · {len(t["images"])} photos · HTTP 200 · lang en · '
                     f'canonical {canonical} · {evidence} · {t["after"][:16]}')
        report.write_text("\n".join(lines)+"\n", encoding="utf8")
    for t in items:
        verify(read(t, get, auth), t, "publish")
        if t["ja"]:
            jp = fetch(t["ja"] + "?english_review=" + str(time.time_ns()))
            paired = alternate(jp, "en", t["url"]) and "tsurikue-en-language-switch" in jp
            print("EN3_RECIPROCAL", t["id"], paired, flush=True)
            check(paired, "Japanese alternate not detected")
    after = counts(auth)
    check(english(get, auth) == ENGLISH | set(ORDER), "English count after publication")
    check(after["published_posts"] == before["published_posts"] + len(ORDER) - len(existing) and
          after["published_pages"] == before["published_pages"], "check totals")
    lines.extend(["", f'English Travel {len(ENGLISH | existing)} → 20. Published posts '
                  f'{before["published_posts"]} → {after["published_posts"]}. '
                  f'Pages unchanged ({after["published_pages"]}). Both Japanese originals link back.'])
    report.write_text("\n".join(lines)+"\n", encoding="utf8")
    print("EN3_DONE", after, "English 20", flush=True)


def apply(path, cfg, auth, api):
    items = load_plan(path, cfg)
    report = Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    run(items, auth, api, public_html, report)

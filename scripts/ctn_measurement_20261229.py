"""Inline the unchanged 4521 creative as counted SWELL buttons, only on the 19 reviewed posts."""
import html
import json
import re
import time
from pathlib import Path

from holiday_reading_20261229 import FIELDS, SITE, identity, read, require, same, sha, url
from insert_car_cta_pilot_20261214 import public_html

ROOT = Path("editorial/ctn-measurement-20261229")
LOCK = "8c88d0b956fc32e433b6c77ad9a8b7f93eb717cf128bb2ea1c2aac2f42d336d0"
SHORT = '<!-- wp:shortcode -->\n[blog_parts id="4521"]\n<!-- /wp:shortcode -->'
WAVES = (3, 4, 4, 4, 4)


def validate(path, cfg):
    require(path.resolve() == (ROOT/"config.json").resolve(), "wrong package")
    text = path.read_text(encoding="utf8")
    require(sha(text) == LOCK and json.loads(text) == cfg, "unreviewed plan")
    writes = cfg["targets"]
    all_rows = writes + cfg["read_only"]
    require(len(writes) == 19 and len(all_rows) == len({t["id"] for t in all_rows}) == 42, "scope")
    require([t["id"] for t in writes[:3]] == [2517, 2222, 3614], "pilot")
    for t in all_rows:
        require(t["type"] == "post" and t["url"] == SITE+"/"+t["slug"]+"/", "permalink")
    return all_rows


def creative(get, auth, cfg):
    part, _ = get(SITE+"/wp-json/wp/v2/blog_parts/4521?context=edit&_fields=id,status,content", auth)
    body = part["content"]["raw"]
    require(part["id"] == cfg["source_part"] == 4521 and part["status"] == "publish"
            and sha(body) == cfg["part_sha256"], "shared part drift")
    return body


def build(s, t, part):
    bid = t["button"]
    require(bid == f'ct{t["id"]}-02' and bid not in s, "wrong or duplicate button")
    require(sha(s) == t["before"] and s.count(SHORT) == 1, "source drift")
    marker = '} -->\n<div class="swell-block-button'
    opening = '"><a href='
    require(part.count(marker) == part.count(opening) == 1
            and "data-id=" not in part and "isCount" not in part, "unexpected part syntax")
    slot = part.replace(marker, ',"isCount":true'+marker).replace(opening, '" data-id="'+bid+opening)
    new = s.replace(SHORT, slot)
    expanded = new.replace(slot, slot.replace(',"isCount":true', '').replace(' data-id="'+bid+'"', ''))
    require(sha(new) == t["after"] and expanded == s.replace(SHORT, part)
            and new.replace(slot, SHORT) == s and new.count(bid) == 1, "candidate drift")
    return new


def buttons(s, t, ad):
    ids = re.findall(r'\bdata-id="(ct\d+-\d+)"', s)
    require(len(ids) == s.count(ad) and len(ids) in (1, 2) and len(ids) == len(set(ids)), "CTN count")
    for bid in ids:
        require(bid in (f'ct{t["id"]}-01', t.get("button")), "foreign ID")
        block = re.findall(r'<!-- wp:loos/button ([^\n]+?) -->\s*<div [^>]*data-id="'
                           +re.escape(bid)+r'"[^>]*>(.*?)</div>', s, re.S)
        require(len(block) == 1 and json.loads(block[0][0])["isCount"] is True
                and ad in block[0][1], "uncounted or wrong ad")
    return ids


def visible(page, ids, ad):
    # Count body buttons only. Footer widgets may use the same URL.
    found = re.findall(r'<div\b[^>]*\bdata-id="(ct\d+-\d+)"[^>]*>(.*?)</div>', page, re.S)
    require([key for key, _ in found] == ids, "published button count/order")
    for key, block in found:
        require(html.unescape(block).count(ad) == 1 and "【CTN一括車査定】" in block,
                "rendered link or text "+key)


def verify(row, t, ad, fetch):
    body = row["content"]["raw"]
    require(sha(body) == (t.get("after") or t["source"]), "wrong revision")
    ids = buttons(body, t, ad)
    visible(row["content"]["rendered"], ids, ad)
    for n in range(3):
        try:
            page = fetch(t["url"]+"?tsq_ctn="+sha(body)[:16]+"-"+str(n))
            visible(page, ids, ad)
            return ids
        except (ValueError, OSError, RuntimeError):
            if n == 2:
                raise
            time.sleep(2+n)


def prepare(rows, cfg, get, auth):
    schema, _ = get(SITE+"/wp-json/wp/v2/block-types/loos/button?context=edit", auth)
    attrs = schema["attributes"]
    require(attrs["isCount"]["type"] == "boolean" and attrs["btnId"]["attribute"] == "data-id", "schema")
    part = creative(get, auth, cfg)
    ad, = re.findall(r'<a href="([^"]+)"', part)
    current, candidates, all_ids = {}, {}, []
    for start in range(0, len(rows), 6):
        chunk = rows[start:start+6]
        selection = ",".join(str(t["id"]) for t in chunk)
        data, _ = get(SITE+"/wp-json/wp/v2/posts?context=edit&status=publish&per_page=6&_fields="
                      +FIELDS+"&include="+selection, auth)
        lookup = {p["id"]:p for p in data}
        for t in chunk:
            i = t["id"]
            row = lookup[i]
            require(identity(row, t), f"identity {i}")
            old = row["content"]["raw"]
            if "button" in t:
                v = old if sha(old) == t["after"] else build(old, t, part)
                candidates[i] = v
            else:
                require(sha(old) == t["source"], f"control drift {i}")
                v = old
            all_ids.extend(buttons(v, t, ad))
            current[i] = row
    require(len(all_ids) == len(set(all_ids)) == 47, "expected 47 distinct CTN IDs")
    return ad, current, candidates


def run(cfg, rows, auth, api, fetch, report):
    get, post, counts, site = api
    require(site == SITE, "site")
    before = counts(auth)
    ad, current, candidates = prepare(rows, cfg, get, auth)
    verified = []
    print("CTN_PRECHECK", len(candidates), "writes at most", len(rows), "articles", before, flush=True)

    def record(t, row, ids, mode):
        digest = sha(row["content"]["raw"])
        print("CTN_VERIFIED", t["id"], digest, ",".join(ids), mode, flush=True)
        verified.append(f'- {t["id"]} {t["slug"]} publish · media {t["media"]} · {", ".join(ids)} · {mode} · {digest[:16]}')

    # Never post to the 23 control articles. Check their rendered button IDs before any edits.
    for t in cfg["read_only"]:
        row = current[t["id"]]
        record(t, row, verify(row, t, ad, fetch), "unchanged")
    pos = 0
    for n in WAVES:
        wave = cfg["targets"][pos:pos+n]
        attempted = []
        creative(get, auth, cfg)
        try:
            for t in wave:
                i = t["id"]
                original = current[i]
                row = read(t, get, auth)
                require(same(row, original) and row["modified_gmt"] == original["modified_gmt"]
                        and row["content"]["raw"] == original["content"]["raw"], f"concurrent edit {i}")
                mode = "already current"
                if row["content"]["raw"] != candidates[i]:
                    attempted.append(t)
                    response = post(url(t), auth, {"content": candidates[i]})
                    require((response["id"], response["status"], response["slug"]) ==
                            (i, "publish", t["slug"]), f"save identity {i}")
                    row = read(t, get, auth)
                    mode = "updated"
                require(same(row, original) and row["content"]["raw"] == candidates[i], f"save mismatch {i}")
                record(t, row, verify(row, t, ad, fetch), mode)
            require(before == counts(auth), "public count changed")
            creative(get, auth, cfg)
        except Exception:
            for t in reversed(attempted):
                i = t["id"]
                try:
                    row = read(t, get, auth)
                    orig = current[i]
                    if same(row, orig) and row["content"]["raw"] == candidates[i]:
                        post(url(t), auth, {"content": orig["content"]["raw"]})
                        restored = read(t, get, auth)
                        require(same(restored, orig) and restored["content"]["raw"] == orig["content"]["raw"], "restore")
                        print("RESTORED", i, flush=True)
                    else:
                        print("NO_ROLLBACK_WRITE", i, flush=True)
                except Exception:
                    print("NEEDS_REVIEW", i, flush=True)
            raise
        pos += n
        print("WAVE_OK", pos, flush=True)
        report.write_text(f"# CTN 2026-12-29\n\n{pos}/19 inline, 23 controls. Shared part unchanged. {before}\n\n"
                          +"\n".join(verified)+"\n", encoding="utf8")
    require(pos == 19 and len(verified) == 42, "scope")
    print("CTN_DONE", len(verified), "posts, 47 IDs, source part unchanged", flush=True)


def apply(path, cfg, auth, api):
    rows = validate(path, cfg)
    report = Path("reports")/ROOT.name/"summary.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    run(cfg, rows, auth, api, public_html, report)

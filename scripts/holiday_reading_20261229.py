"""One editorial package, published text only. Fails closed on a source mismatch."""
import hashlib
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

ROOT = Path("editorial/holiday-reading-20261229")
SITE = "https://tsurikue.com"
PUBLIC_MANIFEST = "49d1ec9adcd3f439afb569f9d0bb499d8b1a2ba2dd3a7feec6bc1c85835c4c02"
PLAN_HASH = "a710260f1e09acda7abaf903ead1f741bb258024ed5ad9828e892bde0d910fb2"
FIELDS = "id,slug,status,title,content,featured_media,categories,author,modified_gmt"
LOCK = ("id", "slug", "status", "featured_media", "author", "categories")
ADS = r'<a\b[^>]*(?:a8\.net|discovercars\.com|hafh\.com/invite)[^>]*>.*?</a>'
PROTECTED = [
    r'<(?:img|iframe|video|audio|source|embed)\b[^>]*>',
    r'<script\b.*?</script>|<style\b.*?</style>',
    r'<!-- wp:(?:loos/button|shortcode)\b.*?<!-- /wp:(?:loos/button|shortcode) -->',
    ADS, r'\[blog_parts\b[^]]*\]', r'<form\b.*?</form>', r'\s(?:onclick|onload|onerror)\s*=[^>]*>'
]

def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def require(ok, why):
    if not ok:
        raise ValueError(why)

def readable(s):
    plain = html.unescape(re.sub(r'<!--.*?-->|<[^>]*>', '', s, flags=re.S))
    return re.sub(r'[\W_]+', '', plain).casefold()

def guard(a, b):
    require(b and b != a and .39 < len(b)/len(a) < 2, "size or empty change")
    for k, pat in enumerate(PROTECTED):
        old = re.findall(pat, a, re.I|re.S)
        new = re.findall(pat, b, re.I|re.S)
        # Allow intact call-to-action blocks and their 1px beacons to move.
        if k == 0:
            photos = lambda xs:[s for s in xs if ".a8.net/0.gif?" not in s]
            require(photos(old) == photos(new), "photo order changed")
        if k in (0, 2, 3, 4):
            old, new = sorted(old), sorted(new)
        require(old == new, "protected markup")
    stack = []
    for m in re.finditer(r'<!-- (/?)wp:([\w/-]+)(.*?)-->', b, flags=re.S):
        close, name, body = m.groups()
        if close:
            require(stack and stack.pop() == name, "block order")
        elif not body.strip().endswith('/'):
            stack.append(name)
    require(not stack, "unclosed block")

def build(a, change, *, proof=False):
    require(sha(a) == change["before"], "source drift")
    cursor = 0
    parts = []
    for start, end, new in change["edits"]:
        require(cursor <= start <= end <= len(a), "bad range")
        if isinstance(new, list):
            # Moved ad links are slices of the exact original, never rewritten URLs.
            new = "".join(a[p[0]:p[1]] if isinstance(p,list) else p for p in new)
        parts.extend((a[cursor:start], new))
        cursor = end
    b = "".join(parts) + a[cursor:]
    require(sha(b) == change["after"], "result mismatch")
    guard(a, b)
    sample = change["sample"]
    require(len(sample) >= 8 and sample in readable(b) and (proof or sample not in readable(a)), "missing passage")
    return b

def read_plan(path, cfg):
    require(path.resolve() == (ROOT/"config.json").resolve(), "wrong config")
    require(sha(path.read_text()) == PLAN_HASH, "unreviewed config")
    raw = (ROOT/"published.json").read_text()
    require(sha(raw) == PUBLIC_MANIFEST, "baseline changed")
    items = json.loads(raw)
    require(len(items) == len(set(t["id"] for t in items)) == 150, "count")
    require({t["id"] for t in items if t["type"] == "page"} == {3294,3316,3154}, "page IDs")
    plan = []
    for k, digest in enumerate(cfg["files"]):
        data = (ROOT/f"edits-{k:02d}.json").read_text()
        require(sha(data) == digest, "unreviewed edits")
        plan.extend(json.loads(data))
    require(len(plan) == len(items), "wrong number of changes")
    for t, c in zip(items, plan):
        require(t["id"] == c["id"] and t["source"] == c["before"] and t["type"] in ("post","page"), "identity")
        require(urlparse(t["url"]).netloc == "tsurikue.com" and t["url"].startswith(SITE+"/"), "public URL")
    return list(zip(items, plan))

def identity(row, t):
    return (row["id"],row["slug"],row["status"],row["featured_media"],html.unescape(row["title"]["raw"])) == (t["id"],t["slug"],"publish",t["media"],t["title"])

def same(a, b):
    return all(a.get(k)==b.get(k) for k in LOCK) and a["title"]["raw"]==b["title"]["raw"]

def url(t):
    return SITE+"/wp-json/wp/v2/"+t["type"]+"s/"+str(int(t["id"]))

def read(t, get, auth):
    row, _ = get(url(t)+"?context=edit&_fields="+FIELDS,auth)
    require(identity(row,t),f"ID, slug, title, status or image mismatch {t['id']}")
    return row

def check_public(t, c, fetch):
    for attempt in range(3):
        page = fetch(t["url"]+f"?tsq_verify={c['after'][:14]}-{attempt}")
        if c["sample"] in readable(page):
            return t["id"]
        time.sleep(2 + attempt)
    raise RuntimeError(f"published text not visible {t['id']}")

def run(items, auth, api, public, report, *, proof=False):
    get, post, counts, site = api
    require(site == SITE, "site")
    before = counts(auth)
    originals = {}
    # Reject conflicting human edits across the whole set before the first write.
    for endpoint in ("posts","pages"):
        targets = [(t,c) for t,c in items if t["type"]+"s" == endpoint]
        for n in range(0,len(targets),8):
            group = targets[n:n+8]
            selection = ",".join(str(int(t['id'])) for t,c in group)
            data,_ = get(SITE+"/wp-json/wp/v2/"+endpoint+"?context=edit&status=publish&per_page=8&_fields="+FIELDS+"&include="+selection,auth)
            by_id = {row["id"]:row for row in data}
            for t,c in group:
                row = by_id[t["id"]]
                require(identity(row,t),"unexpected identity "+str(t["id"]))
                body = row["content"]["raw"]
                if sha(body) != c["after"]:
                    build(body, c, proof=proof)
                originals[t["id"]] = row
    print("PRECHECK",len(originals),before,flush=True)
    verified = []
    # Each small group has its own rollback boundary. No old copy overwrites a concurrent edit.
    for n in range(0,len(items),6):
        group = items[n:n+6]
        attempted = []
        try:
            for t,c in group:
                i = t["id"]
                a = originals[i]
                cur = read(t,get,auth)
                require(same(cur,a) and cur.get("modified_gmt") == a.get("modified_gmt") and cur["content"]["raw"] == a["content"]["raw"], f"concurrent edit {i}")
                if sha(cur["content"]["raw"]) == c["after"]:
                    print("ALREADY_CURRENT",i,flush=True)
                    continue
                b = build(cur["content"]["raw"], c, proof=proof)
                attempted.append((t,c,a))
                response = post(url(t),auth,{"content": b})
                require(response["id"]==i and response["status"]=="publish" and response["slug"]==t["slug"],f"post identity {i}")
                after = read(t,get,auth)
                require(same(after,a) and after["content"]["raw"]==b, f"saved content {i}")
            with ThreadPoolExecutor(max_workers=2) as pool:
                seen=list(pool.map(lambda pair:check_public(*pair,public),group))
            require(counts(auth) == before, "public totals changed")
        except Exception:
            for t,c,a in reversed(attempted):
                i=t["id"]
                try:
                    now=read(t,get,auth)
                    if not same(now,a) or sha(now["content"]["raw"]) != c["after"]:
                        print("NO_ROLLBACK_WRITE",i,flush=True)
                        continue
                    post(url(t),auth,{"content":a["content"]["raw"]})
                    restored=read(t,get,auth)
                    require(same(restored,a) and restored["content"]["raw"]==a["content"]["raw"],"restore review")
                    print("RESTORED",i,flush=True)
                except Exception as err:
                    print("NEEDS_REVIEW",i,type(err).__name__,flush=True)
            raise
        for (t,c), i in zip(group,seen):
            verified.append(f"- {i} {t['slug']} publish · media {t['media']} · {c['after'][:16]}")
            print("PUBLIC_VERIFIED", i, c["after"], flush=True)
        report.write_text(f"# Reading update 2026-12-29\n\n{len(verified)} bodies, public text and metadata verified. Counts {before}.\n\n"+"\n".join(verified)+"\n")
    print("VERIFIED",len(verified),"COUNTS",before,flush=True)
    return verified

PROOF = Path("editorial/reading-proof-20261229")
PROOF_HASH = "e4250472ab5258823cc20118a7ea7d6bf26c1a015a84a9993822520dfcc94308"

def read_proof(path, cfg):
    require(path.resolve()==(PROOF/"config.json").resolve(), "proof path")
    require(sha(path.read_text()) == PROOF_HASH and json.loads(path.read_text())==cfg, "proof integrity")
    base = ROOT/"config.json"
    prior = {t["id"]:(t,c) for t,c in read_plan(base,json.loads(base.read_text()))}
    result = []
    for change in cfg["changes"]:
        t,c = prior[change["id"]]
        require(t["type"]=="post" and c["after"]==change["before"],"unexpected text version")
        result.append((t,change))
    require(len(result)==len({t["id"] for t,c in result})==26,"proof targets")
    return result

def apply(config_path,cfg,auth,api):
    from insert_car_cta_pilot_20261214 import public_html
    proof = cfg["operation"]=="reading_proof_20261229"
    items = read_proof(config_path,cfg) if proof else read_plan(config_path,cfg)
    report=Path("reports")/config_path.parent.name/"summary.md"
    report.parent.mkdir(parents=True,exist_ok=True)
    return run(items,auth,api,public_html,report,proof=proof)

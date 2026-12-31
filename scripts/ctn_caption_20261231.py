"""One caption change under each of three existing CTN buttons."""
import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from final_voices_20261229 import run
from holiday_reading_20261229 import SITE, require, sha
from insert_car_cta_pilot_20261214 import public_html

CONFIG = Path("editorial/ctn-caption-20261231/config.json")
LOCK = "3c3d5aae36f0a1dd957b7e6d5179ed58f53a89312522500f378149b82b42c67c"
OLD = "申込み後の連絡は最大3社から。"
NEW = "訪問査定は無料です。<br>電話でやり取りするのは最大3社。"


def validate(path, cfg):
    require(path.resolve() == CONFIG.resolve(), "wrong package")
    raw = path.read_text(encoding="utf8")
    require(sha(raw) == LOCK and json.loads(raw) == cfg, "unreviewed change")
    items = cfg["targets"]
    require([t["id"] for t in items] == [3608, 3950, 3778], "scope")
    for t in items:
        require(t["type"] == "post" and t["url"] == SITE + "/" + t["slug"] + "/", "target")
        (start, end, text), = t["edits"]
        require(end - start == len(OLD) and text == NEW, "caption")
    return items


def check_caption(page, bid):
    # Check the paragraph below the identified button, not a similar footer link.
    marker = 'data-id="' + bid + '"'
    require(page.count(marker) == 1, "button identity")
    tail = page.split(marker, 1)[1]
    button, close, rest = tail.partition("</div>")
    require(close and "【CTN一括車査定】" in html.unescape(button), "button label")
    paragraph = re.search(r'<p\b([^>]*)>(.*?)</p>', rest, re.S)
    require(paragraph and "has-text-align-center" in paragraph[1]
            and "has-small-font-size" in paragraph[1], "caption style")
    lines = re.split(r'<br\s*/?>', html.unescape(paragraph[2]))
    require([s.strip() for s in lines] == NEW.split("<br>"), "live caption")


def apply(path, cfg, auth, api):
    items = validate(path, cfg)
    allowed = {t["url"]: f'ct{t["id"]}-01' for t in items}
    verified = set()

    def fetch(link):
        base = urlsplit(link)._replace(query="").geturl()
        require(base in allowed, "public URL")
        page = public_html(link)
        check_caption(page, allowed[base])
        verified.add(allowed[base])
        return page

    # Reuse the preflight, exact body hashes, SWELL/ad checks and three-post
    # rollback group. fetch runs within the rollback guard on each save.
    report = Path("reports") / CONFIG.parent.name / "summary.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    run(items, auth, api, fetch, report)
    require(verified == set(allowed.values()), "live scope")
    print("CTN_CAPTIONS_OK", sorted(verified), "publish; centered; two lines", flush=True)

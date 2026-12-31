"""Rewrite only the published car-sell-high article with its existing tracked blocks."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from ctn_caption_20261231 import check_caption
from final_voices_20261229 import run
from holiday_reading_20261229 import SITE, readable, require, sha
from insert_car_cta_pilot_20261214 import public_html

CONFIG = Path("editorial/car-sell-high-20270101/config.json")
PLAN = "f04b46e24e94effec708b1dee5ef0f478dd2db0bfa6cba692004855fa7cd1f5d"
URL = SITE + "/car-sell-high/"
IDS = ["ct3614-02", "ct3614-01"]


def validate(path, cfg):
    require(path.resolve() == CONFIG.resolve(), "wrong package")
    raw = path.read_text(encoding="utf8")
    require(sha(raw) == PLAN and json.loads(raw) == cfg, "unreviewed story")
    t, = cfg["targets"]
    require((t["type"], t["id"], t["slug"], t["media"], t["url"]) ==
            ("post", 3614, "car-sell-high", 3616, URL), "article identity")
    require(t["ids"] == IDS and t["before"] != t["after"], "tracking or revision")
    return t


def check_public(page):
    for bid in IDS:
        check_caption(page, bid)
    first, rest = page.split('data-id="' + IDS[0] + '"')
    middle, end = rest.split('data-id="' + IDS[1] + '"')
    require("カップ麺まだできてません" in readable(first), "opening")
    require("今の車を渡せる日" in readable(middle), "delivery example")
    require("絞れてない" in readable(end) and SITE + "/ux-resale/" in end, "negotiation link")


def apply(path, cfg, auth, api):
    t = validate(path, cfg)

    def fetch(link):
        require(urlsplit(link)._replace(query="").geturl() == URL, "unexpected URL")
        page = public_html(link)
        check_public(page)
        return page

    report = Path("reports") / CONFIG.parent.name / "summary.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    # The shared runner checks current and saved hashes, identity, links, media
    # and counters. Public verification stays inside its rollback guard.
    run([t], auth, api, fetch, report)
    print("SELL_HIGH_OK", t["id"], t["slug"], "publish", t["media"], t["after"], flush=True)

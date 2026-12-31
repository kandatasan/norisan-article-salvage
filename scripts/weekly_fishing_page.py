"""Publish the checked weekend bulletin to one fixed WordPress page."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import escape, unescape
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path("editorial/weekly-fishing")
SITE = "https://tsurikue.com"
SLUG = "weekly-fishing"
URL = SITE + "/" + SLUG + "/"
TITLE = "中国地方5県の週末釣り情報｜広島・山口・岡山・島根・鳥取"
AUTHOR = 1
JST = timezone(timedelta(hours=9))
REGIONS = dict(zip("広島県 山口県 岡山県 島根県 鳥取県".split(),
                   "hiroshima yamaguchi okayama shimane tottori".split()))
LABELS = {"hold":"釣行判断は保留", "conditional":"条件付き候補", "cancelled":"見送り"}
FIELDS = {"address":"場所", "access":"利用条件", "catch_report":"釣果・放流情報", "method":"釣り方の案",
          "gear":"道具", "weather":"天気", "tide":"潮位", "budget":"予算の目安",
          "outing":"立ち寄り案", "next_check":"出発前の確認"}


def check(ok, why):
    if not ok:
        raise ValueError("weekly-fishing: " + why)


def digest(body):
    return sha256(body.encode()).hexdigest()


def plain(value):
    check(isinstance(value, str) and 0 < len(value.strip()) <= 900
          and not re.search(r'[\x00-\x1f<>\[\]]|https?://|TODO|要校正|仮置き|未特定', value), "invalid copy")
    return escape(value, quote=False)


def validate(d, now):
    def fresh(s):
        check(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+09:00', s), "timestamp")
        stamp = datetime.fromisoformat(s)
        check(-300 <= (now-stamp).total_seconds() <= 7*86400, "stale or future date")
        return stamp

    def sources(rows):
        check(isinstance(rows,list) and 1 <= len(rows) <= 20, "sources required")
        for s in rows:
            plain(s["label"])
            check(fresh(s["checked_at"]) <= updated, "source newer than edition")
            link = s["url"]
            parsed = urlsplit(link)
            check(re.fullmatch(r"https://[a-z0-9.-]+/[^\s<>\[\]'\"\\]*", link)
                  and "." in parsed.hostname and len(link) <= 1200, "source URL")

    check(d["schema_version"] == 1 and d["mode"] == "published", "review only")
    today = now.astimezone(JST).date()
    saturday = today + timedelta(days=5-today.weekday())
    check(d["weekend_start"] == saturday.isoformat() and
          d["weekend_end"] == (saturday+timedelta(days=1)).isoformat(), "wrong weekend")
    updated = fresh(d["updated_at"])
    check(updated.date() >= saturday - timedelta(days=5), "previous week")
    plain(d["intro"])
    check([r["name"] for r in d["regions"]] == list(REGIONS), "region coverage")
    seen = set()
    for r in d["regions"]:
        places = r["candidates"]
        check(r["status"] in LABELS and isinstance(places,list) and len(places) <= 3, "region")
        plain(r["note"])
        if not places or r.get("sources"):
            sources(r.get("sources"))
        active = any(c["status"] == "conditional" for c in places)
        check(active == (r["status"] == "conditional") and
              (r["status"] != "cancelled" or not places), "inconsistent status")
        for c in places:
            key = c["id"]
            check(re.fullmatch(f'{saturday}-{REGIONS[r["name"]]}-[ABC]', key)
                  and key not in seen, "candidate ID")
            seen.add(key)
            for field in (*FIELDS, "location", "target", "safety", "rating"):
                plain(c[field])
            check(c["status"] in ("hold","conditional"),"place status")
            if c["status"] == "hold":
                check(c["rating"].startswith("保留"), "hold cannot be ranked")
            else:
                check(re.match(r'[1-5](?:/5|点)', c["rating"]) and not
                      re.search("未確認|不明|保留|未検証|確認待ち", "".join(c[k] for k in ("access","safety","weather","tide"))),
                      "unconfirmed conditions cannot be ranked")
            sources(c.get("sources"))
    return saturday, updated


def render(d, now):
    sat, updated = validate(d, now)
    sun = sat + timedelta(days=1)
    period = f"{sat.year}年{sat.month}月{sat.day}日（土）・{sun.month}月{sun.day}日（日）"
    if sat.year != sun.year:
        period = period.replace("・", f"・{sun.year}年")
    body = ['<!-- wp:html -->', f'<div id="tq-week-{sat}" class="tq-weekly-fishing">',
            f'<p><strong>{period}限定</strong><br>情報確認日　{updated:%Y年%m月%d日}　｜　投稿者　のり</p>',
            f'<p>{plain(d["intro"])}</p>']
    total = sum(c["status"] == "conditional" for r in d["regions"] for c in r["candidates"])
    verdict = f"条件付きの候補は{total}件です。" if total else "現時点でおすすめできる釣り場はありません。"
    body += [f'<p><strong>{verdict}</strong> 保留の場所は、利用条件や安全を確認できるまで釣行を見送ってください。</p>',
             '<p>掲載日の予報と施設の案内をもとにまとめました。対象日を過ぎたら過去の情報です。出発前に必ず<a href="https://www.jma.go.jp/bosai/forecast/">最新の天気</a>と<a href="https://www.jma.go.jp/bosai/warning/">警報・注意報</a>を確認してください。</p>',
             '<p>' + '　'.join(f'<a href="#tq-{slug}">{name}</a>' for name,slug in REGIONS.items()) + '</p>']

    def links(rows):
        body.append('<ul>')
        for s in rows:
            link = escape(s["url"],quote=True)
            stamp = datetime.fromisoformat(s["checked_at"])
            body.append(f'<li><a href="{link}">{plain(s["label"])}</a>（{stamp.month}/{stamp.day}確認）</li>')
        body.append('</ul>')

    for r in d["regions"]:
        name = r["name"]
        state = LABELS[r["status"]] if r["candidates"] else "掲載見送り"
        body += [f'<h2 id="tq-{REGIONS[name]}">{name}｜{state}</h2>', f'<p>{plain(r["note"])}</p>']
        if r.get("sources"):
            links(r["sources"])
        for c in r["candidates"]:
            label = LABELS[c["status"]] if c["status"] == "hold" else "条件付き候補　"+plain(c["rating"])
            body += [f'<h3>{plain(c["location"])}</h3>',f'<p><strong>{label}</strong>　{plain(c["safety"])}</p>',
                     f'<p>{plain(c["target"])}</p>', f'<p><strong>利用条件</strong><br>{plain(c["access"])}</p>',
                     '<details><summary><strong>釣り方・天気・予算と出典を見る</strong></summary>']
            for key,title in FIELDS.items():
                if key != "access" and not (key == "tide" and "対象外" in c[key]):
                    body.append(f'<p><strong>{title}</strong><br>{plain(c[key])}</p>')
            links(c["sources"])
            body.append('</details>')
    body += ['<p>釣果には施設や釣り人の発表を含みます。費用と移動時間は目安です。現地の掲示や管理者の案内を優先してください。</p>',
             '</div>', '<!-- /wp:html -->']
    return "\n".join(body)


def fetch_page(url):
    with urlopen(Request(url, headers={"User-Agent":"Tsurikue-Weekly-Check/1.0"}),timeout=35) as response:
        check(response.status == 200 and response.url.split("?")[0] == URL, "wrong public URL")
        return response.read().decode()


def verify_public(d, fetch):
    for delay in (0, 3, 8):
        if delay:
            time.sleep(delay)
        try:
            page = unescape(fetch(URL + "?weekly_check=" + str(time.time_ns())))
            required = ['tq-week-'+d["weekend_start"], "投稿者　のり", TITLE, *["tq-"+s for s in REGIONS.values()]]
            required.extend(c["location"] for r in d["regions"] for c in r["candidates"])
            check(all(s in page for s in required), "public content mismatch")
            check("noindex" not in " ".join(re.findall('<meta [^>]*robots[^>]*>',page,re.I)).lower(), "noindex")
            check('[tsurikue_weekly_fishing' not in page and 'wp:html' not in page, "unrendered code")
            return
        except Exception:
            if delay == 8:
                raise


def run(cfg, auth, api, now, fetch=fetch_page):
    get, post, counts, base = api
    check(base == SITE and cfg["operation"] == "weekly_fishing_page", "site")
    data = cfg["data"]
    body = render(data, now)
    expected = cfg["page_id"]
    previous = cfg["previous_sha256"]
    check(type(expected) is int and ((expected == 0 and previous == "" and data["weekend_start"] == "2027-01-02")
          or (expected > 0 and re.fullmatch("[a-f0-9]{64}",previous))), "page lock")
    rest = SITE+"/wp-json/wp/v2/"
    pages = rest+"pages"
    def lookup(kind):
        matches,_ = get(rest+kind+"?context=edit&status=any&slug="+SLUG+"&_fields=id,slug,status",auth)
        check(isinstance(matches,list), "slug lookup")
        return matches

    def read(i):
        row,_ = get(f"{pages}/{i}?context=edit&_fields=id,slug,status,parent,author,title,content,link,modified_gmt",auth)
        check(row["id"] == i and row["slug"] == SLUG and row["parent"] == 0 and
              row["title"]["raw"] == TITLE and row["author"] == AUTHOR and row["status"] in ("draft","publish"),"identity")
        return row

    def content(row):
        return row["content"]["raw"].strip()

    author,_ = get(rest+"users/1?_fields=id,name",auth)
    check(author["id"] == AUTHOR and author["name"] in ("のり","のりさん"), "wrong author")
    before = counts(auth)
    same = lookup("pages")
    check(not lookup("posts") and len(same) <= 1, "slug collision")
    print("WEEKLY_PREFLIGHT", data["weekend_start"], author["name"], before, "matches", len(same),flush=True)
    if not same:
        check(expected == 0, "missing page")
        created = post(pages,auth,dict(status="draft",slug=SLUG,title=TITLE,content=body,author=AUTHOR))
        ident = created["id"]
        print("WEEKLY_DRAFT",ident,flush=True)
        original = read(ident)
        check(original["status"] == "draft" and content(original) == body, "draft mismatch")
    else:
        ident = same[0]["id"]
        check(not expected or expected == ident, "target changed")
        original = read(ident)
        if content(original) != body:
            check(ident == expected and original["status"] == "publish" and
                  digest(content(original)) == previous, "unreviewed edit")
            mark = re.search(r'id="tq-week-(\d{4}-\d\d-\d\d)"',content(original))
            check(mark and mark[1] < data["weekend_start"],"not a new week")
    endpoint = f"{pages}/{ident}"
    payload = {}
    if original["status"] == "draft":
        check(not expected and content(original) == body, "unexpected draft")
        payload["status"] = "publish"
    elif content(original) != body:
        payload["content"] = body
    if payload:
        check(original == read(ident) and len(lookup("pages")) == 1, "concurrent edit")
        print("WEEKLY_WRITE",ident,sorted(payload),flush=True)
        post(endpoint,auth,payload)
    live = read(ident)
    try:
        check(live["status"] == "publish" and live["link"] == URL and content(live) == body, "live mismatch")
        verify_public(data,fetch)
    except Exception:
        if payload and live == read(ident) and content(live) == body:
            undo = {"status":"draft"} if original["status"] == "draft" else {"content":content(original)}
            post(endpoint,auth,undo)
            restored = read(ident)
            check(restored["status"] == original["status"] and content(restored) == content(original),"restore failed")
            print("WEEKLY_RESTORED",ident,flush=True)
        raise
    after = counts(auth)
    check(read(ident) == live, "concurrent edit after publish")
    print("WEEKLY_VERIFIED",ident,URL,AUTHOR,digest(body),after,flush=True)
    return (f'週末釣り情報 {data["weekend_start"]}〜{data["weekend_end"]}　{URL}\n\n'
            f'ページID {ident} / publish / 投稿者 {AUTHOR}（{author["name"]}） / 署名 のり / HTTP 200 / 5県確認済み\n\n'
            f'本文 SHA-256 `{digest(body)}`\n\n'
            f'投稿 {before["published_posts"]} → {after["published_posts"]}、固定ページ {before["published_pages"]} → {after["published_pages"]}\n')


def apply(path, cfg, auth, api):
    check(path == ROOT/"config.json", "config path")
    summary = run(cfg,auth,api,datetime.now(JST))
    report = Path("reports/weekly-fishing/summary.md")
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(summary,encoding="utf-8")

import os,sys,json
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
sys.path.insert(0,"scripts")
from apply_editorial_draft_once import auth_header,fetch_post_by_id,raw_field,public_counts,get_json,SITE_URL
from gulliver_copy_benefit_20261214 import preflight,COPY,OLD_COPY
def forbidden(*a,**k): raise RuntimeError("read-only")
cfg=json.loads(Path("editorial/car-gulliver-copy-benefit-20261214/config.json").read_text())
auth=auth_header(os.environ["TSURIKUE_WP_USER"],os.environ["TSURIKUE_WP_APP_PASSWORD"])
preflight(cfg,auth,(fetch_post_by_id,raw_field,public_counts,forbidden,get_json,SITE_URL))
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={"width":393,"height":852},is_mobile=True,has_touch=True,locale="ja-JP")
    page.route("**/*",lambda r:r.continue_() if urlparse(r.request.url).hostname in ("tsurikue.com","fonts.googleapis.com","fonts.gstatic.com") else r.abort())
    for t in cfg["targets"]:
        response=page.goto(SITE_URL+"/"+t["slug"]+"/",wait_until="domcontentloaded",timeout=45000)
        if response.status!=200: raise RuntimeError("HTTP "+str(response.status))
        page.evaluate("""({id,mode,copy,old})=>{
          const b=document.querySelector('.post_content [data-id="'+id+'"]');
          if(!b)throw Error('button not found '+id);
          let c=b.nextElementSibling;
          if(mode!=='replace_centered'||c?.tagName!=='P'||c.textContent.trim()!==old||!c.classList.contains('has-text-align-center')||!c.classList.contains('has-small-font-size'))throw Error('caption drift');
          c.textContent=copy;
          c.classList.add('has-text-align-center','has-small-font-size');
        }""",{"id":t["button_id"],"mode":t["mode"],"copy":COPY,"old":OLD_COPY})
        for w in (360,393,430):
            page.set_viewport_size({"width":w,"height":852});page.evaluate("document.fonts.ready");page.wait_for_timeout(100)
            m=page.evaluate("""id=>{
              const b=document.querySelector('.post_content [data-id="'+id+'"]'),c=b.nextElementSibling,n=c.nextElementSibling,cs=getComputedStyle(c),bs=getComputedStyle(b.closest('.post_content'));
              const range=document.createRange();range.selectNodeContents(c);
              return {font:parseFloat(cs.fontSize),bodyFont:parseFloat(bs.fontSize),align:cs.textAlign,lines:[...range.getClientRects()].filter(r=>r.width>0).length,buttonGap:Math.round(c.getBoundingClientRect().top-b.getBoundingClientRect().bottom),following:n?.tagName,followingGap:n?Math.round(n.getBoundingClientRect().top-c.getBoundingClientRect().bottom):null};
            }""",t["button_id"])
            print("MICROCOPY_LAYOUT",json.dumps({"id":t["button_id"],"width":w,**m},ensure_ascii=False),flush=True)
            if m["align"]!="center" or m["font"]>=m["bodyFont"] or m["lines"]!=1 or not 0<=m["buttonGap"]<=24:raise RuntimeError("caption layout failed")
            if m["following"] in ("H2","H3") and m["followingGap"]<16: raise RuntimeError("heading gap too small")
    browser.close()

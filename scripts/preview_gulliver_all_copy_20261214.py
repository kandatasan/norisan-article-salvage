import os,sys,json
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
sys.path.insert(0,"scripts")
from apply_editorial_draft_once import auth_header,fetch_post_by_id,raw_field,public_counts,get_json,SITE_URL
from gulliver_all_copy_20261214 import preflight,COPY
def forbidden(*a,**k): raise RuntimeError("read-only")
cfg=json.loads(Path("editorial/car-gulliver-all-copy-20261214/config.json").read_text())
auth=auth_header(os.environ["TSURIKUE_WP_USER"],os.environ["TSURIKUE_WP_APP_PASSWORD"])
plans=preflight(cfg,auth,(fetch_post_by_id,raw_field,public_counts,forbidden,get_json,SITE_URL))
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={"width":393,"height":852},is_mobile=True,has_touch=True,locale="ja-JP")
    page.route("**/*",lambda r:r.continue_() if urlparse(r.request.url).hostname in ("tsurikue.com","fonts.googleapis.com","fonts.gstatic.com") else r.abort())
    total=0
    for t,_,_,_,changes in plans:
        response=page.goto(SITE_URL+"/"+t["slug"]+"/",wait_until="domcontentloaded",timeout=45000)
        if response.status!=200:raise RuntimeError("public HTTP "+str(response.status))
        page.evaluate("""({ids,changes,copy})=>{
          const modes=Object.fromEntries(changes);
          for(const id of ids){
            const b=document.querySelector('.post_content [data-id="'+id+'"]');if(!b)throw Error('missing '+id);
            let c=b.nextElementSibling;const mode=modes[id];
            if(mode==='replace_centered'){if(c?.tagName!=='P'||!c.classList.contains('has-small-font-size'))throw Error('center drift '+id);}
            else if(mode==='replace_custom'){if(!c?.classList.contains('tsq-cta-bottom'))throw Error('custom drift '+id);const n=document.createElement('p');c.replaceWith(n);c=n;}
            else if(mode){const n=document.createElement('p');b.after(n);c=n;}
            else if(c?.textContent.trim()!==copy)throw Error('existing copy drift '+id);
            c.textContent=copy;c.className='has-text-align-center has-small-font-size';
          }
        }""",{"ids":t["button_ids"],"changes":changes,"copy":COPY})
        for w in (360,393,430):
            page.set_viewport_size({"width":w,"height":852});page.evaluate("document.fonts.ready")
            results=page.evaluate("""ids=>ids.map(id=>{
              const b=document.querySelector('.post_content [data-id="'+id+'"]'),c=b.nextElementSibling,cs=getComputedStyle(c),root=getComputedStyle(b.closest('.post_content'));
              const r=document.createRange();r.selectNodeContents(c);
              return {id,align:cs.textAlign,small:parseFloat(cs.fontSize)<parseFloat(root.fontSize),lines:[...r.getClientRects()].filter(x=>x.width>0).length,buttonGap:Math.round(c.getBoundingClientRect().top-b.getBoundingClientRect().bottom)};
            })""",t["button_ids"])
            for m in results:
                if m["align"]!="center" or not m["small"] or m["lines"]!=1:raise RuntimeError("layout failure "+str(m))
                total+=1
            print("ALL_GULLIVER_LAYOUT",json.dumps({"post":t["post_id"],"width":w,"results":results},ensure_ascii=False),flush=True)
    browser.close()
    if total!=174:raise RuntimeError("layout check count drift")
    print("ALL_GULLIVER_LAYOUT_OK",total,flush=True)

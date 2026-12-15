"""Read-only live preflight plus browser preview of exact planned changes."""
import os, sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0,"scripts")
from apply_editorial_draft_once import auth_header,fetch_post_by_id,raw_field,public_counts,post_json,get_json,SITE_URL
from car_cta_mobile_batch_20261214 import preflight

cfg=json.loads(Path(sys.argv[1] if len(sys.argv)>1 else "editorial/car-cta-mobile-wave1b-20261214/config.json").read_text())
auth=auth_header(os.environ["TSURIKUE_WP_USER"],os.environ["TSURIKUE_WP_APP_PASSWORD"])
def forbidden(*args,**kwargs):
    raise RuntimeError("read-only audit")
preflight(cfg,auth,(fetch_post_by_id,raw_field,public_counts,forbidden,get_json,SITE_URL))
measure=r"""() => {
 const root=document.querySelector('.post_content');
 if(!root)throw Error('SWELL body missing');
 let issues=[];
 for(const el of root.querySelectorAll('p,h2,h3,h4,figcaption,.swell-block-button a')){
  if(!el.getClientRects().length||el.closest('table,script,style,iframe')||(el.tagName==='P'&&el.closest('.swell-block-button')))continue;
  let lines=[],forced=true,n;
  const walk=document.createTreeWalker(el,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
  while(n=walk.nextNode()){
   if(n.nodeName==='BR'){forced=true;continue;} if(n.nodeType!==3)continue;
   for(let i=0;i<n.length;){const ch=String.fromCodePoint(n.textContent.codePointAt(i)),end=i+ch.length;
    const r=document.createRange();r.setStart(n,i);r.setEnd(n,end);i=end;const g=r.getBoundingClientRect();
    if(!g.width||!g.height)continue;let last=lines.at(-1);
    if(!last||forced||Math.abs(last.y-g.top)>Math.max(4,g.height*.4)){last={y:g.top,forced,chars:''};lines.push(last);forced=false;} last.chars+=ch;
   }
  }
  for(let i=1;i<lines.length;i++){const l=lines[i],tail=l.chars.trim();
   if(!l.forced&&(!lines[i+1]||lines[i+1].forced)&&tail&&[...tail].length<=3&&[...lines[i-1].chars.trim()].length>=8)
    issues.push({tag:el.tagName,text:el.innerText.slice(0,260),tail,added:!!el.closest('[data-tsq-preview]')});
  }
 }
 return {count:issues.length,issues};
}"""
preview=r"""(t) => {
 const root=document.querySelector('.post_content');
 const parsed=s=>{const x=document.createElement('template');x.innerHTML=s;return x.content};
 const norm=s=>s.replace(/\s+/g,'').trim();
 for(const slot of t.patches){
  const anchor=parsed(slot.anchor).querySelector('p');
  const hits=[...root.querySelectorAll('p')].filter(e=>norm(e.textContent)===norm(anchor.textContent));
  if(hits.length!==1)throw Error('preview anchor count '+slot.id+' '+hits.length);
  const fragment=parsed(slot.insert_after);
  for(const el of fragment.querySelectorAll('img'))el.removeAttribute('src');
  for(const el of fragment.querySelectorAll('a'))el.setAttribute('href','#');
  for(const el of fragment.children)el.setAttribute('data-tsq-preview','1');
  hits[0].after(fragment);
 }
 for(const [a,b] of t.text_edits){
  if(a.includes('<br>')&&!a.includes('<td>')&&!a.includes('<tr>')){
   const hits=[...root.querySelectorAll('p')].filter(e=>e.innerHTML.includes(a));
   if(hits.length!==1)throw Error('line-break preview mismatch '+a);
   hits[0].innerHTML=hits[0].innerHTML.replace(a,b);continue;
  }
  if(a.startsWith('<th>')||a.startsWith('<td>')){
   const cells=s=>[...parsed('<table><tbody><tr>'+s+'</tr></tbody></table>').querySelectorAll('th,td')];
   const old=cells(a),next=cells(b),hits=[];
   for(const row of root.querySelectorAll('tr')){
    const all=[...row.cells];
    for(let i=0;i<=all.length-old.length;i++)if(old.length&&old.every((c,j)=>c.tagName===all[i+j].tagName&&c.innerHTML===all[i+j].innerHTML))hits.push(all.slice(i,i+old.length));
   }
   if(hits.length!==1||old.length!==next.length)throw Error('table cell preview mismatch '+a);
   hits[0].forEach((c,j)=>c.innerHTML=next[j].innerHTML);continue;
  }
  if(a.startsWith('<tr>')){
   const old=parsed('<table><tbody>'+a+'</tbody></table>').querySelector('tr');
   const next=parsed('<table><tbody>'+b+'</tbody></table>').querySelector('tr');
   const hits=[...root.querySelectorAll('tr')].filter(r=>r.innerHTML===old.innerHTML);
   if(hits.length!==1)throw Error('price row preview mismatch '+a);
   hits[0].replaceWith(next);continue;
  }
  if(a.includes('<')&&!a.startsWith('<td>')&&!a.endsWith('</p>')){
   const hits=[...root.querySelectorAll('p,li,figcaption,h2,h3,h4,td')].filter(e=>e.innerHTML.includes(a));
   if(hits.length!==1)throw Error('inline price preview mismatch '+a);
   hits[0].innerHTML=hits[0].innerHTML.replace(a,b);continue;
  }
  if(a.startsWith('<td>')){
   const old=[...parsed(a).querySelectorAll('td')],next=[...parsed(b).querySelectorAll('td')];
   const rows=[...root.querySelectorAll('tr')].filter(r=>r.cells.length>=2&&r.cells[0].textContent===old[0].textContent&&r.cells[1].textContent===old[1].textContent);
   if(rows.length!==1)throw Error('price table preview mismatch '+a); rows[0].cells[1].textContent=next[1].textContent;continue;
  }
  const from=a.replace(/<\/p>$/,''),to=b.replace(/<\/p>$/,'');
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n,hits=[];
  while(n=w.nextNode())if(n.textContent.includes(from))hits.push(n);
  if(!hits.length)throw Error('preview copy not found: '+from);
  for(const node of hits)node.textContent=node.textContent.replace(from,to);
 }
}"""
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':393,'height':852},is_mobile=True,has_touch=True,locale='ja-JP')
    page.route('**/*',lambda r:r.continue_() if any(s in r.request.url for s in ('tsurikue.com','fonts.googleapis.com','fonts.gstatic.com')) else r.abort())
    def scan():
        result={}
        for w in (360,393,430):
            page.set_viewport_size({'width':w,'height':852})
            page.evaluate('document.fonts.ready')
            page.wait_for_timeout(100)
            result[w]=page.evaluate(measure)
        return result
    for t in cfg['targets']:
        r=page.goto(SITE_URL+'/'+t['slug']+'/',wait_until='domcontentloaded',timeout=45000)
        if r.status!=200:raise RuntimeError('public HTTP '+str(r.status))
        original=scan()
        page.evaluate(preview,t)
        candidate=scan()
        if len(sys.argv)>1 and any(wave in sys.argv[1] for wave in ("wave2d","wave2e","wave2f","wave2g","wave2h")):
            for w in (360,393,430):
                page.set_viewport_size({"width":w,"height":852})
                page.evaluate("document.fonts.ready")
                results=page.evaluate("""ids=>ids.map(id=>{
                    const b=document.querySelector('.post_content [data-id="'+id+'"]'), c=b.nextElementSibling;
                    const cs=getComputedStyle(c), root=getComputedStyle(b.closest('.post_content')),r=document.createRange();
                    r.selectNodeContents(c);
                    return {id,align:cs.textAlign,small:parseFloat(cs.fontSize)<parseFloat(root.fontSize),lines:[...r.getClientRects()].filter(x=>x.width>0).length,gap:Math.round(c.getBoundingClientRect().top-b.getBoundingClientRect().bottom)};
                })""",[s["id"] for s in t["patches"]])
                print("TANTO_CAPTION_LAYOUT",json.dumps({"width":w,"results":results},ensure_ascii=False),flush=True)
                if any(m["align"]!="center" or not m["small"] or m["lines"]!=1 or not 0<=m["gap"]<=24 for m in results): raise RuntimeError("caption geometry mismatch")
        if any(w in sys.argv[1] for w in ("car-quality-wave3a","car-quality-wave3b","car-quality-wave3c","car-quality-wave3d")):
            for w in (360,393,430):
                page.set_viewport_size({"width":w,"height":852})
                results=page.evaluate("""()=>[...document.querySelectorAll('.post_content [data-id]')].filter(b=>b.querySelector('a[href*="4B65SD+8DUSHE+9QU+NVHCY"]')).map(b=>{
                  const c=b.nextElementSibling,cs=getComputedStyle(c),r=document.createRange();r.selectNodeContents(c);
                  return {id:b.dataset.id,copy:c.textContent.trim(),align:cs.textAlign,lines:[...r.getClientRects()].filter(x=>x.width>0).length,gap:Math.round(c.getBoundingClientRect().top-b.getBoundingClientRect().bottom)};
                })""")
                if (len(results)!={2530:0,2575:0,3953:0,3973:3,3993:0,4004:2,4026:0}[t["post_id"]] if "car-quality-wave3d" in sys.argv[1] else not results) or any(m["copy"]!="ネット未掲載の中古車も探せる！" or m["align"]!="center" or m["lines"]!=1 for m in results): raise RuntimeError("existing caption mismatch")
                print("QUALITY_CAPTION_LAYOUT",json.dumps({"width":w,"results":results},ensure_ascii=False),flush=True)
        print("MOBILE_BATCH_PREVIEW "+json.dumps({'slug':t['slug'],'before':original,'after':candidate},ensure_ascii=False),flush=True)
    browser.close()

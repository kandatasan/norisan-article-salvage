'use strict';
const fs=require('fs');
const vm=require('vm');
const assert=require('assert');
const source=fs.readFileSync('ops/wp-japan-licence-check/tsurikue-can-drive-japan.php','utf8');
const hit=source.match(/function tsu_drive_checker_js\(\)\s*\{\s*return <<<'JS'\n([\s\S]*?)\nJS;/);
assert(hit,'PHP nowdoc JavaScript extractable');
const sandbox={document:{addEventListener(){}},window:{},console};
vm.runInNewContext(hit[1],sandbox,{timeout:3000});
const decide=sandbox.window.tsurikueDriveDecide;
assert.strictEqual(typeof decide,'function');
function check(country,document,valid='yes',reentry='no',arrival='planning'){
  return decide({country,document,valid,reentry,arrival});
}
assert.strictEqual(check('jp','japan').tone,'possible','valid Japanese licence');
assert.strictEqual(check('fr','translation').tone,'possible','French translation route');
assert.strictEqual(check('de','translation').tone,'possible','German translation route');
assert.strictEqual(check('tw','translation').tone,'possible','Taiwan translation route');
assert.strictEqual(check('mc','translation').tone,'possible','Monaco translation route');
assert.strictEqual(check('us','translation').tone,'stop','Translation not universal');
assert.strictEqual(check('cn','translation').tone,'stop','Translation not universal for China');
assert.strictEqual(check('us','original').tone,'stop','Foreign licence alone cannot qualify');
assert.strictEqual(check('us','vienna').tone,'stop','Vienna permit cannot qualify');
assert.strictEqual(check('ca','geneva').tone,'possible','Geneva potential only');
assert(check('ca','geneva').summary.includes('does not prove'),'No automatic IDP qualification');
assert.strictEqual(check('ca','geneva','no').tone,'stop','Expired document');
assert.strictEqual(check('ca','geneva','unsure').tone,'check','Unknown validity');
assert.strictEqual(check('ca','geneva','yes','yes').tone,'check','Resident short re-entry');
assert.strictEqual(check('ca','geneva','yes','yes').compare,false,'No monetization when resident status unclear');
assert.strictEqual(check('ca','unsure').compare,false,'Unknown documents');
assert.strictEqual(check('ca','original').compare,false,'Do not promote rental on stop');
assert.strictEqual(check('fr','translation').compare,true,'Only conditional comparison');
assert.strictEqual(check('jp','japan','yes','yes').tone,'possible','Resident rule not for valid domestic licence');
assert.strictEqual(check('','geneva').tone,'check','Missing issuer');
assert.strictEqual(check('us','geneva','yes','no','yearplus').tone,'stop','Over-one-year landing blocks driving');
assert.strictEqual(check('us','geneva','yes','no','yearplus').compare,false,'No affiliate after expiry of landing period');
assert.strictEqual(check('us','geneva','yes','no','unsure').tone,'check','Unknown landing date cannot qualify');
assert.strictEqual(check('us','geneva','yes','no','notapplicable').compare,false,'N/A landing only for Japan-issued licence');
assert.strictEqual(check('us','geneva','yes','no','underone').tone,'possible','Known recent landing can be preliminary');
assert.strictEqual(check('us','geneva','yes','yes','yearplus').tone,'stop','Resident re-entry must not turn expired into conditional');
assert.strictEqual(check('us','vienna','yes','no','yearplus').tone,'stop','Vienna and old landing remain blocked');
assert(check('us','vienna','yes','no','yearplus').title.includes('Vienna'),'Specific illegal-route warning remains');
assert.strictEqual(check('other','original').tone,'stop','Other must not downgrade original-licence-only stop');
assert.strictEqual(check('us','original','yes','no','unsure').tone,'stop','Unknown landing must not downgrade invalid original-only route');
for(const c of ['cn','vn','id','fr','be','mc','de','ch','tw','jp','other']){
  assert.strictEqual(check(c,'geneva').compare,false,'Unknown/alternative Geneva issuer not sold: '+c);
  assert.notStrictEqual(check(c,'geneva').tone,'possible','Unknown/alternative Geneva issuer not marked possible: '+c);
}
assert.strictEqual(check('ph','geneva').tone,'possible','Philippines Geneva 1949 route');
assert.strictEqual(check('hk','geneva').tone,'possible','Hong Kong Geneva 1949 route');
assert.strictEqual(check('fr','translation','yes','no','yearplus').tone,'stop','Translation route ends after one year');
assert.strictEqual(check('fr','translation','yes','yes','planning').tone,'check','Resident short re-entry needs review');
assert.strictEqual(check('jp','japan','yes','no','notapplicable').tone,'possible','Japanese licence ignores arrival count');
assert.strictEqual(check('jp','original','yes','no','notapplicable').tone,'possible','Japanese original-only licence ignores visitor landing period');
assert.strictEqual(check('jp','original','yes','yes','notapplicable').tone,'possible','Japanese licence does not trigger foreign-licence re-entry restriction');
assert.strictEqual(check('jp','original','yes','no','yearplus').tone,'possible','Domestic licence does not expire because landing was over one year ago');
assert.strictEqual(decide({country:'us',document:'geneva',valid:'yes',reentry:'no'}).tone,'check','Missing arrival is not approved');
assert.strictEqual(check('ae','geneva').tone,'check');
assert.strictEqual(check('ae','geneva').compare,false);
assert(check('fr','geneva').steps.join(' ').includes('authorised Japanese translation'));
const issuers=Array.from(source.matchAll(/<option value="([a-z]+)">/g),m=>m[1]);
let cases=0;
for(const c of issuers)for(const d of ['original','geneva','vienna','translation','japan','unsure'])
for(const v of ['yes','no','unsure'])for(const r of ['no','yes','unsure'])
for(const a of ['underone','planning','yearplus','unsure','notapplicable']){
  const x=check(c,d,v,r,a);
  cases++;
  if(x.compare){
    assert.strictEqual(x.tone,'possible');
    assert.strictEqual(v,'yes');
    if(c!=='jp'){
      assert.strictEqual(r,'no');
      assert(['underone','planning'].includes(a));
      assert(['translation','geneva'].includes(d));
      if(d==='translation') assert(['fr','de','be','ch','mc','tw'].includes(c));
    }else assert(['japan','original'].includes(d));
  }
}
console.log('Japan licence checker JS decision regression PASS',cases);

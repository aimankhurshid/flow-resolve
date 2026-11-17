// Build order / Make tightened copy run on the ANALYZED timeline (the clean clip), not whatever Resolve has open.
// Live bug (Aiman, 2026-11-18): GW-02 Spoken 56s v1 (its build) was open, FLOW followed the clean clip, reorder used the
// open timeline -> "The open timeline isn't the one that was analyzed" -> Build order failed.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__a={};
 window.flow={run:async(c,a)=>{window.__a[c]=a;
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1 v1',key:'kb',cached:true,env:true};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(600);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.evaluate(async()=>{analysis={key:'k1',timeline:'T1',fps:30,start:0,end:900,words:[['a',0,5]],cuts:[]};window.ensureAnalysis=async()=>true;
  story={mode:'C',modes:{C:{id:'C',name:'Q',eligible:true,segments:[{a:10,b:20},{a:0,b:9}]}}};await buildOrder()});
const r=await p.evaluate(()=>window.__a.reorder);
ok(r&&r.timeline==='T1'&&r.key==='k1','reorder runs on the analyzed timeline: '+JSON.stringify(r));
ok(await p.evaluate(()=>tiArgs(true).timeline)==='T1','tighten runs on the analyzed timeline');
ok(!errs.length,errs.join('|'));
console.log('order timeline ok');await b.close()})();

// Refresh (Aiman 2026-11-18: "does it do anything?"): it always says what happened, retries by itself while Resolve is
// busy (quiet window after a job), and with nothing loaded yet it loads the clip Resolve has open (was: header only).
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.addInitScript(()=>{window.__RF_RETRY=200;window.__calls=[];window.__busy=0;window.__st={type:'status',resolve:false};
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status'){if(window.__busy>0){window.__busy--;return{type:'busy',holder:'Resolve settling'}}return window.__st}
   if(c==='analyze')return{type:'analyzed',key:'k2',timeline:'GW-02 Spoken 56s',cached:true,fps:25,start:0,end:100,cuts:[],words:[['hi',0,10]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='tl_video')return{type:'busy'};
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(600);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const log=()=>p.$eval('#log',e=>e.textContent);
// Resolve open, clip has a saved transcript, nothing loaded: Refresh loads it
await p.evaluate(()=>{window.__st={type:'status',resolve:true,project:'P',timeline:'GW-02 Spoken 56s',key:'k2',cached:true,env:true,open_kind:'clip',open_key:'k2'};window.__calls.length=0});
await p.click('#refresh');await p.waitForTimeout(600);
ok(await p.evaluate(()=>window.__calls.includes('analyze')),'nothing loaded: Refresh loads the open clip: '+await p.evaluate(()=>window.__calls.join(',')));
ok(/Refresh: Resolve has GW-02 Spoken 56s open, loading it/.test(await log()),'says it is loading it');
ok(await p.evaluate(()=>analysis&&analysis.key==='k2'),'clip loaded');
// same clip again: says FLOW is on it
await p.click('#refresh');await p.waitForTimeout(400);
ok(/FLOW is on it/.test(await log()),'same clip: says FLOW is on it');
// busy twice, then answers: says busy, tries again by itself, ends on the answer, button usable
await p.evaluate(()=>{window.__busy=2});await p.click('#refresh');await p.waitForTimeout(150);
ok(/Refresh: Resolve is busy/.test(await log()),'busy: says so');
await p.waitForTimeout(800);
const n=await p.evaluate(()=>window.__calls.filter(c=>c==='status').length);
ok((await log()).match(/FLOW is on it/g).length>=2,'after busy it retried by itself and answered');
ok(!(await p.$eval('#refresh',e=>e.disabled))&&await p.$eval('#refresh',e=>e.textContent)==='Refresh','button back to normal');
// Resolve gone
await p.evaluate(()=>{window.__st={type:'status',resolve:false}});await p.click('#refresh');await p.waitForTimeout(300);
ok(/Refresh: Resolve not reachable/.test(await log()),'Resolve gone: says so');
ok(!errs.length,errs.join('\n'));
console.log('refresh button ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

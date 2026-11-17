// Check sync (Aiman 2026-11-18): captions sometimes show up a bit after the words. The Captions card's Check sync button
// asks the engine (sync_check), lists late/early captions (click = jump the preview to the word), and Fix puts the
// engine's fixed times in the plan as edits, so the blue button turns into Rebuild (timing can't change in place).
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1500}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__sync=[];
 const caps=()=>[{id:0,text:'hi there',start:90000,end:90020,role:'Normal',style:'FLOW Viral White',words:[['hi',90002,90010],['there',90010,90020]]},
   {id:1,text:'late one',start:90026,end:90050,role:'Normal',style:'FLOW Viral White',words:[['late',90020,90030],['one',90030,90050]]},
   {id:2,text:'fine',start:90060,end:90080,role:'Normal',style:'FLOW Viral White',words:[['fine',90062,90080]]}];
 window.flow={run:async(c,a)=>{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:30,start:90000,end:91000,cuts:[],words:[['hi',90002,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:30,start:90000,look:'viral',pill:null,hook:null,size:'medium',captions:caps()};
   if(c==='sync_check'){window.__sync.push(a);const f=caps();f[1].start=90018;f[0].end=90018;
     return{type:'sync_checked',key:a.key,timeline:'T1 v1',audio:true,heard:2,checked:3,global:null,tol:2,source:'timeline',
       late:[{id:1,text:'late one',start:90026,plan_start:90026,word:90020,frames:6,sec:0.2}],early:[],captions:f,fixed_ids:[0,1],
       msg:'1 of 3 captions come in late (up to 6 frames, 0.20 s). Fix moves them to 2 frames before the word.'}}
   if(c==='apply')return{type:'applied',timeline:'T1 v1',key:a.plan.key,done:0,removed:0,rebuild:a.plan.captions.filter(c=>c.edited).map(c=>({start:c.start,why:'timing'})),hooks_moved:0};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:30,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 v1',key:a.key,captions:3,verified:3,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
ok(await p.$eval('#capCard',e=>!!e.querySelector('#syncBtn')),'Check sync button sits in the Captions card');
await p.click('#syncBtn');await p.waitForTimeout(200);
ok(/Build captioned timeline first/.test(await p.textContent('#syncOut')),'no plan yet: says build first');
ok(!(await p.evaluate(()=>window.__sync.length)),'no plan: engine not asked');
await p.click('#plan');await p.waitForTimeout(800);
ok(await p.evaluate(()=>isBuilt()),'built');
await p.click('#syncBtn');await p.waitForTimeout(300);
{const a=await p.evaluate(()=>window.__sync.pop());ok(a&&a.key==='k1'&&a.timeline==='T1 v1','asks the engine with the key and the built timeline: '+JSON.stringify(a))}
ok(/1 of 3 captions come in late/.test(await p.textContent('#syncOut')),'shows the engine\'s summary: '+await p.textContent('#syncOut'));
ok(/T1 v1 and the audio/.test(await p.textContent('#syncOut')),'says what it read');
const rows=await p.$$eval('#syncList .syncRow',r=>r.map(x=>x.textContent));
ok(rows.length===1&&/0\.9 s · 6 fr late · "late one"/.test(rows[0]),'one row: time, frames late, text: '+rows);
await p.evaluate(()=>{window.__seek=null;const v=$('lpVid');Object.defineProperty(v,'currentTime',{set(x){window.__seek=x},get(){return 0},configurable:true})});
await p.click('#syncList .syncRow');
ok(await p.evaluate(()=>window.__seek)!==null&&Math.abs(await p.evaluate(()=>window.__seek)-20/30)<1e-6,'click a row jumps the preview to the word: '+await p.evaluate(()=>window.__seek));
ok(await p.isVisible('#syncFix')&&(await p.textContent('#syncFix'))==='Fix 1','Fix 1 button');
ok(await p.evaluate(()=>plan.captions[1].start)===90026,'check alone changes nothing');
await p.click('#syncFix');await p.waitForTimeout(1800);
ok(await p.evaluate(()=>plan.captions[1].start===90018&&plan.captions[0].end===90018&&plan.captions[2].start===90060),'Fix puts the engine\'s times in the plan, others untouched');
ok(await p.evaluate(()=>plan.captions[0].edited&&plan.captions[1].edited&&!plan.captions[2].edited),'moved captions count as edits');
ok(/^Rebuild 2 changes/.test(await p.textContent('#plan')),'blue button says Rebuild: '+await p.textContent('#plan'));
ok(/press the blue Rebuild 2 changes button/.test(await p.textContent('#syncOut')),'tells him to Rebuild: '+await p.textContent('#syncOut'));
ok(!(await p.isVisible('#syncFix'))&&!(await p.$$('#syncList .syncRow')).length,'list and Fix cleared after fixing');
ok(!errs.length,errs.join('\n'));
console.log('ok  sync_check_panel_test');await b.close()})().catch(e=>{console.log('FAIL: '+e.message);process.exit(1)});

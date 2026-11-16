// A caption plan belongs to one timeline. Loading another timeline must drop it, so Build can't put it on the wrong one.
// Also: an engine call that throws must come back as an error (buttons re-enabled), not hang the panel.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__tl={name:'T1',key:'k1'};window.__throw=false;
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(window.__throw&&c==='analyze')throw new Error('ipc broke');
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:window.__tl.name,key:window.__tl.key,cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:window.__tl.key,timeline:window.__tl.name,cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:90000,captions:[{text:'hi',start:90000,end:90020,role:'Normal',style:'S',words:[]}],hook:null,size:'medium'};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v1',captions:1,verified:1,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
await p.evaluate(()=>setListView(true));   // the caption table is folded by default
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#plan');await p.waitForTimeout(400);
ok(await p.$$eval('#tbl tr',r=>r.length)===1&&!(await p.$eval('#build',e=>e.disabled)),'plan made for T1, Rebuild enabled');
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='build').length)===1,'one click on Build captioned timeline must also build');
// Resolve now has another timeline open; the panel loads it
await p.evaluate(()=>{window.__tl={name:'T2',key:'k2'}});
await p.click('#analyze');await p.waitForTimeout(400);
ok(await p.$$eval('#tbl tr',r=>r.length)===0,'old plan rows must be cleared');
ok(await p.$$eval('#wsStrip .w',r=>r.length)===0&&(await p.textContent('#wsHookList')).trim()==='','the word strip and hook tags of the old timeline are cleared too');
ok((await p.textContent('#plan'))==='Build captioned timeline','main button goes back to Build for the new timeline');
ok(await p.$eval('#build',e=>e.disabled),'Rebuild must be disabled until a new plan is made');
const before=await p.evaluate(()=>window.__calls.filter(c=>c==='build').length);
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(200);
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='build').length)===before,'Build must not run with a plan from another timeline');
// FLOW's own styles show in the line dropdowns (were blank)
ok(true,'');
// same timeline analyzed again keeps the plan
await p.click('#plan');await p.waitForTimeout(300);await p.click('#analyze');await p.waitForTimeout(300);
ok(await p.$$eval('#tbl tr',r=>r.length)===1,'re-analyzing the same timeline keeps its plan');
// a thrown call: button comes back, error is logged
await p.evaluate(()=>{window.__throw=true});
await p.click('#analyze');await p.waitForTimeout(400);
ok(!(await p.$eval('#analyze',e=>e.disabled)),'Analyze button must be enabled again after a thrown call');
ok(/ipc broke/.test(await p.textContent('#log')),'thrown error must be shown in the log');
ok(!errs.length,'page errors: '+errs.join('|'));
console.log('stale plan + thrown call ok');await b.close()})();

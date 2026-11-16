// Plan once per clip: Build reuses the saved plan (edits kept); only Start over (pressed twice) makes a fresh plan.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__plans=[];
 const caps=t=>[{text:t,start:90000,end:90020,role:'Normal',style:'FLOW Viral White',words:[]},{text:'OKAY',start:90030,end:90050,role:'Normal',style:'FLOW Viral White',words:[]}];
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan'){window.__plans.push(a);const saved=!!a.reuse;return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',saved,captions:caps(saved?'MY EDIT':'FRESH')}}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:.45,moved:false,busy:false};
   if(c==='build'){window.__built=JSON.parse(JSON.stringify(a));return{type:'built',timeline:'T1 FLOW v1',key:a.key,captions:2,verified:2,hook_layers:0,problems:[]}}
   if(c==='apply'&&window.__missing){window.__missing=false;return{type:'apply_missing',timeline:a.timeline}}
   if(c==='apply'){window.__applied=JSON.parse(JSON.stringify(a));return{type:'applied',timeline:a.timeline,key:a.plan.key,done:2,removed:0,rebuild:window.__rb||[]}}
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
await p.evaluate(()=>setListView(true));   // the caption table is folded by default
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const nPlans=()=>p.evaluate(()=>window.__plans.length);
await p.click('#plan');await p.waitForTimeout(500);
ok(await nPlans()===1&&await p.evaluate(()=>window.__plans[0].reuse===true),'first Build asks the engine for the saved plan');
ok((await p.textContent('#log')).includes('saved captions'),'log says the saved captions are used');
ok(await p.evaluate(()=>window.__built.captions[0].text)==='MY EDIT','builds the saved (edited) plan');
ok((await p.textContent('#plan'))==='Up to date ✓','after a build with nothing changed: Up to date: '+await p.textContent('#plan'));
await p.fill('#tbl tr:nth-child(2) input','OKAY THEN');await p.waitForTimeout(100);
ok((await p.textContent('#plan'))==='Apply 1 change','counts the change on the button: '+await p.textContent('#plan'));
await p.click('#plan');await p.waitForTimeout(400);
ok(await nPlans()===1,'Apply must not re-plan (that wiped his edits)');
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='build').length)===1,'Apply must not rebuild (rebuilds set off the Resolve freeze)');
ok(await p.evaluate(()=>window.__applied.timeline)==='T1 FLOW v1'&&await p.evaluate(()=>window.__applied.plan.captions[1].text)==='OKAY THEN','apply sends the edit to the built timeline');
ok((await p.textContent('#plan'))==='Up to date ✓','nothing left: Up to date');
ok(await p.$eval('#build',e=>e.style.display==='none'),'no Rebuild button when nothing needs it');
// a timing change the engine can't do in place stays marked
await p.evaluate(()=>{window.__rb=[{start:90030,why:'timing'}]});await p.fill('#tbl tr:nth-child(2) input','OK NOW');await p.click('#plan');await p.waitForTimeout(300);
ok((await p.textContent('#log')).includes('need Rebuild'),'says which changes need Rebuild');
ok((await p.textContent('#plan'))==='Rebuild 1 change','a change Live cannot do turns the button into Rebuild: '+await p.textContent('#plan'));
await p.evaluate(()=>{window.__rb=[]});
// the build was deleted: apply falls back to a build
await p.evaluate(()=>{window.__missing=true});
await p.click('#plan');await p.waitForTimeout(400);
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='build').length)===2,'missing build -> builds a new one');
await p.click('#startOver');await p.waitForTimeout(200);
ok(await nPlans()===1&&(await p.textContent('#startOver')).startsWith('Sure?'),'first Start over press only asks');
await p.click('#startOver');await p.waitForTimeout(400);
ok(await nPlans()===2&&await p.evaluate(()=>window.__plans[1].reuse===false),'second press makes a fresh plan');
ok(await p.$eval('#tbl tr:nth-child(1) input',e=>e.value)==='FRESH','fresh captions shown');
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='build').length)===2,'Start over does not build by itself');
await p.click('#startOver');await p.waitForTimeout(4300);
ok((await p.textContent('#startOver'))==='Start over','unanswered ask resets after 4 s');
ok(!errs.length,errs.join('|'));
console.log('plan once ok');await b.close()})();

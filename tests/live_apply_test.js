// "Live in Resolve": preview edits (drag, size, text) reach the built timeline by themselves, debounced, one apply at a time,
// never before the first build, and not at all when the switch is off.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__applies=[];window.__liveMs=300;
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',
     captions:[{text:'100K DOLLARS',start:90000,end:90020,role:'Number',style:'FLOW Viral Red',words:[]},{text:'OKAY',start:90030,end:90050,role:'Normal',style:'FLOW Viral White',words:[]}]};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v1',key:'k1',captions:2,verified:2,hook_layers:0,problems:[]};
   if(c==='apply'){window.__applies.push({y:a.plan.y,scale:a.plan.scale,text:a.plan.captions[1].text});await new Promise(r=>setTimeout(r,150));return{type:'applied',timeline:'T1 FLOW v1',key:'k1',done:1,removed:0,rebuild:[]}}
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const n=()=>p.evaluate(()=>window.__applies.length);
ok(await p.$eval('#liveOn',e=>e.checked),'Live in Resolve is on by default');
// before any build: a drag must not apply
await p.click('#plan');await p.waitForTimeout(700);                     // plan + build
await p.evaluate(()=>setPlace(.2));await p.waitForTimeout(1200);
ok(await n()===1,'one drag after the build applies once: '+await n());
// many quick drags -> one apply (debounce), with the LAST height
await p.evaluate(async()=>{for(const y of [.3,.35,.4,.45,.5]){setPlace(y);await new Promise(r=>setTimeout(r,40))}});await p.waitForTimeout(1400);
ok(await n()===2,'a burst of drags is one apply: '+await n());
ok(await p.evaluate(()=>window.__applies[1].y)===.5,'applies the last position');
// text edit goes live too
await p.fill('#tbl tr:nth-child(2) input','OKAY THEN').catch(async()=>{await p.click('#listView');await p.fill('#tbl tr:nth-child(2) input','OKAY THEN')});
await p.waitForTimeout(1400);
ok(await n()===3&&await p.evaluate(()=>window.__applies[2].text)==='OKAY THEN','text edit applied live');
// same state again: nothing to apply
await p.waitForTimeout(800);ok(await n()===3,'no loop: idle after apply');
// switch off: nothing applies
await p.click('#liveOn');await p.evaluate(()=>setPlace(.6));await p.waitForTimeout(1400);
ok(await n()===3,'switch off stops live apply');
await p.click('#liveOn');await p.waitForTimeout(1400);
ok(await n()===4,'switching back on applies the pending change');
ok(!errs.length,errs.join('|'));
console.log('live apply ok');await b.close()})();

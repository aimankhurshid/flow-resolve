// Bug 2026-11-17 (live): Rebuild baked 2 pending changes in, the engine's saved plan came back with FEWER captions than the
// panel's table, `chgCount` walked the stale table rows, threw, and the blue button stayed "Rebuild 2 changes".
// After a rebuild that returns a different caption list the button must read Up to date, with no page errors.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];
 const cap=(t,s)=>({id:null,text:t,start:s,end:s+20,role:'Normal',style:'FLOW Viral White',words:[]});
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',
     captions:[cap('ONE',90000),cap('TWO',90030),cap('THREE',90060)]};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build'){const n=window.__calls.filter(x=>x==='build').length;
     // 2nd build: two captions merged into one, engine's saved plan is shorter than the panel's table
     return n<2?{type:'built',timeline:'T1 FLOW v1',key:'k1',captions:3,verified:3,hook_layers:0,problems:[]}
       :{type:'built',timeline:'T1 FLOW v1',key:'k1',captions:2,verified:2,hook_layers:0,problems:[],
         plan_captions:[Object.assign(cap('ONE TWO',90000),{id:0,end:90050}),Object.assign(cap('THREE',90060),{id:1})]}}
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const btn=()=>p.$eval('#plan',e=>[e.textContent,e.disabled]);
if(await p.$eval('#liveOn',e=>e.checked))await p.click('#liveOn');
await p.click('#plan');await p.waitForTimeout(700);
let [t]=await btn();ok(t==='Up to date ✓','after first build: Up to date, got '+t);
// two captions now need a rebuild (the engine said "timing")
await p.evaluate(()=>{plan.captions[0].edited=true;plan.captions[1].edited=true;chgCount()});
[t]=await btn();ok(t==='Rebuild 2 changes','two timing changes -> Rebuild 2 changes, got '+t);
await p.click('#plan');await p.waitForTimeout(800);
[t]=await btn();ok(t==='Up to date ✓','after the rebuild (fewer captions back): Up to date, got '+t);
ok(await p.$$eval('#tbl tr',r=>r.length)===2,'caption table shows the 2 captions the engine kept');
ok(!errs.length,errs.join('\n'));
console.log('rebuild fewer captions ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

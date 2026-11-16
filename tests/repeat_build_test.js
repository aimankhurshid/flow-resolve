// Fail-safe: nothing changed = nothing runs. "Up to date ✓" is disabled and builds/applies nothing; a dragged
// position (Live off) still reads "Apply placement"; Apply on a deleted build asks before a full build.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__missing=false;
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',
     captions:[{text:'ONE',start:90000,end:90020,role:'Normal',style:'FLOW Viral White',words:[]},{text:'TWO',start:90030,end:90050,role:'Normal',style:'FLOW Viral White',words:[]}]};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v1',key:'k1',captions:2,verified:2,hook_layers:0,problems:[]};
   if(c==='apply')return window.__missing?{type:'apply_missing',timeline:a.timeline}:{type:'applied',timeline:'T1 FLOW v1',key:'k1',done:1,removed:0,rebuild:[]};
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const cnt=c=>p.evaluate(c=>window.__calls.filter(x=>x===c).length,c);
const btn=()=>p.$eval('#plan',e=>[e.textContent,e.disabled]);
if(await p.$eval('#liveOn',e=>e.checked))await p.click('#liveOn');      // Live off: every run below is a click
await p.click('#plan');await p.waitForTimeout(700);
ok(await cnt('build')===1,'first press builds');
let [t,d]=await btn();ok(t==='Up to date ✓'&&d,'after build: Up to date ✓ and disabled, got '+t+' '+d);
await p.evaluate(()=>planAndBuild());await p.evaluate(()=>planAndBuild());await p.waitForTimeout(300);
ok(await cnt('build')===1&&await cnt('apply')===0,'Up to date: no build, no apply ('+await cnt('build')+'/'+await cnt('apply')+')');
// a dragged position is a change even with no text edits
await p.evaluate(()=>setPlace(.3));await p.waitForTimeout(100);
[t,d]=await btn();ok(t==='Apply placement'&&!d,'drag -> Apply placement enabled, got '+t+' '+d);
await p.click('#plan');await p.waitForTimeout(400);
ok(await cnt('apply')===1&&await cnt('build')===1,'Apply placement applies once, no build');
[t,d]=await btn();ok(t==='Up to date ✓'&&d,'after apply: Up to date again, got '+t);
await p.evaluate(()=>planAndBuild());await p.waitForTimeout(300);ok(await cnt('apply')===1,'no second apply');
// build deleted in Resolve: Apply asks first; No = nothing built
await p.evaluate(()=>{window.__missing=true;setPlace(.4)});await p.waitForTimeout(100);
p.once('dialog',dl=>dl.dismiss());await p.click('#plan');await p.waitForTimeout(400);
ok(await cnt('build')===1,'build gone + answer No: no build');
p.once('dialog',dl=>dl.accept());await p.click('#plan');await p.waitForTimeout(600);
ok(await cnt('build')===2,'build gone + answer Yes: one new build');
ok(!errs.length,errs.join('\n'));
console.log('repeat build ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

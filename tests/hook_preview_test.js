// Aiman 2026-11-17: a hook that is already placed on the timeline (plan.hooks, saved) was INVISIBLE in the live preview:
// only the pending pick (plan.hook) was drawn, and the captions under a placed hook are switched off. It must draw while it plays.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{
 const cap=(t,s)=>({id:null,text:t,start:s,end:s+20,role:'Normal',style:'FLOW Viral White',words:[]});
 window.flow={run:async(c,a)=>{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',captions:[cap('ONE',90000),cap('TWO',90300)]};
   if(c==='pvsource'){window.__pv=(window.__pv||[]).concat([a])}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
if(await p.$eval('#liveOn',e=>e.checked))await p.click('#liveOn');
await p.click('#plan');await p.waitForTimeout(700);
const at=s=>p.evaluate(s=>{Object.defineProperty(document.getElementById('lpVid'),'currentTime',{value:s,configurable:true});lpFrame();const h=document.getElementById('lpHook');return[h.textContent.replace(/\s+/g,' '),h.dataset.placed||'',getComputedStyle(h,'::before').content]},s);
// the Load preview BUTTON must ask the engine to make the video (the click event used to become `quiet` = cached_only: nothing ever rendered)
await p.evaluate(()=>{window.__pv=[];pvInfo=null;document.getElementById('lpVid').removeAttribute('src')});
await p.click('#lpLoad');await p.waitForTimeout(300);
ok((await p.evaluate(()=>window.__pv)).length===1&&!(await p.evaluate(()=>window.__pv[0].cached_only)),'Load preview button asks for a real preview, not cached_only: '+JSON.stringify(await p.evaluate(()=>window.__pv)));
// a placed hook: words 90310.. 90320, range 90305-90350 (frame = 90000 + t*25)
await p.evaluate(()=>{plan.hooks=[{preset:10,timeline:'T1 v1',words:[['George',90310,90318],['Washington.',90320,90335]],range:[90305,90350]}];plan.hook=null});
let r=await at((90315-90000)/25);ok(r[0]==='George'&&r[1]==='1','placed hook draws its first word at its start, got '+JSON.stringify(r));
r=await at((90330-90000)/25);ok(r[0]==='George Washington.','and both words once spoken, got '+JSON.stringify(r));
ok(/on the timeline/.test(r[2]),'label says it is on the timeline, not "animates after Build": '+r[2]);
r=await at((90360-90000)/25);ok(r[0]==='','nothing after the hook ends, got '+JSON.stringify(r[0]));
r=await at((90100-90000)/25);ok(r[0]==='','nothing before it starts');
// a pending pick (not placed yet) still draws as before
await p.evaluate(()=>{plan.hooks=[];plan.hook={preset:4,words:[['Hey',90010,90018]],range:[90005,90040]}});
r=await at((90020-90000)/25);ok(r[0]==='Hey'&&r[1]===''&&/animates after Build/.test(r[2]),'pending pick unchanged: '+JSON.stringify(r));
ok(await p.$eval('#lpSize',e=>e.min)==='1','size slider goes down to 1% (was 50%)');
await p.evaluate(()=>setScale(0.01));ok(await p.$eval('#lpSizeV',e=>e.textContent)==='1%'&&await p.evaluate(()=>plan.scale)===0.01,'1% is accepted');
ok(!errs.length,errs.join('\n'));
console.log('hook preview ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

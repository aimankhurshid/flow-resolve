// Aiman 2026-11-17: Shape / Picture must stay usable AFTER captions are applied. Before: they sat inside the Make
// timelines card, which is dimmed (opacity .4, pointer-events none) once the guided step is Review / Captions, and the
// Captions tab had no such control. Now: always clickable, and the Captions tab reshapes the open clip + its build in place.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__shape=[];
 const cap=(t,s)=>({id:null,text:t,start:s,end:s+20,role:'Normal',style:'FLOW Viral White',words:[]});
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',captions:[cap('ONE',90000),cap('TWO',90030)]};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v1',key:'k1',captions:2,verified:2,hook_layers:0,problems:[]};
   if(c==='shape_now'&&window.__busyOnce){window.__busyOnce=false;return{type:'busy',holder:'quiet'}}
   if(c==='shape_now')return{type:'shape_now',timeline:a.timeline,shape:window.__now||'9x16',fit:'fit',w:1080,h:1920};
   if(c==='clips_shape'){window.__shape.push(a);return{type:'clips_shaped',done:['T1','T1 FLOW v1'],builds:['T1 FLOW v1'],same:[],failed:[],warn:[]}}
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
// 1. Find tab at the Captions step (clip kept, captions next): the Shape / Picture controls are not dimmed or blocked
await p.click('#tabFind').catch(()=>{});await p.evaluate(()=>fdStepApply('captions'));
const live=await p.evaluate(()=>['fdShape','fdFit'].map(id=>{const e=document.getElementById(id);let n=e,off=false;while(n){if(n.classList&&n.classList.contains('fdOff'))off=true;n=n.parentElement}
  return{disabled:e.disabled,off,pe:getComputedStyle(e).pointerEvents}}));
ok(live.every(x=>!x.disabled&&!x.off&&x.pe!=='none'),'Shape/Picture dropdowns are usable at the Captions step: '+JSON.stringify(live));
await p.evaluate(()=>fdStepApply('review'));
ok(await p.evaluate(()=>!document.getElementById('fdShape').closest('.fdOff')),'and at the Review step');
// 2. Captions tab: after a build the same change reaches the open clip + its build, in place
await p.click('#tabClip');await p.waitForTimeout(300);
if(await p.$eval('#liveOn',e=>e.checked))await p.click('#liveOn');
await p.click('#plan');await p.waitForTimeout(700);
ok((await p.$eval('#plan',e=>e.textContent))==='Up to date ✓','built');
ok(await p.isVisible('#capShape')&&await p.isEnabled('#capShape')&&await p.isEnabled('#capFit'),'Captions tab has Shape + Picture after a build');
let msg='';p.once('dialog',d=>{msg=d.message();d.accept()});
await p.evaluate(()=>{window.__now='4x5';window.__busyOnce=true;window.__SN_RETRY=100});await p.selectOption('#capShape','4x5');await p.waitForTimeout(900);
const a=await p.evaluate(()=>window.__shape.slice());
ok(a.length===1&&a[0].shape==='4x5'&&a[0].fit==='keep'&&a[0].items.length===1&&/^T1( FLOW v1)?$/.test(a[0].items[0].timeline),'reshape asks for the open clip only (engine adds its build), shape 4:5, picture kept: '+JSON.stringify(a));
ok(/in place/.test(msg)&&/captions/.test(msg),'confirm says in place + captions stay: '+msg);
const out=await p.textContent('#capShapeOut');
ok(/Changed 2 timelines incl\. 1 captioned build/.test(out),'result shown: '+out);
ok(await p.$eval('#capShape',e=>e.value)==='keep'&&await p.$eval('#fdShape',e=>e.value)==='4x5','dropdown back to Keep, Find tab shows the new shape');
// no new build / plan / apply was run by it, and the button is still Up to date
ok((await p.evaluate(()=>window.__calls.filter(c=>c==='build'||c==='apply').length))===1,'no extra build/apply: calls '+await p.evaluate(()=>window.__calls.join(',')));
ok((await p.$eval('#plan',e=>[e.textContent,e.disabled])).join()==='Up to date ✓,true','button stays Up to date');
// the label says what the clip is now, and refreshes after the change
ok((await p.textContent('#capShapeNow'))==='Now: 4:5 · Fit (bars)','label shows current shape/picture: '+await p.textContent('#capShapeNow'));
// 3. Cancel changes nothing
p.once('dialog',d=>d.dismiss());await p.selectOption('#capFit','fit');await p.waitForTimeout(300);
ok((await p.evaluate(()=>window.__shape.length))===1&&await p.$eval('#capFit',e=>e.value)==='keep','Cancel: nothing sent, dropdown back');
ok(!errs.length,errs.join('\n'));
console.log('reshape after captions ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

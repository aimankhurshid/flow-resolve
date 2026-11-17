// Empty timeline open after a clip that was at the Captions step: the step must go back to "video" so Make clips shows
// (was: the old step stayed, the button was hidden, "Open Captions" showed on a timeline with no video).
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__empty=false;
 window.flow={run:async(c,a)=>{
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T',key:'k1',cached:false,env:true};
  if(c==='tl_video')return window.__empty?{type:'tl_video',timeline:'FLOW fresh empty',file:null}:{type:'tl_video',timeline:'GW-01 Spoken v4',file:'/x/George washington.mp4',key:'m_1',analysed:true,smart:2,flow_step:'captions'};
  if(c==='episode_load'||c==='episode')return{type:'episode',key:'m_1',keys:['m_1'],file:'/x/George washington.mp4',duration:72,info:{},pack:'/x/e.txt',stats:{laughs:0,pauses:0,unsure_words:0,scene_cuts:0,speaker_turns:0},tag:'GW',made:[],smart:0,clips:[]};
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(500);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#tabFind').catch(()=>{});await p.waitForTimeout(500);
await p.evaluate(()=>fdNow(true));await p.waitForTimeout(300);
ok(await p.$eval('#fdSteps span.cur',e=>e.dataset.s)==='captions','starts at captions');
ok(!(await p.isVisible('#fdAuto'))&&await p.isVisible('#fdCapRow'),'captions: Open Captions, no Make clips');
await p.evaluate(()=>{window.__empty=true;return fdNow(true)});await p.waitForTimeout(300);
ok(await p.$eval('#fdSteps span.cur',e=>e.dataset.s)==='video','empty timeline: step video');
ok(await p.isVisible('#fdAuto'),'empty timeline: Make clips shows');
ok(!(await p.isVisible('#fdCapRow')),'empty timeline: no Open Captions');
if(errs.length){console.log(errs.join('\n'));process.exit(1)}
console.log('empty timeline step ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

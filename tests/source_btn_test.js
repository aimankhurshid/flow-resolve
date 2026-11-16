// No video on the open timeline -> "Use selected video" shows; pressing it runs tl_from_source then re-reads the timeline.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__made=false;window.__fail=true;
 window.flow={run:async(c,a)=>{window.__calls.push(c);
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'FLOW hook #18',key:'k1',cached:false,env:true};
  if(c==='tl_video')return window.__made?{type:'tl_video',timeline:'George',file:'/x/George.mp4',key:'m_1',analysed:false,smart:false,flow_step:'video'}:{type:'tl_video',timeline:'FLOW hook #18',file:null};
  if(c==='tl_from_source'){if(window.__fail)return{type:'error',msg:'Click the source video in the Media Pool first.'};window.__made=true;return{type:'tl_from_source',timeline:'George',file:'/x/George.mp4',reused:false,note:null}}
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(500);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#tabFind').catch(()=>{});await p.evaluate(()=>{const d=document.getElementById('fdMore');if(d)d.open=true});await p.waitForTimeout(400);
ok(await p.isVisible('#fdSrcGo'),'button shows when the open timeline has no video');
await p.click('#fdSrcGo');await p.waitForTimeout(400);
ok((await p.textContent('#fdNowT')).includes('Click the source video'),'engine message shown: '+await p.textContent('#fdNowT'));
await p.evaluate(()=>{window.__fail=false});
await p.click('#fdSrcGo');await p.waitForTimeout(600);
ok(await p.evaluate(()=>window.__calls.includes('tl_from_source')),'engine command called');
ok(!(await p.isVisible('#fdSrcGo')),'button hides once the timeline has a video');
ok((await p.textContent('#fdNowT')).includes('George.mp4'),'shows the video: '+await p.textContent('#fdNowT'));
if(errs.length){console.log(errs.join('\n'));process.exit(1)}
console.log('source button ok');await b.close()})();

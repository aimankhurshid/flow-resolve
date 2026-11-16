// Follow the open timeline (docs/FOLLOW_TIMELINE.md). Step 3: unapplied edits are drafts on disk per clip, so a panel
// reload never loses them; a draft from another build is never restored silently; Build/Apply clears it.
const { chromium } = require('playwright');
const store = {};                                   // the fake FlowTools disk: survives page reloads
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.exposeFunction('__get',rel=>store[rel]?JSON.parse(store[rel]):null);
await p.exposeFunction('__put',(rel,o)=>{store[rel]=JSON.stringify(o);return true});
await p.addInitScript(()=>{window.__calls=[];
 const caps=()=>[{id:0,text:'HELLO THERE',start:90000,end:90020,role:'Normal',style:'FLOW Viral White',words:[['HELLO',90000,90008],['THERE',90009,90020]]},
                 {id:1,text:'BIG NEWS',start:90020,end:90040,role:'Normal',style:'FLOW Viral White',words:[['BIG',90020,90028],['NEWS',90029,90040]]}];
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true,open_kind:'clip',open_key:'k1'};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['HELLO',90000,90008]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'planned',key:'k1',fps:25,start:90000,look:'viral',size:'medium',saved:true,built:window.__built||'T1 FLOW v1',captions:caps()};
   if(c==='apply')return{type:'applied',timeline:a.timeline,key:'k1',done:1,removed:0,rebuild:[]};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v2',key:'k1',captions:2,verified:2,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async rel=>window.__get(rel),writeJSON:async(rel,o)=>window.__put(rel,o),mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,
  prefs:async o=>o||{listView:true},tools:async()=>'/x',onEvent:()=>{}}});
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const open=async()=>{await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(800);await p.click('#tabClip');await p.waitForTimeout(200)};
const draft=()=>store['cache/k1/draft.json']?JSON.parse(store['cache/k1/draft.json']):null;

await open();
ok(await p.evaluate(()=>plan&&plan.key==='k1'),'saved plan loads');
await p.fill('#tbl tr:nth-child(1) input','HELLO YOU');await p.dispatchEvent('#tbl tr:nth-child(1) input','input');await p.waitForTimeout(1100);
ok(draft()&&draft().n>=1&&draft().captions[0].text==='HELLO YOU'&&draft().built==='T1 FLOW v1','an edit is saved as a draft on disk: '+JSON.stringify(draft()));

await open();                                    // panel reload: memory gone, disk stays
ok(await p.evaluate(()=>plan.captions[0].text)==='HELLO YOU','after a reload the unapplied edit is back');
ok(await p.evaluate(()=>pendingEdits())>=1,'and it still counts as pending');

await p.evaluate(()=>{window.__built='T1 FLOW v3'});           // rebuilt somewhere else since the draft was made
await p.addInitScript(()=>{window.__built='T1 FLOW v3'});
await open();
ok(await p.evaluate(()=>plan.captions[0].text)==='HELLO THERE','a draft from another build is not applied silently');
ok(await p.$eval('#followBar',e=>e.style.display!=='none'&&/unapplied edit/.test(e.textContent)),'he is asked: Restore or Discard');
await p.click('#drDrop');await p.waitForTimeout(200);
ok(draft()&&draft().cleared,'Discard clears the draft');

await p.fill('#tbl tr:nth-child(2) input','BIG BIG NEWS');await p.dispatchEvent('#tbl tr:nth-child(2) input','input');await p.waitForTimeout(1100);
ok(draft()&&!draft().cleared,'new edit -> new draft');
await p.click('#build');await p.waitForTimeout(1300);
ok(draft()&&draft().cleared,'a successful Rebuild clears the draft (the edits are on the timeline now): '+JSON.stringify(draft()));
ok(!errs.length,errs.join('|'));
console.log('follow ok');await b.close()})();

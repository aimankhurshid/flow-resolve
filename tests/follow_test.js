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
   const O=window.__open||{timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true};
   if(c==='status')return window.__busy?{type:'busy',cmd:'status',holder:'build pid 1'}:{type:'status',resolve:true,project:'P',timeline:O.timeline,key:O.key,base:O.base,cached:O.cached,env:true,open_kind:O.kind,open_key:O.key};
   if(c==='analyze')return{type:'analyzed',key:O.key,timeline:O.base,cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['HELLO',90000,90008]],proxy:null};
   if(c==='plan'&&a&&a.only_saved){const cs=caps();if(a.key!=='k1')cs.forEach(x=>x.text='OTHER '+x.text);
     return{type:'planned',key:a.key,fps:25,start:90000,look:'viral',size:'medium',saved:true,built:a.key==='k1'?(window.__built||'T1 FLOW v1'):'T2 FLOW v1',captions:cs}}
   if(c==='slowjob'){await new Promise(r=>setTimeout(r,1000));return{type:'ok'}}
   if(c==='build'&&window.__slow)await new Promise(r=>setTimeout(r,1500));
   if(c==='apply')return{type:'applied',timeline:a.timeline,key:'k1',done:1,removed:0,rebuild:[]};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v2',key:'k1',captions:2,verified:2,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async rel=>window.__get(rel),writeJSON:async(rel,o)=>window.__put(rel,o),mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,
  prefs:async o=>o||{listView:true,live:false},tools:async()=>'/x',onEvent:()=>{}}});
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const open=async()=>{await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(800);await p.click('#tabClip');await p.waitForTimeout(200)};
const draft=()=>store['cache/k1/draft.json']?JSON.parse(store['cache/k1/draft.json']):null;

await open();
ok(await p.evaluate(()=>plan&&plan.key==='k1'),'saved plan loads');
ok(/Rebuild T1 with my edits/.test(await p.getAttribute('#build','title')),'a freshly loaded clip names itself on the Build button (live bug: plain label until the first edit): '+(await p.getAttribute('#build','title')));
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
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(1300);
ok(draft()&&draft().cleared,'a successful Rebuild clears the draft (the edits are on the timeline now): '+JSON.stringify(draft()));
// ---- step 4: follow the open timeline (each case is a guard; see docs/FOLLOW_TIMELINE.md)
await p.evaluate(()=>{window.__built=null});
const st=async()=>{await p.evaluate(()=>status());await p.waitForTimeout(400)};
const setOpen=o=>p.evaluate(o=>{window.__open=o},o);
const K=()=>p.evaluate(()=>plan&&plan.key);
const bar=()=>p.$eval('#followBar',e=>e.style.display!=='none'?e.textContent:'');
await setOpen({timeline:'T1 FLOW v2',base:'T1',key:'k1',kind:'build',cached:true});await p.evaluate(()=>{window.__calls=[]});await st();
ok(!(await p.evaluate(()=>window.__calls.includes('analyze'))),'same clip: no re-analyze');
ok(await K()==='k1'&&!(await bar()),'opening this clip\'s FLOW build: stays, no question');
await setOpen({timeline:'T2',base:'T2',key:'k2',kind:'clip',cached:true});await st();await p.waitForTimeout(400);
ok(await K()==='k2'&&(await p.evaluate(()=>plan.captions[0].text)).startsWith('OTHER'),'other clip, nothing pending: switches and loads its plan');
await p.fill('#tbl tr:nth-child(1) input','EDITED ON T2');await p.dispatchEvent('#tbl tr:nth-child(1) input','input');await p.waitForTimeout(300);
await setOpen({timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true});await st();
ok(await K()==='k2'&&/unapplied edit/.test(await bar()),'pending edits: asks, never switches by itself');
await p.click('#flStay');await st();
ok(await K()==='k2'&&!(await bar()),'Stay: stays, and is not asked again for the same timeline');
await setOpen({timeline:'T2',base:'T2',key:'k2',kind:'clip',cached:true});await st();
await setOpen({timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true});await st();
ok(/unapplied edit/.test(await bar()),'after going back and away again it asks again');
await p.click('#flSwitch');await p.waitForTimeout(900);
ok(await K()==='k1','Switch: switches');
ok(JSON.parse(store['cache/k2/draft.json']||'{}').captions?.[0]?.text==='EDITED ON T2','the edits on the clip left behind are saved as its draft');
await setOpen({timeline:'T2',base:'T2',key:'k2',kind:'clip',cached:true});await st();await p.waitForTimeout(600);
ok(await K()==='k2'&&await p.evaluate(()=>plan.captions[0].text)==='EDITED ON T2','coming back brings the draft edits back');
for(const [kind,tl] of [['hook_lib','FLOW hook 6 - x'],['orphan','Gone FLOW v2'],['none',null]]){
  await setOpen({timeline:tl,base:tl,key:null,kind,cached:false});await st();
  ok(await K()==='k2'&&(await bar()).includes('stays'),kind+': never followed, says so: '+(await bar()))}
await p.evaluate(()=>{window.__busy=true});await setOpen({timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true});await st();
ok(await K()==='k2','a busy reply changes nothing');await p.evaluate(()=>{window.__busy=false});
await setOpen({timeline:'T3',base:'T3',key:'k3',kind:'clip',cached:false});
await st();ok(/unapplied edit/.test(await bar()),'pending draft on T2: asks first');
await p.evaluate(()=>{window.__calls=[]});await p.click('#flSwitch');await p.waitForTimeout(400);
ok(!(await p.evaluate(()=>window.__calls.includes('analyze')))&&/isn.t analysed/.test(await bar()),'a clip with no transcript: offers Analyze, never starts it by itself (pending draft first: '+(await bar())+')');
await p.click('#flNo');
// a job running: no switch until it's done
await p.evaluate(()=>{window.__slow=true});await setOpen({timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true});
p.once('dialog',d=>d.accept());const r=await p.evaluate(async()=>{const sp=runJob('status',{});const b=build();const out=follow(await sp);const k=plan&&plan.key;await b;return out+' '+k});
ok(r==='wait k2','a status that arrives during a job never switches: '+r+' key='+(await K()));
await p.waitForTimeout(900);ok(await K()==='k1','after the job, it looks again and follows (live bug: stuck on "waiting: a job is running")');
// ---- step 5: the Build button names the clip; a build for a clip that isn't open asks first
await p.evaluate(()=>{window.__slow=false});
await setOpen({timeline:'T2',base:'T2',key:'k2',kind:'clip',cached:true});await st();await p.waitForTimeout(500);
ok(/Rebuild T2 with my edits/.test(await p.getAttribute('#build','title')),'Build label names the clip: '+(await p.getAttribute('#build','title')));
await setOpen({timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true});await p.evaluate(()=>{followStay='k1'});await st();
let asked='';p.once('dialog',d=>{asked=d.message();d.dismiss()});await p.evaluate(()=>{window.__calls=[]});
await p.evaluate(()=>build());await p.waitForTimeout(300);
ok(/T1 open/.test(asked)&&!(await p.evaluate(()=>window.__calls.includes('build'))),'other clip open: asks, Cancel builds nothing: '+asked);
asked='';p.once('dialog',d=>{asked=d.message();d.accept()});await p.evaluate(()=>build());await p.waitForTimeout(500);
ok(asked&&await p.evaluate(()=>window.__calls.includes('build')),'OK builds anyway');
await setOpen({timeline:'T2 FLOW v1',base:'T2',key:'k2',kind:'build',cached:true});await st();
asked='';p.once('dialog',d=>{asked='x';d.dismiss()});await p.evaluate(()=>{window.__calls=[]});await p.evaluate(()=>build());await p.waitForTimeout(400);
ok(!asked&&await p.evaluate(()=>window.__calls.includes('build')),'its own FLOW build open: no question');
// ---- step 6: window focus re-checks the open timeline, throttled, never during a job
await p.evaluate(()=>{focusAt=0;window.__calls=[]});
await setOpen({timeline:'T1',base:'T1',key:'k1',kind:'clip',cached:true});
await p.evaluate(()=>window.dispatchEvent(new Event('focus')));await p.waitForTimeout(700);await p.evaluate(()=>window.dispatchEvent(new Event('focus')));await p.waitForTimeout(500);
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='status').length)===1,'focus: one status, two quick focuses still one: '+(await p.evaluate(()=>window.__calls.join())));
ok(await K()==='k1','focus followed the open timeline');
await p.evaluate(async()=>{focusAt=0;window.__calls=[];window.__slow=true;p0=build();window.dispatchEvent(new Event('focus'));await p0;window.__slow=false});
await p.waitForTimeout(500);ok(await p.evaluate(()=>window.__calls.filter(c=>c==='status').length)===1,'focus during a job: no status poll: '+(await p.evaluate(()=>window.__calls.join())));
// ---- Keep in one place: sends the build he is on (or the clip) to the engine's keep
await p.evaluate(()=>{window.__calls=[];window.__keepArg=null;const r0=flow.run;flow.run=async(c,a)=>{if(c==='keep'){window.__calls.push(c);window.__keepArg=a;return{type:'kept',kept:['Current edit - T2','Current edit - T2 FLOW v1'],failed:[],bin:'FLOW clips / Keep',renamed:{'T1':'Current edit - T1','T1 FLOW v1':'Current edit - T1 FLOW v1'},old_key:'k2',new_key:'k2b'}}return r0(c,a)}});
ok(!(await p.$eval('#keepBtn',e=>e.disabled)),'Keep button is on once a clip is loaded');
const onTl=await p.evaluate(()=>plan.built||analysis.timeline);await p.click('#keepBtn');await p.waitForTimeout(300);
ok((await p.evaluate(()=>window.__keepArg&&window.__keepArg.timeline))===onTl,'Keep sends the timeline he is on: '+(await p.evaluate(()=>JSON.stringify(window.__keepArg))));
ok(/Moved to FLOW clips \/ Keep/.test(await p.textContent('#log')),'log says where it went');
ok(await p.evaluate(()=>plan.key==='k2b'&&analysis.key==='k2b'&&analysis.timeline==='Current edit - T1'&&plan.built==='Current edit - T1 FLOW v1'),'renamed: panel moves to the new key and name: '+(await p.evaluate(()=>[plan.key,analysis.key,analysis.timeline,plan.built].join('|'))));
ok(/Rebuild Current edit - T1/.test(await p.getAttribute('#build','title')),'Build label shows the new name: '+(await p.getAttribute('#build','title')));
// live bug: a status during a job that doesn't call status itself left the panel on "waiting" for good
await setOpen({timeline:'T2',base:'T2',key:'k2',kind:'clip',cached:true});
const w=await p.evaluate(async()=>{followStay=null;const sp=runJob('status',{});runJob('slowjob',{});return follow(await sp)});
await p.waitForTimeout(1800);
ok(w==='wait'&&await K()==='k2','after any job it looks again by itself and follows: '+w+' '+(await K()));
ok(!errs.length,errs.join('|'));
console.log('follow ok');await b.close()})();

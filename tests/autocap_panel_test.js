// Auto captions on Keep (2026-11-17, Aiman): two Keeps in the Find tab build their captions ONE AT A TIME in Keep order,
// the panel shows "Building 1 of 2", a failed first build is reported and the second still runs, a clip already built
// is not built again, the switch turns it off (prefs.autoCap), a queue left on disk goes on at panel start, and the
// Captions tab's blue button won't build a clip the Keep queue is building.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();
const errs=[];
async function page(init){const p=await b.newPage({viewport:{width:1180,height:1300}});p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
 await p.addInitScript(init);await p.addInitScript(()=>{window.__AC_WAIT=300;window.__calls=[];window.__inflight=0;window.__maxin=0;window.__cb=[];window.__prefs={};
  const Q=window.__Q=window.__Q||[];let batch=[];
  window.flow={run:async(c,a)=>{window.__calls.push([c,a]);window.__inflight++;window.__maxin=Math.max(window.__maxin,window.__inflight);
   try{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'A',key:'kA',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'kA',timeline:'A',cached:true,fps:25,start:0,end:100,cuts:[],words:[['hi',0,10]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return window.__saved?{type:'planned',key:a.key,fps:25,start:0,look:'viral',size:'medium',hook:null,pill:null,built:'A v1',
     captions:[{text:'HI',start:0,end:10,role:'Normal',style:'FLOW Viral White',words:[]}]}:{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:0,look:'viral',size:'medium',hook:null,pill:null,captions:[{text:'HI',start:0,end:10,role:'Normal',style:'FLOW Viral White',words:[]}]};
   if(c==='pvsource')return{type:'pvsource',none:true,key:a.key};
   if(c==='textscan')return{type:'textscan',key:'kA',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'A v1',key:'kA',captions:1,verified:1,hook_layers:0,problems:[]};
   if(c==='clip_review'){const it=a.items[0];if(it.status!=='keep')return{type:'reviewed',moved:[it.timeline],failed:[],autocap:{queued:[],skipped:[],left:Q.length}};
     if(it.timeline==='C')return{type:'reviewed',moved:['C'],failed:[],autocap:{queued:[],skipped:[{timeline:'C',why:'already has a captioned timeline (C v1)'}],left:Q.length}};
     if(!Q.length&&!window.__running)batch=[];Q.push(it.timeline);batch.push(it.timeline);return{type:'reviewed',moved:[it.timeline],failed:[],autocap:{queued:[it.timeline],skipped:[],left:Q.length}}}
   if(c==='autocap_next'){if(!Q.length)return{type:'autocap',idle:true,left:0};const tl=Q[0];window.__running=true;
     const n=batch.indexOf(tl)+1,of=batch.length;window.__cb.forEach(f=>f({type:'autocap_state',timeline:tl,key:'k'+tl,n,of}));
     await new Promise(r=>setTimeout(r,400));Q.shift();window.__running=false;window.__built=(window.__built||[]).concat(tl);
     if(tl==='A')return{type:'autocap',timeline:'A',key:'kA',state:'failed',msg:'build: Resolve stopped responding',built:null,n,of,left:Q.length};
     return{type:'autocap',timeline:tl,key:'k'+tl,state:'done',msg:'5/5 captions',built:tl+' v1',n,of,left:Q.length}}
   return{type:'error',msg:'x '+c}}finally{window.__inflight--}},
  readJSON:async f=>f==='autocap.json'?{items:Q.map(t=>({timeline:t,key:'k'+t,state:'queued'}))}:null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,
  prefs:async o=>{if(o)window.__prefs=JSON.parse(JSON.stringify(o));return o||window.__startPrefs||{}},tools:async()=>'/x',onEvent:cb=>window.__cb.push(cb)}});
 await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);return p}
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};

// 1. two Keeps in a row: one build at a time, Keep order, 1 of 2 fails, 2 of 2 still runs
let p=await page(()=>{});
await p.evaluate(()=>{fd.ep={key:'e1',keys:['e1'],files:[]};fd.made=[{timeline:'A',id:1,dur:27,status:'review',key:'e1'},{timeline:'B',id:2,dur:56,status:'review',key:'e1'},{timeline:'C',id:3,dur:31,status:'review',key:'e1'}];fdRev()});
await p.click('#fdRev .rev:nth-child(1) .k');await p.waitForTimeout(80);await p.click('#fdRev .rev:nth-child(2) .k');
await p.waitForTimeout(500);
const mid=await p.$eval('#acOut',e=>e.textContent);
ok(/Building captions 1 of 2: A/.test(mid),'progress shows "Building captions 1 of 2: A", got: '+mid);
await p.waitForTimeout(1400);
const calls=await p.evaluate(()=>window.__calls.map(c=>c[0]));
ok(calls.filter(c=>c==='autocap_next').length===2,'two builds, then stop (no idle spin): '+calls.join(','));
ok((await p.evaluate(()=>window.__built)).join(',')==='A,B','built in Keep order A then B');
ok(await p.evaluate(()=>window.__maxin)===1,'never two engine jobs at once');
const log=await p.$eval('#log',e=>e.textContent);
ok(/Captions 1 of 2 FAILED for A: build: Resolve stopped responding/.test(log),'failed first build reported:\n'+log);
ok(/Captions 2 of 2 built: B v1/.test(log),'second still built after the failure');
ok(/Auto captions done: 1 built, 1 failed/.test(await p.$eval('#acOut',e=>e.textContent)),'summary line');
// 2. a clip that already has a build: reported, no autocap run
await p.click('#fdRev .rev:nth-child(3) .k');await p.waitForTimeout(400);
ok((await p.evaluate(()=>window.__calls.filter(c=>c[0]==='autocap_next').length))===2,'built clip: no new autocap run');
ok(/Captions for C: not built, already has a captioned timeline/.test(await p.$eval('#log',e=>e.textContent)),'built clip says why');
// 3. the switch saves prefs.autoCap
await p.click('#acOn');await p.waitForTimeout(100);
ok((await p.evaluate(()=>window.__prefs.autoCap))===false,'switch off saved in prefs');
await p.close();

// 4. a queue left on disk goes on at panel start
p=await page(()=>{window.__Q=['B']});await p.waitForTimeout(1200);
ok((await p.evaluate(()=>window.__built||[])).join(',')==='B','queue on disk resumed at start');
await p.close();

// 5. blue button: no second build for a clip the queue is building; the open clip refreshes to Up to date after
p=await page(()=>{window.__Q=['A'];window.__startPrefs={autoCap:true}});
await p.evaluate(()=>{window.__Q.length=0;window.__Q.push('A')});
await p.click('#tabClip');await p.waitForTimeout(300);
await p.evaluate(async()=>{analysis={key:'kA',timeline:'A'};plan=null;built=null;window.__Q.splice(0,9,'A');await planAndBuild()});
ok((await p.evaluate(()=>window.__calls.filter(c=>c[0]==='build').length))===0,'queued clip: blue button does not build it');
ok(/being built by Keep/.test(await p.$eval('#log',e=>e.textContent)),'says Keep is building it');
await p.evaluate(()=>{window.__Q.splice(0,9,'B');window.__saved=true});
await p.evaluate(()=>acRun());await p.waitForTimeout(900);
await p.evaluate(()=>{window.__Q.splice(0,9);analysis={key:'kB',timeline:'B'};plan=null});
await p.evaluate(()=>{window.__Q.push('B')});await p.evaluate(()=>acRun());await p.waitForTimeout(900);
const t=await p.$eval('#plan',e=>e.textContent);
ok(t==='Up to date ✓','open clip built by the queue: button reads Up to date, got '+t);
ok(!errs.length,errs.join('\n'));
console.log('autocap panel ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

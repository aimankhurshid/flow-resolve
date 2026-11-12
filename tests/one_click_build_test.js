// "Build captioned timeline" makes the captions AND builds in one click; style dropdowns show FLOW's own styles.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'){window.__plan=a;return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',
     captions:[{text:'100K DOLLARS',start:90000,end:90020,role:'Number',style:'FLOW Viral Red',words:[]},{text:'OKAY',start:90030,end:90050,role:'Normal',style:'FLOW Viral White',words:[]}]}}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='build'){window.__built=a;return{type:'built',timeline:'T1 FLOW v1',captions:2,verified:2,hook_layers:0,problems:[]}}
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
ok((await p.textContent('#plan')).includes('Build captioned timeline'),'button label');
await p.click('#plan');await p.waitForTimeout(500);
const calls=await p.evaluate(()=>window.__calls.join(' '));
ok(/plan.*build/.test(calls),'one click must run plan then build: '+calls);
ok(await p.evaluate(()=>window.__plan.look)==='viral','viral look is the default');
const sel=await p.$$eval('#tbl select',s=>s.map(x=>x.value));
ok(sel[0]==='FLOW Viral Red'&&sel[1]==='FLOW Viral White','dropdowns must show the planned FLOW styles, got '+sel);
// edit a line and rebuild
await p.fill('#tbl tr:nth-child(2) input','OKAY THEN');await p.click('#build');await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__built.captions[1].text)==='OKAY THEN','rebuild uses the edited text');
ok(!errs.length,errs.join('|'));
// live preview: loaded after the plan, dot cycles colour, edits are marked as changed
ok((await p.evaluate(()=>window.__calls.join(' '))).includes('pvsource'),'live preview video requested');
ok(await p.evaluate(()=>window.__built===undefined)===false,'built');
await p.click('#tbl tr:nth-child(2) .dot');
ok(await p.evaluate(()=>window.__plan&&1),'plan kept');
ok(await p.$eval('#tbl tr:nth-child(2) select',e=>e.value)==='FLOW Viral Yellow','tap cycles white to yellow');
ok(await p.$eval('#chgInfo',e=>/changed/.test(e.textContent)),'change counter shown');
ok(await p.$eval('#tbl tr:nth-child(2)',e=>e.classList.contains('chg')),'changed row marked');
ok(await p.$eval('#lpStage',e=>e.offsetHeight>100),'preview stage visible');
ok(await p.$eval('#exGo',e=>e.closest('.card').style.display==='none'),'export card hidden');
console.log('one-click build ok');await b.close()})();

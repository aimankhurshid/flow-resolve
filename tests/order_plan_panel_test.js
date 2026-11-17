// Aiman 2026-11-18: a new Story order lost his caption edits + hooks. The panel sends which segments are teaser copies,
// and after the reorder it shows the plan the engine carried over (plan only_saved on the NEW key), ready for Build.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__a={};window.__c=[];
 window.flow={run:async(c,a)=>{window.__a[c]=a;window.__c.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='reorder')return{type:'reordered',timeline:'T1 ORDB v1',key:'k2',got_s:20,words:3,pieces:2,hooks:1};
   if(c==='analyze')return{type:'analyzed',key:'k2',timeline:'T1 ORDB v1',fps:30,start:0,end:900,words:[['George',3,4],['yo',30,35]],cuts:[],cached:true};
   if(c==='plan'&&a.key==='k2'&&a.only_saved)return{type:'planned',saved:true,key:'k2',fps:30,start:0,look:'pack',
     captions:[{id:0,text:'George',start:1,end:5,words:[['George',3,4]],style:'Glow Pop Up'},{id:1,text:'yo',start:29,end:36,words:[['yo',30,35]],style:'FLOW Viral Red',color:'red'}],
     hooks:[{preset:10,words:[['George',3,4]],range:[3,6]}]};
   if(c==='hook_remove')return{type:'hook_removed',hooks:[],captions:null};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(600);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.evaluate(async()=>{analysis={key:'k1',timeline:'T1',fps:30,start:0,end:900,words:[['a',0,5]],cuts:[]};window.ensureAnalysis=async()=>true;
  story={mode:'B',modes:{B:{id:'B',name:'Teaser',eligible:true,segments:[{a:10,b:20,dup:true},{a:0,b:9},{a:10,b:20}]}}};await buildOrder()});
const r=await p.evaluate(()=>window.__a.reorder);
ok(r&&JSON.stringify(r.dups)==='[true,false,false]','dup flags sent: '+JSON.stringify(r));
const st=await p.evaluate(()=>({key:plan&&plan.key,n:plan&&plan.captions.length,style:plan&&plan.captions[1].style,hooks:plan&&plan.hooks.length,log:$('log').textContent}));
ok(st.key==='k2'&&st.n===2&&st.style==='FLOW Viral Red','carried plan shown on the new order: '+JSON.stringify(st));
ok(st.hooks===1,'hook kept for Build to put back');
ok(/with your caption edits \(1 hook go/.test(st.log)&&/Build captioned timeline/.test(st.log),'log says edits kept + press Build: '+st.log.slice(-300));
const strip=await p.evaluate(()=>{wsBuild();return{words:[...document.querySelectorAll('#wsStrip .w')].map(e=>e.textContent),tag:$('wsHookList').textContent}});
ok(JSON.stringify(strip.words)==='["George","yo"]','unplaced hook words not doubled on the word strip: '+JSON.stringify(strip.words));
ok(/Hook #10: George \(on Build\)✕ Drop/.test(strip.tag),'tag says it goes on at Build: '+strip.tag);
await p.evaluate(()=>document.querySelector('#wsHookList button').click());
await p.waitForTimeout(100);ok(await p.evaluate(()=>plan.hooks.length)===0,'✕ Drop leaves the carried hook off');
const dr=await p.evaluate(()=>window.__a.hook_remove);
ok(dr&&dr.key==='k2'&&dr.words&&dr.words[0][0]==='George'&&!dr.timeline,'✕ Drop saved by the engine (survives reload): '+JSON.stringify(dr));
ok(!errs.length,errs.join('|'));
console.log('order plan panel ok');await b.close()})();

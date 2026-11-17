// Story card "Use as Hook text": finds the hook text's words in the clip, selects them on the word strip and opens Hook ↑
// (effect_suggest -> Apply hook = hook_apply), so the hook lands like picking the words by hand. Before: it filled old hidden
// prefs no build read. Not built = "Build first"; words not said word for word = says so.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1500}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__sug=[];window.__apply=[];
 window.flow={run:async(c,a)=>{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:30,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:30,start:90000,look:'viral',pill:null,hook:null,size:'medium',captions:[
     {text:'WHO THIS IS, BRO?',start:90000,end:90040,role:'Normal',style:'FLOW Viral White',words:[['who',90000,90008],['this',90008,90014],['is,',90014,90022],['bro?',90024,90036]]},
     {text:'GOD BLESS.',start:90040,end:90070,role:'Normal',style:'FLOW Viral White',words:[['God',90042,90050],['bless.',90050,90066]]},
     {text:'MIKE MALAK',start:90200,end:90230,role:'Normal',style:'FLOW Viral White',words:[['Mike',90200,90210],['Malak',90212,90228]]},
     {text:'GOD BLESS.',start:90300,end:90330,role:'Normal',style:'FLOW Viral White',words:[['God',90302,90310],['bless.',90310,90326]]}]};
   if(c==='effect_suggest'){window.__sug.push(a.words.map(w=>w[0]+'@'+w[1]).join(' '));return{type:'effect_suggest',n:a.words.length,range:[a.words[0][1],a.words[a.words.length-1][2]+10],
     captions:[{name:'Glow Pop Up',text:'x',fit:90,reason:'ok',best:true,why_best:'fits'}],hooks:[{id:10,family:'X',layers:2,texts:['a','b'],plen:40,secs:1.3,hidden:0,fit:90,score:.9}]}}
   if(c==='hook_apply'){window.__apply.push(a);return{type:'hook_applied',timeline:a.timeline||'?',lines:[1,2],removed:1,hooks:[]}}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:30,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 v1',key:a.key,captions:4,verified:4,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const log=()=>p.textContent('#log');
const use=async(text,opt)=>{await p.evaluate(([t,o])=>{$('log').textContent='';story=o?{options:[o]}:null;selOpt=o?o.id:null;$('sHookText').value=t;$('sUse').click()},[text,opt]);await p.waitForTimeout(250)};
ok(await p.evaluate(()=>!document.getElementById('hookBox')&&typeof fillHookLines==='undefined'&&typeof fitHookMode==='undefined'),'old hidden Neo hook prefs path is gone');
// 1. not built yet
await use('God bless.');
ok(/Build first/i.test(await log()),'not built: says Build first: '+await log());
ok(!(await p.evaluate(()=>window.__sug.length)),'not built: no suggestions asked');
await p.click('#plan');await p.waitForTimeout(800);
ok(await p.evaluate(()=>isBuilt()),'built');
// 2. typed text, matched word for word (case + punctuation ignored), first place it is said
await use('god bless');
{const s=await p.evaluate(()=>window.__sug.pop());ok(s==='GOD@90042 BLESS.@90050','typed text selects its words and opens Hook ↑: '+s+' / '+await log())}
ok(await p.$$eval('#wsStrip .w.sel',s=>s.map(x=>x.textContent).join(' '))==='GOD BLESS.','the words are selected on the word strip');
ok(await p.$eval('#wsHooks',e=>e.style.display!=='none'),'the Hook ↑ cards are open');
// 3. Story option: its start/end decide which place (the second "God bless.")
await p.mouse.click(5,5);
await use('God bless.',{id:7,text:'God bless.',start:90302,end:90326});
ok(await p.evaluate(()=>window.__sug.pop())==='GOD@90302 BLESS.@90310','Story option picks the words at its own time');
// 4. Apply hook from the opened cards = hook_apply on the build, same as by hand
await p.click('#wsHooks .effect[data-kind="hook"]');await p.click('#wsEffectApply');await p.waitForTimeout(300);
const ap=await p.evaluate(()=>window.__apply.pop());
ok(ap&&ap.preset===10&&ap.timeline==='T1 v1'&&ap.words.map(w=>w[1]).join(',')==='90302,90310','Apply hook places it on the build: '+JSON.stringify(ap));
// 5. not said word for word
await use('nobody said this');
ok(/not found word for word/i.test(await log()),'missing words: says so: '+await log());
ok(!(await p.evaluate(()=>window.__sug.length)),'missing words: no suggestions asked');
ok(!errs.length,errs.join('|'));
console.log('use as hook text ok');await b.close()})();

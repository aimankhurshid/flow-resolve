// Hook ↑ adds the one word that finishes the sentence (coloured + said), and "Don't add" takes it back.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1500}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__sug=[];
 window.flow={run:async(c,a)=>{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:30,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:30,start:90000,look:'viral',pill:null,hook:null,size:'medium',captions:[
     {text:'WHO THIS IS, BRO?',start:90000,end:90040,role:'Normal',style:'FLOW Viral White',words:[['who',90000,90008],['this',90008,90014],['is,',90014,90022],['bro?',90024,90036]]},
     {text:'GOD BLESS.',start:90040,end:90070,role:'Normal',style:'FLOW Viral White',words:[['God',90042,90050],['bless.',90050,90066]]},
     {text:'MIKE MALAK',start:90200,end:90230,role:'Normal',style:'FLOW Viral White',words:[['Mike',90200,90210],['Malak',90212,90228]]}]};
   if(c==='hook_suggest'){window.__sug.push(a.words.map(w=>w[0]).join(' '));return{type:'hook_suggest',n:a.words.length,options:[{id:10,family:'X',layers:2,texts:['a','b'],plen:40,secs:1.3,hidden:0,fit:90,score:.9}]}}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:30,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 FLOW v1',key:a.key,captions:3,verified:3,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#plan');await p.waitForTimeout(600);
const center=i=>p.$eval('#wsStrip .w[data-i="'+i+'"]',e=>{const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}});
const drag=async(i,j)=>{const a=await center(i),c=await center(j);await p.mouse.move(a.x,a.y);await p.mouse.down();await p.mouse.move(c.x,c.y,{steps:4});await p.mouse.up();await p.waitForTimeout(100)};
await drag(0,2);   // who this is,
await p.click('#wsHk');await p.waitForSelector('#wsHooks .hkc');
const s1=await p.evaluate(()=>window.__sug.slice(-1)[0]);const toks=await p.$$eval('#wsStrip .w',s=>s.map(x=>x.textContent));ok(s1==='WHO THIS IS, BRO?','the next word finishing the sentence is added: '+s1+' / strip '+toks.join('|'));await p.evaluate(()=>window.__sug.pop());
ok(await p.$$eval('#wsStrip .w.auto',s=>s.map(x=>x.textContent).join(' ')).then(t=>t.includes('BRO?')),'the added word is coloured');
ok((await p.textContent('#wsHooks')).includes('added by FLOW'),'the picker says FLOW added it');
await p.click('#hkNoAuto');await p.waitForSelector('#wsHooks .hkc');
ok(await p.evaluate(()=>window.__sug.pop())==='WHO THIS IS,','Don\'t add uses only his words');
ok(await p.$$eval('#wsStrip .w.auto',s=>s.length)===0,'no coloured word after Don\'t add');
// a word far from the next one is never added
await p.mouse.click(5,5);await drag(5,5);await p.click('#wsHk');await p.waitForSelector('#wsHooks .hkc');
ok(await p.evaluate(()=>window.__sug.pop())==='GOD BLESS.','one word: MIKE is 4 s later so the word before is added instead');
ok(!errs.length,errs.join('|'));
console.log('hook auto word ok');await b.close()})();

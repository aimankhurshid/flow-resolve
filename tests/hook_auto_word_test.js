// Suggestions keep the exact pick; an adjacent word is included only after an explicit click.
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
   if(c==='effect_suggest'){window.__sug.push(a.words.map(w=>w[0]).join(' '));return{type:'effect_suggest',n:a.words.length,captions:[{name:'Glow Pop Up',text:a.words.map(w=>w[0]).join(' '),fit:90,reason:'Fits the spoken time',best:true,why_best:'Best fit for 2 words said in 0.4 s (90%)'},{name:'Minimal Fade',text:a.words.map(w=>w[0]).join(' '),fit:70,reason:'needs 0.9 s'}],hooks:[{id:10,family:'X',layers:2,texts:['a','b'],plen:40,secs:1.3,hidden:0,fit:90,score:.9}]}}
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
const s1=await p.evaluate(()=>window.__sug.pop());ok(s1==='WHO THIS IS,','initial pick is exact: '+s1);
ok((await p.locator('#wsStrip .w.auto').count())===0,'no word was added silently');
await p.click('#hkAddWord');await p.waitForSelector('#hkNoAuto');
ok(await p.evaluate(()=>window.__sug.pop())==='WHO THIS IS, BRO?','explicit include adds the sentence-ending word');
ok(await p.$$eval('#wsStrip .w.auto',s=>s.map(x=>x.textContent).join(' ')).then(t=>t.includes('BRO?')),'included word is marked');
await p.click('#hkNoAuto');await p.waitForSelector('#wsHooks .hkc');
ok(await p.evaluate(()=>window.__sug.pop())==='WHO THIS IS,','Don\'t add uses only his words');
ok(await p.$$eval('#wsStrip .w.auto',s=>s.length)===0,'no coloured word after Don\'t add');
// One and two words stay exact until Include is clicked.
await p.mouse.click(5,5);await drag(5,5);await p.click('#wsHk');await p.waitForSelector('#wsHooks .hkc');
const one=await p.evaluate(()=>window.__sug.pop());ok(one==='BLESS.','one word remains exact: '+one);
await p.mouse.click(5,5);await drag(4,5);await p.click('#wsHk');await p.waitForSelector('#wsHooks .hkc');
const two=await p.evaluate(()=>window.__sug.pop());ok(two==='GOD BLESS.','two words remain exact: '+two);
ok((await p.textContent('#wsHooks .effect.best[data-kind="caption"]')).includes('★ Best fit'),'the best caption card is marked');
ok((await p.textContent('#wsHooks .hint')).includes('Best fit for 2 words'),'the hint says which one fits best and why');
ok((await p.textContent('#wsEffectPreview')).includes('Use caption style')&&await p.$eval('#wsHooks .effect.best[data-kind="caption"]',e=>e.classList.contains('on')),
  'the best card is preselected with its preview, so Apply or 1 uses it');
await p.mouse.click(5,5);await drag(3,4);await p.evaluate(()=>window.__sug.length=0);await p.click('#wsOwn');await p.waitForTimeout(300);
// Aiman 2026-11-18: + One caption opens the suggestions for the new caption by itself (before: press H yourself)
ok((await p.evaluate(()=>window.__sug.slice()))[0]==='BRO? GOD','+ One caption asks for suggestions on exactly the new caption: '+JSON.stringify(await p.evaluate(()=>window.__sug)));
ok(await p.$eval('#wsHooks',e=>e.style.display!=='none'&&!!e.querySelector('.effect')),'the suggestion cards are open');
const group=await p.evaluate(()=>plan.captions.find(c=>c.grouped));
ok(group&&group.text==='BRO? GOD'&&group.words.length===2,'cross-caption selection became one caption: '+JSON.stringify(group));
ok(await p.evaluate(()=>plan.captions.every((c,i)=>c.end>c.start&&(!i||c.start>=plan.captions[i-1].end))),
  'grouping keeps ordered captions without overlaps');
ok((await p.textContent('#wsGroupState')).includes('Pending Apply'),'group shows pending state');
ok(await p.evaluate(()=>plan.captions.filter(c=>c.edited&&c.words&&c.words.length).every(c=>c.w0===c.words[0][1])),
  'every piece starts at its own first word (w0), not its parent caption\'s: '+JSON.stringify(await p.evaluate(()=>plan.captions.map(c=>[c.text,c.w0]))));
ok(await p.evaluate(()=>{const g=$('wsGroupState'),st=$('wsStrip');return !!(g.compareDocumentPosition(st)&Node.DOCUMENT_POSITION_FOLLOWING)}),
  'Pending/Restore line sits above the word strip (the floating word bar covered it below)');
ok(await p.evaluate(()=>window.__sug.length===1),'old cards for the separate captions are replaced by one fresh ask for the new caption');
await p.click('#wsHk');await p.waitForSelector('#wsHooks .effect[data-kind="caption"]');
await p.click('#wsHooks .effect[data-kind="caption"]');
ok((await p.textContent('#wsEffectPreview')).includes('BRO? GOD'),'preview uses the selected words');
await p.click('#wsEffectApply');
ok(await p.evaluate(()=>plan.captions.some(c=>c.grouped&&c.style==='Glow Pop Up')),'suggested caption style is pending on the grouped caption');
await p.evaluate(()=>{plan=JSON.parse(JSON.stringify(plan));renderPlan(true)});
await p.click('#wsUngroup');
ok((await p.evaluate(()=>plan.captions.map(c=>c.text).join('|')))==='WHO THIS IS, BRO?|GOD BLESS.|MIKE MALAK',
  'Restore original captions reverses the group and its suggested style');
// keys: M merges, H suggests (cards numbered), 1 applies the first card; typing in a field never triggers them
await p.mouse.click(5,5);await drag(3,4);await p.keyboard.press('m');
ok(await p.evaluate(()=>plan.captions.some(c=>c.grouped&&c.text==='BRO? GOD')),'M makes the picked words one caption');
await p.keyboard.press('h');await p.waitForSelector('#wsHooks .effect');
ok((await p.$$eval('#wsHooks .effect kbd',k=>k.map(x=>x.textContent))).join(',')==='1,2,3','first cards show their number key');
await p.keyboard.press('1');
ok(await p.evaluate(()=>plan.captions.some(c=>c.grouped&&c.style==='Glow Pop Up')),'1 applies the first suggestion');
await p.click('#wsUndo');ok(!/pending/i.test(await p.textContent('#wsHint')),'Undo clears the Style pending hint');await p.click('#wsUndo');await p.mouse.click(5,5);await drag(3,4);await p.keyboard.press('m');await p.keyboard.press('h');await p.waitForSelector('#wsHooks .effect');await p.keyboard.press('1');
const before=await p.evaluate(()=>JSON.stringify(plan.captions));
await p.evaluate(()=>{const i=document.createElement('input');i.id='__t';document.body.appendChild(i);i.focus()});
await p.keyboard.press('m');await p.keyboard.press('1');
ok(await p.evaluate(()=>JSON.stringify(plan.captions))===before,'keys do nothing while typing in a field');
ok(!errs.length,errs.join('|'));
console.log('hook auto word ok');await b.close()})();

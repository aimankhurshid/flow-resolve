// Word editor under the preview: select words (drag / shift-click), a bar styles them, the plan gets non-overlapping pieces.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1500}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan'){return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',
     captions:[{text:'HEY MIKE HOW ARE YOU',start:90000,end:90060,role:'Normal',style:'FLOW Viral White',words:[['HEY',90002,90010],['MIKE',90012,90022],['HOW',90024,90032],['ARE',90034,90042],['YOU',90044,90058]]},
               {text:'100K DOLLARS',start:90070,end:90100,role:'Number',style:'FLOW Viral Red',words:[['100K',90072,90084],['DOLLARS',90086,90098]]}]}}
   if(c==='hook_apply'){window.__ha=a;if(window.__haDelay)await new Promise(r=>setTimeout(r,500));return{type:'hook_applied',timeline:a.timeline,preset:a.preset,removed:2,lines:[{},{},{}],range:[90002,90034],
     hooks:[{id:'FLOW hook 13 - HEY MIKE HOW',timeline:a.timeline,preset:13,words:a.words,range:[90002,90034],lines:[],off:[90000],texts:[],caps:[]}]}}
   if(c==='hook_remove'){window.__hr=a;return{type:'hook_removed',timeline:a.timeline,id:a.id,clips:3,restored:1,hooks:[],
     captions:[{text:'HEY MIKE HOW ARE YOU',start:90000,end:90060,role:'Normal',style:'FLOW Viral White',words:[['HEY',90002,90010],['MIKE',90012,90022],['HOW',90024,90032],['ARE',90034,90042],['YOU',90044,90058]]},
               {text:'100K DOLLARS',start:90070,end:90100,role:'Number',style:'FLOW Viral Red',words:[['100K',90072,90084],['DOLLARS',90086,90098]]}]}}
   if(c==='effect_suggest')return{type:'effect_suggest',n:a.words.length,range:[a.words[0][1],90034],captions:[],where:{at0:true,why:['first second','best line']},hooks:[{id:13,family:'Inverted',layers:3,texts:['HEY','MIKE','HOW'],plen:53,secs:1.8,hidden:0.7,fit:90,score:.8,gain:4.2,note:'+4 viewers at 3 s'},{id:15,family:'Inverted',layers:2,texts:['HEY MIKE','HOW'],plen:71,secs:2.4,hidden:1.6,fit:70,score:.5}]};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build'){window.__built=a;return{type:'built',timeline:'T1 FLOW v1',captions:a.captions.length,verified:a.captions.length,hook_layers:0,problems:[]}}
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
await p.evaluate(()=>setListView(true));   // the caption table is folded by default
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#plan');await p.waitForTimeout(600);
const W=()=>p.$$eval('#wsStrip .w',s=>s.map(x=>x.textContent));
ok((await W()).join(' ')==='HEY MIKE HOW ARE YOU 100K DOLLARS','the strip shows every caption word: '+await W());
ok(await p.$eval('#wsBar',e=>!e.classList.contains('on')),'no bar before a selection');
const center=async i=>{const r=await p.$eval('#wsStrip .w[data-i="'+i+'"]',e=>{const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}});return r};
// drag across MIKE..HOW
let a=await center(1),c=await center(2);
await p.mouse.move(a.x,a.y);await p.mouse.down();await p.mouse.move(c.x,c.y,{steps:4});await p.mouse.up();
ok(await p.$$eval('#wsStrip .w.sel',s=>s.map(x=>x.textContent).join(' '))==='MIKE HOW','dragging selects the words');
ok(await p.$eval('#wsBar',e=>e.classList.contains('on')),'the bar pops up');
// colour red: the selection becomes its own caption, nothing overlaps
await p.click('#wsBar .cd[data-c="red"]');await p.waitForTimeout(100);
ok(/changed/.test(await p.textContent('#chgInfo')),'the change counter shows the split pieces');
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
let caps=await p.evaluate(()=>window.__built.captions);
ok(caps.map(x=>x.text).join('|')==='HEY|MIKE HOW|ARE YOU|100K DOLLARS','split into pieces: '+caps.map(x=>x.text));
ok(caps[1].style==='FLOW Viral Red'&&caps[0].style==='FLOW Viral White'&&caps[2].style==='FLOW Viral White','only the selected words change colour');
ok(caps.every((x,i)=>x.end>x.start&&(i===0||x.start>=caps[i-1].end)),'pieces never overlap');
ok(await p.$$eval('#tbl tr',r=>r.length)===4,'the table lists the 4 pieces');
// size, glow rules, hook
await p.click('#wsBg');
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
caps=await p.evaluate(()=>window.__built.captions);
ok(Math.abs(caps[1].mul-1.25)<1e-9,'A+ makes it 1.25x bigger, got '+caps[1].mul);
await p.click('#wsBar .cd[data-c="yellow"]');await p.click('#wsGlow');
ok((await p.textContent('#wsHint')).includes('Glow only exists'),'glow on yellow is refused with a reason');
await p.click('#wsBar .cd[data-c="white"]');await p.click('#wsGlow');
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
caps=await p.evaluate(()=>window.__built.captions);
ok(caps[1].style==='Glow Pop Up'&&caps[1].color==='white','white + glow = NeoEditFX Glow Pop Up (white), got '+caps[1].style);
await p.click('#wsBar .cd[data-c="yellow"]');await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
ok((await p.evaluate(()=>window.__built.captions))[1].style==='FLOW Viral Yellow','a colour turns a hook back into a normal caption');
// hide, undo
await p.click('#wsHide');await p.waitForTimeout(100);
ok((await W()).join(' ')==='HEY ARE YOU 100K DOLLARS'&&await p.$eval('#wsBar',e=>!e.classList.contains('on')),'Hide takes the words out and clears the selection');
ok(/changed/.test(await p.textContent('#chgInfo')),'hiding counts as a change');
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
caps=await p.evaluate(()=>window.__built.captions);
ok(caps.map(x=>x.text).join('|')==='HEY|ARE YOU|100K DOLLARS','the hidden words are gone from the build');
await p.click('#wsUndo');await p.waitForTimeout(100);
ok((await W()).join(' ')==='HEY MIKE HOW ARE YOU 100K DOLLARS','Undo brings the words back');
// click + shift-click selects a range across captions; Escape clears
a=await center(3);c=await center(6);
await p.mouse.click(a.x,a.y);await p.keyboard.down('Shift');await p.mouse.click(c.x,c.y);await p.keyboard.up('Shift');
ok(await p.$$eval('#wsStrip .w.sel',s=>s.map(x=>x.textContent).join(' '))==='ARE YOU 100K DOLLARS','shift-click extends across captions');
await p.click('#wsBar .cd[data-c="green"]');await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
caps=await p.evaluate(()=>window.__built.captions);
ok(caps.filter(x=>x.style==='FLOW Viral Green').map(x=>x.text).join('|')==='ARE YOU|100K DOLLARS','a selection over two captions makes one piece in each');
ok(caps.every((x,i)=>x.end>x.start&&(i===0||x.start>=caps[i-1].end)),'still no overlaps');
await p.keyboard.press('Escape');
ok(await p.$eval('#wsBar',e=>!e.classList.contains('on')),'Escape clears the selection');

// animated hook picker: Hook ↑ suggests the library styles for the selected words, picking one sets plan.hook and clears captions under it
for(let k=0;k<30&&!(await p.$eval('#wsUndo',e=>e.disabled));k++){await p.click('#wsUndo');await p.waitForTimeout(40)}
ok((await W()).join(' ')==='HEY MIKE HOW ARE YOU 100K DOLLARS','undo restored the original strip: '+await W());
a=await center(0);c=await center(2);
await p.mouse.move(a.x,a.y);await p.mouse.down();await p.mouse.move(c.x,c.y,{steps:4});await p.mouse.up();
await p.click('#wsHk');await p.waitForSelector('#wsHooks .hkc');
ok(await p.$eval('#wsHooks',e=>getComputedStyle(e).display!=='none'),'the hook suggestions show');
ok((await p.$$eval('#wsHooks .hkc[data-kind="hook"]',b=>b.map(x=>x.dataset.i))).join(',')==='0,1','only the suggested animated styles (no plain text hook)');
ok((await p.textContent('#wsHooks .hkc[data-kind="hook"][data-i="0"]')).includes('#13')&&(await p.textContent('#wsHooks .hkc[data-kind="hook"][data-i="0"]')).includes('HEY / MIKE / HOW'),'a suggestion shows the style and how the words split across its lines');
// after a panel reload `built` is empty but the saved plan knows its build: the hook must still go on the BUILD (not the clean clip that is open)
await p.evaluate(()=>{window.__b=built;plan.built=built.timeline;built=null});
ok((await p.textContent('#wsHooks .hkc[data-kind="hook"][data-i="0"]')).includes('+4 viewers at 3 s'),'hook shows the predicted stayed gain (plan step 5)');
ok((await p.textContent('#wsHooks')).includes('Here: first second, best line'),'where the words sit on the curve');
await p.click('#wsHooks .hkc[data-kind="hook"][data-i="0"]');await p.evaluate(()=>{window.__haDelay=true});await p.click('#wsEffectApply');await p.waitForTimeout(150);
// bug #9: while the hook is being put on the timeline the counter must not say "N lines changed, press Apply"
ok(!/changed|Press Apply/.test(await p.textContent('#chgInfo')),'no stale "lines changed" while a hook is being placed: '+await p.textContent('#chgInfo'));
await p.waitForTimeout(600);await p.evaluate(()=>{window.__haDelay=false});
const ha=await p.evaluate(()=>window.__ha);
await p.evaluate(()=>{built=window.__b;plan.built=null});
ok(ha&&ha.timeline==='T1 FLOW v1'&&ha.preset===13&&ha.words.length===3,'picking a hook puts it straight onto the built timeline: '+JSON.stringify(ha));
ok((await p.textContent('#wsHint')).includes('Remove'),'the hint says it is placed and how to undo');
ok((await p.textContent('#wsHookList')).includes('Hook #13'),'placed hooks are listed with a Remove button');
ok((await p.textContent('#hookSummary')).includes('Hook #13'),'the plan shows the picked hook');
ok((await W()).join(' ')==='HEY MIKE HOW ARE YOU 100K DOLLARS','hook words remain visible in speech order: '+await W());
ok(await p.$$eval('#wsStrip .w.hk',s=>s.map(x=>x.textContent).join(' '))==='HEY MIKE HOW','only the picked words get the hook marker (ARE YOU stays a caption): '+await p.$$eval('#wsStrip .w.hk',s=>s.map(x=>x.textContent).join(' ')));
ok(await p.$eval('#wsHooks',e=>getComputedStyle(e).display==='none'),'the picker closes');
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
let hk=await p.evaluate(()=>window.__built.hook);
ok(hk&&hk.preset===13&&hk.mode==='adapt'&&hk.timing==='speech'&&hk.range[0]===90002&&hk.range[1]===90034,'build gets the hook on those words, ending when the next word ARE starts: '+JSON.stringify(hk));
ok(hk.words.map(x=>x[0]).join(' ')==='HEY MIKE HOW','the hook carries the selected words with their frames');
await p.click('#wsHookList button');await p.waitForTimeout(200);
ok(await p.evaluate(()=>window.__hr&&window.__hr.id==='FLOW hook 13 - HEY MIKE HOW'),'✕ Remove asks the engine to take that hook off the timeline');
ok((await W()).join(' ')==='HEY MIKE HOW ARE YOU 100K DOLLARS'&&!(await p.evaluate(()=>plan.hook))&&await p.$$eval('#wsStrip .w.hk',s=>s.length)===0,'Remove takes the hook back, captions return');
ok((await p.textContent('#wsHookList')).trim()==='','no hook listed after Remove');
ok(!errs.length,errs.join('|'));
console.log('word editor ok');await b.close()})();

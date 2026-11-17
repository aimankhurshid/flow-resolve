// Aiman 2026-11-18: some words on the word strip are wrong (Whisper). Right-click a word bubble -> "Edit word", or
// double-click it, and type the right word straight in the bubble. Enter/click away saves, Esc cancels. Text-only change,
// so it goes on the timeline with Apply / Live (no Rebuild); Undo takes it back. Hook words can't be edited here.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1500}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__apply=[];
 window.flow={run:async(c,a)=>{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:30,start:90000,end:91000,cuts:[],words:[['hi',90002,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:30,start:90000,look:'viral',pill:null,hook:null,size:'medium',captions:[
     {id:0,text:'John Adam.',start:90000,end:90030,role:'Normal',style:'FLOW Viral White',words:[['John',90002,90010],['Adam.',90010,90028]]},
     {id:1,text:'who ever you want',start:90030,end:90070,role:'Normal',style:'FLOW Viral White',words:[['who',90032,90040],['ever',90040,90048],['you',90048,90056],['want',90056,90068]]}]};
   if(c==='apply'){window.__apply.push(JSON.parse(JSON.stringify(a.plan.captions)));return{type:'applied',timeline:'T1 v1',key:a.plan.key,done:1,removed:0,rebuild:[],hooks_moved:0}}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:30,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 v1',key:a.key,captions:2,verified:2,hook_layers:0,problems:[]};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#plan');await p.waitForTimeout(800);
const strip=()=>p.$$eval('#wsStrip .w',s=>s.map(x=>x.textContent).join(' '));
const word=i=>'#wsStrip .w[data-i="'+i+'"]';
// 1. right-click -> Edit word -> type -> Enter
await p.click(word(1),{button:'right'});await p.waitForTimeout(100);
ok(await p.isVisible('#wsCtx'),'right-click opens the word menu');
await p.click('#wsCtxEdit');await p.waitForTimeout(100);
const inp=word(1)+' input';
ok(await p.$(inp),'an input opens inside the bubble');
ok(await p.$eval(inp,e=>e.value)==='Adam.'&&await p.evaluate(()=>document.activeElement.tagName==='INPUT'),'it holds the word and has focus');
await p.fill(inp,'Adams.');await p.keyboard.press('Enter');await p.waitForTimeout(150);
ok(await p.evaluate(()=>plan.captions[0].text==='John Adams.'&&plan.captions[0].words[1][0]==='Adams.'&&plan.captions[0].words[1][1]===90010),'caption text and word fixed, timing kept: '+await p.evaluate(()=>JSON.stringify(plan.captions[0])));
ok(await p.evaluate(()=>!plan.captions[0].edited),'text-only change: no Rebuild flag');
ok(/John Adams\./.test(await strip()),'strip shows the fix: '+await strip());
ok(await p.$eval('#tbl tr:nth-child(1) input',e=>e.value)==='John Adams.','list view row updated');
ok(/1 line changed/.test(await p.textContent('#chgInfo')),'counts as a change: '+await p.textContent('#chgInfo'));
// 2. double-click, typing letters that are also shortcuts (h, m), then click away saves
await p.dblclick(word(2));await p.waitForTimeout(100);
ok(await p.$(word(2)+' input'),'double-click opens the input');
await p.fill(word(2)+' input','');await p.keyboard.type('Whoever hm');await p.keyboard.press('Backspace');await p.keyboard.press('Backspace');await p.keyboard.press('Backspace');
ok(await p.isHidden('#wsHooks')||!(await p.$eval('#wsHooks',e=>e.style.display!=='none')),'typing h/m does not fire the H/M shortcuts');
await p.mouse.click(5,5);await p.waitForTimeout(150);
// "who" -> "Whoever": still 4 tokens? No: he removed "ever" next. First check the change.
ok(await p.evaluate(()=>plan.captions[1].text==='Whoever ever you want'),'click away saves: '+await p.evaluate(()=>plan.captions[1].text));
// 3. two words typed into one bubble split its time
await p.dblclick(word(3));await p.fill(word(3)+' input','for ever');await p.keyboard.press('Enter');await p.waitForTimeout(150);
ok(await p.evaluate(()=>{const w=plan.captions[1].words;return plan.captions[1].text==='Whoever for ever you want'&&w.length===5&&w[1][0]==='for'&&w[1][1]===90040&&w[2][0]==='ever'&&w[2][2]===90048&&w[1][2]===w[2][1]}),
  'two words share the old word\'s time: '+await p.evaluate(()=>JSON.stringify(plan.captions[1].words)));
// 4. Esc cancels, empty cancels
await p.dblclick(word(0));await p.fill(word(0)+' input','Jon');await p.keyboard.press('Escape');await p.waitForTimeout(100);
ok(await p.evaluate(()=>plan.captions[0].text==='John Adams.')&&!(await p.$(word(0)+' input')),'Esc cancels');
await p.dblclick(word(0));await p.fill(word(0)+' input','  ');await p.keyboard.press('Enter');await p.waitForTimeout(100);
ok(await p.evaluate(()=>plan.captions[0].text==='John Adams.'),'empty = no change (Hide is the way to drop a word)');
// 5. Undo takes the last fix back
await p.click('#wsUndo');await p.waitForTimeout(100);
ok(await p.evaluate(()=>plan.captions[1].text==='Whoever ever you want'),'Undo: '+await p.evaluate(()=>plan.captions[1].text));
// 6. Live: the fix reaches Resolve as a text edit
await p.waitForTimeout(1800);
const ap=await p.evaluate(()=>window.__apply.pop());
ok(ap&&ap[0].text==='John Adams.'&&!ap[0].edited,'Live applies the fixed text in place');
ok(!errs.length,errs.join('\n'));
console.log('ok  word_fix_test');await b.close()})().catch(e=>{console.log('FAIL: '+e.message);process.exit(1)});

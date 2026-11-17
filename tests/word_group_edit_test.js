// Aiman 2026-11-18: after "+ One caption" there was no way to take a word back out (only Restore all / Undo), no way to
// deselect, and words inside a placed hook couldn't be fixed like other words. Now: pick words inside a One caption ->
// the M button says "− Out of caption" and takes them out (they get their old style back); a click on empty strip space
// deselects; double-click a hook word -> type -> the engine (hook_edit) rewrites the hook's lines; glow words edit too.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1500}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__jobs=[];
 const hook={id:'GW hook 2',timeline:'T1 v1',preset:2,words:[['Haters',90100,90110],['going',90110,90120],['to',90120,90125],['hate.',90125,90140]],range:[90100,90145],lines:[]};
 window.flow={run:async(c,a)=>{window.__jobs.push([c,JSON.parse(JSON.stringify(a||{}))]);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:30,start:90000,end:91000,cuts:[],words:[['hi',90002,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:30,start:90000,look:'viral',pill:null,hook:null,size:'medium',hooks:[hook],captions:[
     {id:0,text:'The other',start:90000,end:90030,role:'Normal',style:'FLOW Viral Yellow',words:[['The',90002,90010],['other',90010,90028]]},
     {id:1,text:'50% are mad',start:90030,end:90070,role:'Normal',style:'FLOW Viral White',words:[['50%',90032,90040],['are',90040,90048],['mad',90048,90068]]},
     {id:2,text:'at you,',start:90070,end:90095,role:'Normal',style:'FLOW Viral White',words:[['at',90072,90080],['you,',90080,90094]]}]};
   if(c==='hook_edit'){const h=JSON.parse(JSON.stringify(hook));h.words[a.wi][0]=a.text;return{type:'hook_edited',id:a.id,texts:['Haters','going','to hater.'],hooks:[h]}}
   if(c==='apply')return{type:'applied',timeline:'T1 v1',key:a.plan.key,done:1,removed:0,rebuild:[],hooks_moved:0};
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:30,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='effect_suggest')return{type:'effect_suggest',captions:[],hooks:[],range:null};
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#plan');await p.waitForTimeout(800);
const word=i=>'#wsStrip .w[data-i="'+i+'"]';
const center=async i=>{const r=await (await p.$(word(i))).boundingBox();return{x:r.x+r.width/2,y:r.y+r.height/2}};
const drag=async(i,j)=>{const a=await center(i),c=await center(j);await p.mouse.move(a.x,a.y);await p.mouse.down();await p.mouse.move(c.x,c.y,{steps:4});await p.mouse.up();await p.waitForTimeout(100)};
const strip=()=>p.$$eval('#wsStrip .w',s=>s.map(x=>x.textContent).join(' '));
const orig=await strip();
// 1. make "other 50% are mad at" one caption
await drag(1,5);await p.click('#wsOwn');await p.waitForTimeout(200);
ok(await p.evaluate(()=>plan.captions.some(c=>c.grouped&&c.text==='other 50% are mad at')),'one caption made: '+await p.evaluate(()=>JSON.stringify(plan.captions.map(c=>c.text))));
// 2. deselect: click empty strip space
const sb=await (await p.$('#wsStrip')).boundingBox();await p.mouse.click(sb.x+sb.width-4,sb.y+sb.height-4);await p.waitForTimeout(100);
ok(await p.evaluate(()=>ws.a<0),'click on empty strip space deselects');
// 3. pick "other" (inside the One caption): button turns into Out of caption; press it (M)
await p.click(word(1));await p.waitForTimeout(100);
ok(/Out of caption/.test(await p.textContent('#wsOwn')),'button says Out of caption: '+await p.textContent('#wsOwn'));
await p.keyboard.press('m');await p.waitForTimeout(200);
const caps=await p.evaluate(()=>plan.captions.map(c=>({t:c.text,g:!!c.grouped,gid:c.groupId||null,st:c.style})));
ok(caps.some(c=>c.t==='50% are mad at'&&c.g),'the rest stays one caption: '+JSON.stringify(caps));
const out=caps.find(c=>c.t==='other');
ok(out&&!out.g&&!out.gid&&out.st==='FLOW Viral Yellow','"other" is its own caption again, old style back: '+JSON.stringify(caps));
ok(await strip()===orig,'no word lost or doubled: '+await strip());
ok(!/Out of caption/.test(await p.textContent('#wsOwn'))||await p.evaluate(()=>ws.a<0),'button back to + One caption');
// 4. Restore original captions still gives back exactly the old captions
await p.click('#wsUngroup');await p.waitForTimeout(150);
ok(await p.evaluate(()=>JSON.stringify(plan.captions.map(c=>c.text)))===JSON.stringify(['The other','50% are mad','at you,']),'restore: '+await p.evaluate(()=>JSON.stringify(plan.captions.map(c=>c.text))));
// 5. glow word: Glow, then double-click edits it
await p.click(word(3));await p.click('#wsGlow');await p.waitForTimeout(150);
const gi=await p.evaluate(()=>[...document.querySelectorAll('#wsStrip .w')].findIndex(s=>s.textContent==='are'));
await p.mouse.click(5,5);await p.dblclick(word(gi));await p.waitForTimeout(100);
ok(await p.$(word(gi)+' input'),'double-click opens the input on a glow word');
await p.fill(word(gi)+' input','were');await p.keyboard.press('Enter');await p.waitForTimeout(150);
ok(/were/.test(await strip()),'glow word fixed: '+await strip());
// 6. hook word: double-click -> type -> hook_edit
const hi=await p.evaluate(()=>[...document.querySelectorAll('#wsStrip .w')].findIndex(s=>s.textContent==='hate.'));
await p.dblclick(word(hi));await p.waitForTimeout(100);
ok(await p.$(word(hi)+' input'),'double-click opens the input on a hook word');
await p.fill(word(hi)+' input','hater.');await p.keyboard.press('Enter');await p.waitForTimeout(300);
const job=await p.evaluate(()=>window.__jobs.find(j=>j[0]==='hook_edit'));
ok(job&&job[1].id==='GW hook 2'&&job[1].wi===3&&job[1].text==='hater.'&&job[1].key==='k1','hook_edit sent: '+JSON.stringify(job));
ok(/hater\./.test(await strip())&&await p.evaluate(()=>plan.hooks[0].words[3][0]==='hater.'),'strip shows the engine\'s hook words: '+await strip());
ok(!errs.length,errs.join('\n'));
console.log('ok  word_group_edit_test');await b.close()})().catch(e=>{console.log('FAIL: '+e.message);process.exit(1)});

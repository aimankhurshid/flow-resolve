// "Find best clips": reads the open timeline's video, analyses it, then runs Claude's smart pass, then shows the picks.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__an=false;window.__sm=false;
 const ep=()=>({type:'episode',key:'m_1',file:'/x/Radio heart show.mp4',duration:72,info:{},pack:'/x/episode.txt',stats:{laughs:1,pauses:1,unsure_words:1,scene_cuts:1,speaker_turns:0},made:[],
   smart:window.__sm?1:0,clips:(window.__sm?[{id:'S01',start:2,end:72,dur:70,score:9,adj:14,smart:true,hook:'He told a radio host',title:'He told a radio host',why:['joke'],tags:['funny'],context:null}]:[])
   .concat([{id:'C01',start:7,end:24,dur:17,score:6,adj:6,hook:'The what show?',why:[],tags:['debate'],context:null}])});
 window.flow={run:async(c,a)=>{window.__calls.push(c);
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'Radio',key:'k1',cached:false,env:true};
  if(c==='tl_video')return window.__other?{type:'tl_video',timeline:'Other',file:'/x/Other.mp4',key:'m_2',analysed:false,smart:false}:{type:'tl_video',timeline:'Radio',file:'/x/Radio heart show.mp4',key:'m_1',analysed:window.__an,smart:window.__sm};
  if(c==='episode'){window.__an=true;return ep()}
  if(c==='episode_load')return ep();
  if(c==='smart_pass'){window.__sm=true;return{type:'smart_done',key:'m_1',n:1}}
  if(c==='proxy_check')return{type:'proxy',ok:true,mode:'1',props:{},file:'/x'};
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(500);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#tabFind').catch(()=>{});await p.evaluate(()=>{const d=document.getElementById('fdMore');if(d)d.open=true});await p.waitForTimeout(300);
ok((await p.textContent('#fdNowT')).includes('not analysed'),'shows the open timeline video, not analysed: '+await p.textContent('#fdNowT'));

ok(await p.$eval('#fdSteps span.cur',e=>e.dataset.s)==='video','step 1 is current before analysis');
ok(await p.$eval('#fdRevCard',e=>!e.classList.contains('fdOff')),'Review card is never dimmed (rename must stay usable)');
ok(await p.$eval('#fdMakeCard',e=>e.classList.contains('fdOff')),'Make card dimmed until step 2');
await p.click('#fdFind');await p.waitForTimeout(800);
const calls=await p.evaluate(()=>window.__calls.join(' '));
ok(/episode .*smart_pass/.test(calls),'Find best clips analyses, then runs the smart pass: '+calls);
ok((await p.textContent('#fdList')).includes('S01'),'Claude pick listed');
ok(!(await p.textContent('#fdList')).includes('C01'),"FLOW's own picks are hidden once Claude has picked");
await p.click('#fdAutoT');ok((await p.textContent('#fdList')).includes('C01'),'the switch shows them again');
ok((await p.textContent('#fdNowT')).includes("Claude's picks ready"),'status says the picks are ready');
// live: open another (not analysed) video in Resolve -> the old clips disappear, the panel offers Find best clips for it
const tv=()=>p.evaluate(()=>window.__calls.filter(c=>c==='tl_video').length);
let t0=await tv();await p.evaluate(()=>{fdNext=0});await p.evaluate(()=>fdTick(true));await p.evaluate(()=>fdTick());await p.evaluate(()=>fdTick());
ok(await tv()===t0+1,'poll backoff: a check right after a check does not connect again ('+(await tv()-t0)+')');
await p.evaluate(()=>{fdGapI=0;fdNext=0;fdSig='x';fdPollDone({timeline:'A'});fdPollDone({timeline:'A'})});
ok(await p.evaluate(()=>FD_GAPS[fdGapI])===30000,'nothing changed: next check in 30 s');
await p.evaluate(()=>{fdPollDone(null);fdPollDone(null)});ok(await p.evaluate(()=>FD_GAPS[fdGapI])===60000,'busy: slows to 60 s');
await p.evaluate(()=>fdPollDone({timeline:'B'}));ok(await p.evaluate(()=>FD_GAPS[fdGapI])===10000,'changed: back to 10 s');
await p.evaluate(()=>{window.__other=true});await p.evaluate(()=>fdTick(true));await p.waitForTimeout(300);
ok(!(await p.textContent('#fdList')).includes('S01'),'switching timeline clears the last video\'s clips');
ok((await p.textContent('#fdNowT')).includes('Other.mp4')&&(await p.textContent('#fdNowT')).includes('not analysed'),'shows the new video');
await p.evaluate(()=>{window.__other=false});await p.evaluate(()=>fdTick(true));await p.waitForTimeout(300);
ok((await p.textContent('#fdList')).includes('S01'),'switching back shows its clips again');
// header follows the open timeline too (status re-read when tl_video names another timeline)
await p.evaluate(()=>{window.__other=true});await p.evaluate(()=>fdTick(true));await p.waitForTimeout(300);
await p.evaluate(()=>{window.__other=false});await p.evaluate(()=>fdTick(true));await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__calls.filter(c=>c==='status').length>=2),'a timeline switch re-reads status for the header');
// "Redo analysis" asks first: one press only arms it (no engine work), the hint shows in the bottom bar on this tab
ok((await p.textContent('#fdFind'))==='Redo analysis','button reads Redo analysis: '+await p.textContent('#fdFind'));
const before=await p.evaluate(()=>window.__calls.length);
await p.click('#fdFind');await p.waitForTimeout(300);
ok((await p.textContent('#fdFind')).startsWith('Sure?'),'first press asks: '+await p.textContent('#fdFind'));
ok(await p.evaluate(b=>!window.__calls.slice(b).some(c=>c==='episode'||c==='smart_pass'),before),'first press must not re-run anything');
ok(await p.isVisible('#last')&&(await p.textContent('#last')).includes('Press again'),'hint visible on the Find clips tab: '+await p.textContent('#last'));
await p.evaluate(()=>fdTick(true));await p.waitForTimeout(300);
ok((await p.textContent('#fdFind')).startsWith('Sure?'),'the live check must not reset the armed button');
await p.click('#fdFind');await p.waitForTimeout(800);
ok(await p.evaluate(b=>window.__calls.slice(b).includes('smart_pass'),before),'second press runs it');
await p.click('#fdFind');await p.waitForTimeout(4300);
ok((await p.textContent('#fdFind'))==='Redo analysis','an unanswered ask goes back after 4 s');
ok(!errs.length,errs.join('|'));
console.log('find best clips ok');await b.close()})();

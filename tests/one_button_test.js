// Also: tl_video answers busy twice right after tl_from_source (Resolve quiet window): the chain waits and goes on, it does not stop.
// ONE button "Make clips": no video on the timeline -> tl_from_source -> episode + smart_pass -> tag from file name -> picks ticked -> clips_make.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.FD_RETRY_MS=30;window.__busy=0;window.__calls=[];window.__args={};window.__s={tl:false,an:false,sm:false,made:false};
 const ep=()=>({type:'episode',key:'m_1',keys:['m_1'],file:'/x/George washington.mp4',duration:72,info:{},pack:'/x/e.txt',stats:{laughs:0,pauses:0,unsure_words:0,scene_cuts:0,speaker_turns:0},tag:'',
   made:window.__s.made?[{timeline:'GW-01 Spoken',id:'S01',dur:30,status:'review',key:'m_1'}]:[],smart:window.__s.sm?2:0,
   clips:(window.__s.sm?[{id:'S01',start:2,end:30,dur:28,score:9,adj:9,smart:true,hook:'a',title:'Meeting George',why:['x'],tags:['story'],context:null},{id:'S02',start:40,end:60,dur:20,score:8,adj:8,smart:true,hook:'b',title:'Thank you',why:['x'],tags:['story'],context:null}]:[])
   .concat([{id:'C01',start:7,end:24,dur:17,score:6,adj:6,hook:'c',why:[],tags:[],context:null}])});
 const step=()=>!window.__s.an||!window.__s.sm?'video':(!window.__s.made?'make':'review');
 window.flow={run:async(c,a)=>{window.__calls.push(c);window.__args[c]=a;const s=window.__s;
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T',key:'k1',cached:false,env:true};
  if(c==='tl_video'&&window.__busy>0){window.__busy--;return{type:'busy'}}
  if(c==='tl_video')return s.tl?{type:'tl_video',timeline:'George washington',file:'/x/George washington.mp4',key:'m_1',analysed:s.an,smart:s.sm,flow_step:step()}:{type:'tl_video',timeline:'FLOW hook #18',file:null};
  if(c==='tl_from_source'){s.tl=true;window.__busy=2;return{type:'tl_from_source',timeline:'George washington',file:'/x/George washington.mp4',reused:false,note:null}}
  if(c==='episode'){s.an=true;return ep()}
  if(c==='episode_load')return ep();
  if(c==='smart_pass'){s.sm=true;return{type:'smart_done',key:'m_1',n:2}}
  if(c==='proxy_check')return{type:'proxy',ok:true,mode:'1',props:{},file:'/x'};
  if(c==='clips_make'){s.made=true;return{type:'clips_made',made:[{timeline:'GW-01 Spoken',id:'S01',dur:30,status:'review'}],failed:[],folder:'FLOW clips / To review',archived:[],warn:[]}}
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(500);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#tabFind').catch(()=>{});await p.waitForTimeout(400);
ok(await p.isVisible('#fdAuto'),'Make clips button shows');
await p.click('#fdAuto');await p.waitForTimeout(2500);
const calls=await p.evaluate(()=>window.__calls.join(' '));
ok(/tl_from_source.*episode.*smart_pass.*clips_make/.test(calls),'chain order: '+calls);
const a=await p.evaluate(()=>window.__args.clips_make);
ok(a.tag==='GW','tag from the file name: '+a.tag);
ok(a.clips.length===2&&a.clips.every(c=>c.id==='S01'||c.id==='S02'),"only Claude's picks made: "+JSON.stringify(a.clips.map(c=>c.id)));
ok((await p.textContent('#fdAutoMsg')).includes('Keep or Skip'),'done message: '+await p.textContent('#fdAutoMsg'));
ok(await p.$eval('#fdSteps span.cur',e=>e.dataset.s)==='review','strip moves to Review');
ok(!(await p.isVisible('#fdAuto')),'button hides once timelines exist');
// failure: stops with the engine message, no later steps
if(errs.length){console.log(errs.join('\n'));process.exit(1)}
console.log('one button ok');await b.close()})();

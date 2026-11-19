// Find clips pane: Analyze episode -> rows with tags/context -> tick -> make timelines -> review -> proxy banner.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__args={};
 const clips=[
  {id:'C01',start:394,end:418,dur:24,score:8,adj:8.4,hook:'Guess how much he lost',why:['number in the hook','hot take'],tags:['number','hot take'],context:null,replay:null,sheet:null},
  {id:'C02',start:600,end:630,dur:30,score:7,adj:7,hook:'yeah it was a rental',why:['ends on a reaction/punchline'],tags:['Q&A','funny'],replay:0.8,sheet:null,
   context:{conf:'high',reasons:['starts with an answer, the question is just before'],setup:{start:590,end:598,text:'So did you buy the Lamborghini?'}}},
  {id:'C03',start:900,end:930,dur:30,score:5,adj:5,hook:'that is why',why:[],tags:['story'],sheet:null,context:{conf:'unclear',reasons:['opens on a reference'],setup:null}}];
 const ep={type:'episode',key:'m_1',file:'/x/ep.mp4',duration:1620,info:{},pack:'/x/episode.txt',stats:{laughs:7,pauses:12,unsure_words:5,scene_cuts:30,speaker_turns:0},clips,made:[],smart:0};
 window.flow={run:async(c,a)=>{window.__calls.push(c);window.__args[c]=a;
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:false,env:true};
  if(c==='episode')return ep;if(c==='episode_load')return ep;
  if(c==='proxy_check')return{type:'proxy',ok:false,mode:'0',props:{Proxy:'None'},file:'/x/ep.mp4'};
  if(c==='clip_preview')return{type:'clip_preview',id:a.id,path:'/x/pv.mp4'};
  if(c==='clips_make')return{type:'clips_made',key:'m_1',folder:'FLOW / Clips',failed:[],made:a.clips.flatMap(k=>a.variants.filter(v=>v!=='context'||k.setup).filter(v=>v!=='reorder').map(v=>({id:k.id,variant:v,timeline:k.id+' '+v,dur:20,status:'review',tags:k.tags,why:k.why,start:k.start,end:k.end})))};
  if(c==='clip_review')return{type:'reviewed',moved:a.items.map(i=>i.timeline),failed:[]};
  if(c==='clip_open')return{type:'clip_opened',timeline:a.timeline};
  if(c==='clips_post'){window.__post=a;return{type:'clips_posted',wrote:a.items.length,campaign:'Acme',results:a.items.map(i=>({timeline:i.timeline,file:'/x',text:'t',issues:[{tier:'block',msg:'Missing hashtag #acme'}]}))}}
  if(c==='clips_shape'){window.__shape=a;return{type:'clips_shaped',done:a.items.map(i=>i.timeline),failed:[],warn:[]}}
  if(c==='clip_delete')return{type:'clip_deleted',deleted:a.items.map(i=>i.timeline),failed:[]};
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>['/v/big.mp4'],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.evaluate(()=>{const d=document.getElementById('fdMore');if(d)d.open=true});await p.waitForTimeout(700);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
ok(await p.isVisible('#findView')&&!await p.isVisible('main'),'Find clips is the first pane');
ok((await p.textContent('#tabFind')).includes('Find clips'),'tab label');
await p.click('#fdPick');ok((await p.textContent('#fdFile')).includes('/v/big.mp4'),'picked file shown');
await p.fill('#fdKw','money, crypto');await p.click('#fdGo');await p.waitForTimeout(500);
ok(await p.evaluate(()=>window.__args.episode.file)==='/v/big.mp4'&&await p.evaluate(()=>window.__args.episode.keywords.join())==='money,crypto','analyze sends the file and keywords');
ok(await p.$$eval('.fclip',r=>r.length)===3,'three clip rows');
ok((await p.textContent('#fdStats')).includes('7 laughs'),'signal stats shown');
ok((await p.textContent('#fdList')).includes('Needs context (high)')&&(await p.textContent('#fdList')).includes('Lamborghini'),'context flag with the setup text');
ok((await p.textContent('#fdList')).includes('no setup found'),'unclear context says so instead of guessing');
ok(await p.$$eval('#fdList .ps',r=>r.length)===1,'Play setup only where a setup exists');
// tag filter
await p.click('#fdChips button:has-text("funny")');ok(await p.$$eval('.fclip',r=>r.length)===1,'chip filters by tag');
await p.click('#fdChips button:has-text("All")');
// source not cut up: button offers to mark it; marking reloads with the record + 'used' tag
ok((await p.textContent('#fdDoneB'))==='Mark as cut up'&&!(await p.textContent('#fdDone')),'Mark as cut up offered');
await p.evaluate(()=>{const r=window.flow.run;window.flow.run=async(c,a)=>{if(c==='source_done'){window.__done=a;return{type:'source_done',key:a.key,done:a.done}}
  if(c==='episode_load'&&window.__done&&window.__done.done){const e=await r('episode',{});return{...e,done:{at:1795000000,clips:[{id:'S01'}]},clips:e.clips.map(x=>x.id==='C01'?{...x,tags:[...x.tags,'used'],used:true}:x)}}return r(c,a)}});
await p.click('#fdDoneB');await p.waitForTimeout(400);
ok(await p.evaluate(()=>window.__done.done===true&&window.__done.key==='m_1'),'source_done sent');
ok((await p.textContent('#fdDone')).includes('Cut up')&&(await p.textContent('#fdDoneB'))==='Not cut up','cut up shown');
await p.click('#fdChips button:has-text("used")');ok(await p.$$eval('.fclip',r=>r.length)===1,'used chip filters');
await p.click('#fdChips button:has-text("All")');
// proxy banner
ok((await p.textContent('#fdProxyT')).includes('Generate Proxy Media'),'proxy banner tells how to make one');
// preview
await p.click('.fclip .pv');await p.waitForTimeout(200);ok(await p.$$eval('.fclip video',v=>v.length)===1,'inline preview');
// tick + make
await p.click('#fdNone');await p.click('.fclip:nth-child(1) input');await p.click('.fclip:nth-child(2) input');
await p.evaluate(()=>{fd.sel.clear()});  // even if the panel's own list lost track, the ticked boxes still count
await p.click('#fdMake');await p.waitForTimeout(400);
ok(await p.evaluate(()=>window.__args.clips_make.clips.length)===2,'hand-ticked boxes are used');
await p.click('#fdTop');ok(await p.$$eval('.fclip input:checked',r=>r.length)===3,'tick top 10');
await p.click('#fdMake');await p.waitForTimeout(400);
const a=await p.evaluate(()=>window.__args.clips_make);
ok(a.variants.join()==='spoken,context,reorder'&&a.clips.length===3&&a.tighten===true,'make sends variants and clips');
ok(a.clips[1].setup&&a.clips[1].setup.start===590&&a.clips[2].setup===null,'setup only passed when found');
ok(a.shape==='9x16'&&a.fit==='fill','shape and picture mode are sent (9:16, fill by default)');
ok(a.cut_mode==='suggest'&&a.fade===false&&a.punch===false,'boring parts default to suggest-only; fades and punch-in are off');
ok(await p.isVisible('#fdRevCard')&&await p.$$eval('.rev',r=>r.length)===4,'review rows appear');
// review with keys and buttons
await p.click('.rev:nth-child(1) .k');await p.waitForTimeout(250);
let ra=await p.evaluate(()=>window.__args.clip_review);ok(ra.items[0].status==='keep','Keep sends keep');
ok((await p.textContent('#fdMkOut')).includes('Marked keep'),'Keep says what it did');
await p.keyboard.press('2');await p.waitForTimeout(250);ra=await p.evaluate(()=>window.__args.clip_review);ok(ra.items[0].status==='skip','key 2 skips the selected one');
ok((await p.textContent('#fdRevS')).includes('keep')&&await p.$$eval('.rev .k.on',r=>r.length)===1,'status shown');
await p.click('.rev:nth-child(1) .k');await p.waitForTimeout(250);
ra=await p.evaluate(()=>window.__args.clip_review);
ok(ra.items[0].status==='review'&&await p.$$eval('.rev .k.on',r=>r.length)===0&&(await p.textContent('#fdMkOut')).includes('Un-selected'),'pressing Keep again un-selects it (back to To review)');
await p.click('.rev:nth-child(1) .k');await p.waitForTimeout(250);
ok((await p.evaluate(()=>window.__args.clip_review)).items[0].status==='keep'&&await p.$$eval('.rev .k.on',r=>r.length)===1,'and pressing it once more selects it again');
const was=await p.$eval('#fdShape',e=>e.value);
p.once('dialog',d=>d.dismiss());await p.selectOption('#fdShape','16x9');await p.waitForTimeout(250);
ok(await p.evaluate(()=>window.__shape===undefined)&&await p.$eval('#fdShape',e=>e.value)===was&&(await p.textContent('#fdMkOut')).includes('Not changed'),
  'Cancel on the confirm changes nothing and puts the dropdown back (a stray click made every timeline 16:9)');
p.once('dialog',d=>{if(!/Change the \d+ timelines/.test(d.message()))console.log('FAIL: confirm text '+d.message());d.accept()});
await p.selectOption('#fdShape','4x5');await p.waitForTimeout(250);
ok(await p.evaluate(()=>window.__shape.shape)==='4x5'&&await p.evaluate(()=>window.__shape.items.length)>=3&&(await p.textContent('#fdMkOut')).includes('Changed'),'changing Shape re-shapes every timeline in review');
await p.click('#fdPost');await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__post.items.length)>=3&&(await p.textContent('#fdMkOut')).includes('Would be rejected')&&(await p.textContent('#fdMkOut')).includes('Acme'),'Post text + check sends the review list and shows blocking problems');
const n0=await p.$$eval('.rev',r=>r.length);
await p.click('.rev:nth-child(4) .d');ok((await p.textContent('.rev:nth-child(4) .d'))==='Sure?'&&await p.$$eval('.rev',r=>r.length)===n0,'first press on Delete only asks');
await p.click('.rev:nth-child(4) .d');await p.waitForTimeout(250);
ok(await p.$$eval('.rev',r=>r.length)===n0-1&&await p.evaluate(()=>window.__args.clip_delete.items[0].timeline.length>0),'second press deletes and the row goes away');
await p.screenshot({path:'/tmp/find.png'});
ok(!errs.length,errs.join('|'));
console.log('find clips ui ok');await b.close()})();

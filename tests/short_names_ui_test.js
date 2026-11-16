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
 const ep={type:'episode',key:'m_1',file:'/x/ep.mp4',duration:1620,info:{},pack:'/x/episode.txt',stats:{laughs:7,pauses:12,unsure_words:5,scene_cuts:30,speaker_turns:0},clips,made:[],smart:0,tag:'XY'};
 window.flow={run:async(c,a)=>{window.__calls.push(c);window.__args[c]=a;
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:false,env:true};
  if(c==='episode')return ep;if(c==='episode_load')return ep;
  if(c==='proxy_check')return{type:'proxy',ok:false,mode:'0',props:{Proxy:'None'},file:'/x/ep.mp4'};
  if(c==='clip_preview')return{type:'clip_preview',id:a.id,path:'/x/pv.mp4'};
  if(c==='clips_make')return{type:'clips_made',key:'m_1',folder:'FLOW clips / To review',failed:[],made:a.clips.flatMap(k=>a.variants.filter(v=>v!=='context'||k.setup).filter(v=>v!=='reorder').map(v=>({id:k.id,variant:v,timeline:k.id+' '+v,dur:20,status:'review',tags:k.tags,why:k.why,start:k.start,end:k.end})))};
  if(c==='clip_review')return{type:'reviewed',moved:a.items.map(i=>i.timeline),failed:[]};
  if(c==='rename_family'){window.__rn=a;return{type:'renamed',renamed:{[a.timeline]:a.name+' Spoken'},old_key:'a',new_key:'b',family:[]}}
  if(c==='rename_tag'){window.__rt=a;return{type:'tag_renamed',old:a.old,new:a.new,renamed:{}}}
  if(c==='clip_open')return{type:'clip_opened',timeline:a.timeline};
  if(c==='clips_post'){window.__post=a;return{type:'clips_posted',wrote:a.items.length,campaign:'Acme',results:a.items.map(i=>({timeline:i.timeline,file:'/x',text:'t',issues:[{tier:'block',msg:'Missing hashtag #acme'}]}))}}
  if(c==='clips_shape'){window.__shape=a;return{type:'clips_shaped',done:a.items.map(i=>i.timeline),failed:[],warn:[]}}
  if(c==='clip_delete')return{type:'clip_deleted',deleted:a.items.map(i=>i.timeline),failed:[]};
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>['/v/big.mp4'],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.evaluate(()=>{const d=document.getElementById('fdMore');if(d)d.open=true});await p.waitForTimeout(700);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#fdPick');await p.fill('#fdKw','money');await p.click('#fdGo');await p.waitForTimeout(500);
ok(await p.inputValue('.fdTag')==='XY','tag box prefilled from the engine');
await p.fill('.fdTag','gw');
await p.click('#fdTop');await p.click('#fdMake');await p.waitForTimeout(500);
ok(await p.evaluate(()=>window.__args.clips_make.tag)==='gw','tag sent to clips_make');
await p.click('#fdRev .rev',{position:{x:2,y:2}});await p.waitForTimeout(100);
await p.fill('#fdRnName','GW-09 New');await p.click('#fdRnGo');await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__rn.name)==='GW-09 New','rename_family got the name');
ok((await p.textContent('#fdRev')).includes('GW-09 New Spoken'),'review list shows the new name');
p.on('dialog',d=>d.accept());await p.fill('.fdTag','ab');await p.click('.fdTagGo');await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__rt&&window.__rt.old+'>'+window.__rt.new)==='XY>AB','rename_tag got old>new');
ok(!errs.length,errs.join('|'));
console.log('short names ui ok');await b.close()})();

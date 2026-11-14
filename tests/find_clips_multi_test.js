// Find clips pane with several videos: one episode call per file, ids get F01-/F02- prefixes, clips_make per key, review carries key, proxy "N of M".
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__eps=[];window.__make=[];window.__rev=[];
 const mk=(n)=>({type:'episode',key:'m_'+n,file:'/v/vid'+n+'.mp4',duration:300,info:{},pack:'/x/m_'+n+'/episode.txt',stats:{laughs:2,pauses:3,unsure_words:1,scene_cuts:4,speaker_turns:0},made:[],smart:0,
  clips:[{id:'C01',start:10*n,end:10*n+20,dur:20,score:9-n,adj:9-n,hook:'clip one of '+n,why:['hot take'],tags:['hot take'],context:null,sheet:null},
         {id:'C02',start:100,end:125,dur:25,score:4,adj:4,hook:'second of '+n,why:[],tags:['funny'],context:null,sheet:null}]});
 window.flow={run:async(c,a)=>{
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:false,env:true};
  if(c==='episode'){window.__eps.push(a);return mk(a.file.includes('vid1')?1:2)}
  if(c==='episode_load')return mk(a.key==='m_1'?1:2);
  if(c==='proxy_check')return{type:'proxy',ok:a.file&&a.file.includes('vid1'),mode:'0',props:{},file:a.file};
  if(c==='clips_make'){window.__make.push(a);return{type:'clips_made',key:a.key,folder:'FLOW clips / To review',failed:[],made:a.clips.map(k=>({id:k.id,variant:'spoken',timeline:a.key+' '+k.id,dur:20,status:'review',tags:k.tags,why:k.why,start:k.start,end:k.end}))}}
  if(c==='clip_review'){window.__rev.push(a);return{type:'reviewed',moved:a.items.map(i=>i.timeline),failed:[]}}
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>['/v/vid1.mp4','/v/vid2.mp4'],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.evaluate(()=>{const d=document.getElementById('fdMore');if(d)d.open=true});await p.waitForTimeout(700);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#fdPick');ok((await p.textContent('#fdFile')).includes('2 videos'),'two picked files summarised');
await p.click('#fdGo');await p.waitForTimeout(600);
ok(await p.evaluate(()=>window.__eps.length)===2,'one analysis per video');
ok(await p.evaluate(()=>window.__eps.every(a=>a.top===6)),'fewer clips per video when many');
ok(await p.$$eval('.fclip',r=>r.length)===4,'four rows across both videos');
const txt=await p.textContent('#fdList');
ok(txt.includes('F01-C01')&&txt.includes('F02-C02')&&txt.includes('vid2.mp4'),'ids prefixed per file, file name shown');
ok((await p.textContent('#fdInfo')).includes('10:00')&&(await p.textContent('#fdFile')).includes('2 videos'),'total duration and count');
ok((await p.textContent('#fdProxyS')).includes('1 of 2'),'proxy banner counts per video');
await p.click('#fdTop');await p.click('#fdMake');await p.waitForTimeout(500);
const mk=await p.evaluate(()=>window.__make);
ok(mk.length===2&&mk.map(m=>m.key).sort().join()==='m_1,m_2','clips_make called once per video');
ok(mk.every(m=>m.clips.length===2),'each call carries only its own clips');
ok(await p.$$eval('.rev',r=>r.length)===4,'review rows for every timeline');
await p.click('.rev:nth-child(3) .k');await p.waitForTimeout(300);
const rv=await p.evaluate(()=>window.__rev);
ok(rv.length===1&&rv[0].key==='m_2','review goes to the right video key');
ok(!errs.length,errs.join('|'));
console.log('find clips multi ui ok');await b.close()})();

// Fail-safe: Make timelines on clips already made with the same settings makes nothing new; the panel asks
// "make again anyway?", No = nothing, Yes = one more run with remake + only the skipped ones.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:1000}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__mk=[];
 const clips=[{id:'C01',start:394,end:418,dur:24,score:8,adj:8.4,hook:'h1',why:[],tags:[],context:null},
              {id:'C02',start:600,end:630,dur:30,score:7,adj:7,hook:'h2',why:[],tags:[],context:null}];
 const ep={type:'episode',key:'m_1',file:'/x/ep.mp4',duration:1620,info:{},pack:'/x/e.txt',stats:{laughs:0,pauses:0,unsure_words:0,scene_cuts:0,speaker_turns:0},clips,made:[],smart:0};
 window.flow={run:async(c,a)=>{
  if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:false,env:true};
  if(c==='episode'||c==='episode_load')return ep;
  if(c==='proxy_check')return{type:'proxy',ok:true,mode:'0',props:{},file:'/x/ep.mp4'};
  if(c==='clips_make'){window.__mk.push(JSON.parse(JSON.stringify(a)));
    if(a.remake)return{type:'clips_made',key:'m_1',folder:'F',failed:[],archived:['GW-01 Spoken'],same:[],
      made:a.only.map(o=>({id:o[0],variant:o[1],timeline:'GW-01 Spoken 2',dur:20,status:'review'}))};
    return{type:'clips_made',key:'m_1',folder:'F',failed:[],archived:[],
      made:[{id:'C02',variant:'spoken',timeline:'GW-02 Spoken',dur:20,status:'review'}],
      same:[{id:'C01',variant:'spoken',timeline:'GW-01 Spoken',status:'keep'}]}}
  return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>['/x/ep.mp4'],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.evaluate(()=>{const d=document.getElementById('fdMore');if(d)d.open=true});await p.waitForTimeout(700);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.click('#fdPick');await p.click('#fdGo');await p.waitForTimeout(500);
await p.click('#fdTop');
let asked='';p.once('dialog',d=>{asked=d.message();d.dismiss()});
await p.click('#fdMake');await p.waitForTimeout(500);
ok(asked.includes('GW-01 Spoken'),'asks naming the already-made timeline: '+asked);
ok(await p.evaluate(()=>window.__mk.length)===1,'No: no second make');
ok((await p.textContent('#fdMkOut')).includes('Already made, not made again: GW-01 Spoken'),'result line says what was skipped');
p.once('dialog',d=>d.accept());
await p.click('#fdMake');await p.waitForTimeout(500);
const mk=await p.evaluate(()=>window.__mk);
ok(mk.length===3&&mk[2].remake===true&&JSON.stringify(mk[2].only)==='[["C01","spoken"]]','Yes: one remake run, only the skipped clip: '+JSON.stringify(mk[2]));
ok(!(await p.textContent('#fdMkOut')).includes('Already made'),'after remake nothing is listed as skipped');
ok(!errs.length,errs.join('\n'));
console.log('remake guard ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

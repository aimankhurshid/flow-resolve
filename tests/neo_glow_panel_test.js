// Look -> Glow = NeoEditFX glow presets (2026-11-17): the preview draws them glowing in the caption's own colour
// (c.color white/red, not white-no-glow like other pack styles), the colour dot flips the colour and keeps the preset,
// and after a build that recolour is an in-place Apply (Live), not a Rebuild. The word-bar glow is not changed.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];
 window.flow={run:async(c,a)=>{window.__calls.push([c,a]);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:0,end:1000,cuts:[],words:[['hi',0,10]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan')return{type:'planned',key:a.key,fps:25,start:0,look:'glow',pill:null,hook:null,size:'medium',
     captions:[{text:'Wow!',start:0,end:20,role:'Punch',style:'Glow Scale Up',color:'red',words:[]},{text:'Who are you?',start:30,end:50,role:'Question',style:'Glow Word Slide Up',color:'white',words:[]}]};
   if(c==='pvsource')return{type:'pvsource',none:true,key:'k1'};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[],y:null,moved:false,busy:false};
   if(c==='build')return{type:'built',timeline:'T1 v1',key:'k1',captions:2,verified:2,hook_layers:0,problems:[],base_size:{'Glow Scale Up':.2,'Glow Word Slide Up':.2}};
   if(c==='apply')return{type:'applied',timeline:'T1 v1',key:'k1',done:1,removed:0,rebuild:[]};
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{look:'glow'},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
if(await p.$eval('#liveOn',e=>e.checked))await p.click('#liveOn');
await p.click('#plan');await p.waitForTimeout(800);
ok(await p.evaluate(()=>window.__calls.filter(c=>c[0]==='build').length)===1,'built once');
await p.evaluate(()=>lpFrame());
const look=await p.$eval('#lpCap',e=>[e.textContent,getComputedStyle(e).color,e.style.textShadow]);
ok(look[0]==='Wow!'&&look[1]==='rgb(255, 46, 46)'&&/255, 46, 46|#ff2e2e/i.test(look[2]),'red glow preset draws red and glowing: '+look.join(' | '));
await p.evaluate(()=>{document.getElementById('lpVid');plan.captions[0].color='white';lpFrame()});
const w=await p.$eval('#lpCap',e=>[getComputedStyle(e).color,e.style.textShadow]);
ok(w[0]==='rgb(255, 255, 255)'&&/0\.1em/.test(w[1]),'white glow preset draws white with glow (not the plain pack shadow): '+w.join(' | '));
await p.evaluate(()=>{plan.captions[0].color='red';lpFrame()});
// colour dot: flips colour, keeps the preset, counts as an Apply (in place), not a Rebuild
await p.evaluate(()=>setListView(true));await p.waitForTimeout(100);
await p.click('#tbl tr:nth-child(1) .dot');await p.waitForTimeout(100);
const c0=await p.evaluate(()=>[plan.captions[0].style,plan.captions[0].color]);
ok(c0[0]==='Glow Scale Up'&&c0[1]==='white','dot flips colour, keeps the preset: '+c0);
const t=await p.$eval('#plan',e=>e.textContent);
ok(/Apply/.test(t)&&!/Rebuild/.test(t),'recolour = Apply in place, got '+t);
await p.click('#plan');await p.waitForTimeout(400);
const ap=await p.evaluate(()=>window.__calls.filter(c=>c[0]==='apply').map(c=>c[1].plan.captions[0].color));
ok(ap.length===1&&ap[0]==='white','apply sends the new colour');
ok(!errs.length,errs.join('\n'));
console.log('neo glow panel ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

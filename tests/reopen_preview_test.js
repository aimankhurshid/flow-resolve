// Reopening the panel brings the saved preview video back by itself (cached only, never a new render),
// and the red "text in the footage" boxes are never drawn over an empty preview.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__pv=[];window.__cached=true;
 window.flow={run:async(c,a)=>{
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'planned',key:'k1',fps:25,start:90000,built:'T1 FLOW v1',look:'flow',pill:null,hook:null,size:'medium',
     captions:[{id:'c1',text:'HI',start:90000,end:90020,role:'Normal',style:'FLOW Viral White',words:[]}]};
   if(c==='pvsource'){window.__pv.push(a);
     if(a.cached_only&&!window.__cached)return{type:'pvsource',key:'k1',path:null,none:true,cached:false,fps:25,start:90000,end:91000};
     return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000}}
   if(c==='textscan')return{type:'textscan',key:'k1',text:[{lo:.4,hi:.6}],y:null,moved:false,busy:false};
   return{type:'error',msg:'x '+c}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
await p.waitForTimeout(800);
ok(await p.evaluate(()=>/pv\.mp4/.test($('lpVid').getAttribute('src')||'')),'saved preview is back after reopen');
ok(await p.evaluate(()=>window.__pv.length>0&&window.__pv.every(a=>a.cached_only)),'reopen only asks for the cached preview');
// boxes only over a loaded video
await p.evaluate(()=>{$('lpVid').removeAttribute('src');drawBoxes([{lo:.4,hi:.6}])});
ok(await p.evaluate(()=>$('lpBoxes').children.length)===0,'no boxes over an empty preview');
await p.evaluate(()=>{$('lpVid').setAttribute('src','file:///x/pv.mp4');drawBoxes([{lo:.4,hi:.6}])});
ok(await p.evaluate(()=>$('lpBoxes').children.length)===1,'boxes show over a loaded preview');
ok(!errs.length,errs.join('|'));
console.log('reopen preview ok');await b.close()})();

const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];window.__confirms=[];window.__names=['A FLOW v1','A TIGHT v1','B ORDD v2'];
 window.confirm=m=>{window.__confirms.push(m);return true};
 window.flow={run:async(c,a)=>{window.__calls.push(c+':'+(a&&a.apply));
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T',key:'k',cached:false,env:true};
   if(c==='scratch'){if(!a.apply)return{type:'scratch',names:window.__names,moved:0};const n=window.__names.length;window.__names=[];return{type:'scratch',names:[],moved:n,folder:'FLOW scratch'}}
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(600);await p.click('#tabClip');await p.waitForTimeout(100);
await p.click('#tidyGo');await p.waitForTimeout(600);
console.log('calls:',await p.evaluate(()=>window.__calls.join(' ')));
console.log('confirm shown:',await p.evaluate(()=>window.__confirms[0].split('\n')[0]));
console.log('toast:',await p.textContent('#toast'));
await p.click('#tidyGo');await p.waitForTimeout(500);
console.log('2nd toast (nothing left):',await p.textContent('#toast'));
console.log(errs.length?'ERRORS '+errs.join('|'):'no errors');await b.close()})();

// Word bar Glow = NeoEditFX glow (Aiman 2026-11-18): select words like for a hook, press Glow -> those words become their
// own caption piece in the NeoEditFX "Glow Pop Up" preset, white or red from their colour (c.color); Glow again = off
// (back to FLOW Viral); recolour keeps the preset; glow only for white/red.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.addInitScript(()=>{window.flow={run:async()=>({type:'error',msg:'x'}),readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(500);
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
const r=await p.evaluate(()=>{
  const cap=(style,extra)=>Object.assign({id:0,text:'who are you',start:0,end:60,role:'Normal',style,words:[['who',0,15],['are',20,35],['you',40,55]]},extra||{});
  const tok=caps=>{const t=[];caps.forEach((c,ci)=>wsWords(c).forEach((w,wi)=>t.push({ci,wi})));return t};
  const run=(caps,a,b,kind,val)=>{const o=wsOp(caps,tok(caps),[a,b],kind,val,30,10);return o.err?o:o.caps};
  const g1=run([cap('FLOW Viral White')],1,1,'glow');
  const sel=g1.find(c=>c.text==='are');
  const red=run([cap('FLOW Viral Red')],0,2,'glow')[0];
  const off=run([cap('Glow Pop Up',{color:'white'})],0,2,'glow')[0];
  const yel=run([cap('Glow Pop Up',{color:'red'})],0,2,'color','yellow')[0];
  const rc=run([cap('Glow Pop Up',{color:'white'})],0,2,'color','red')[0];
  const grn=run([cap('FLOW Viral Green')],0,2,'glow');
  return {g1:g1.map(c=>[c.text,c.style,c.color||'']),sel:[sel.style,sel.color],red:[red.style,red.color],off:[off.style,off.color||''],yel:[yel.style,yel.color||''],rc:[rc.style,rc.color],grn:grn.err||''}});
ok(r.sel[0]==='Glow Pop Up'&&r.sel[1]==='white','picked words get the NeoEditFX glow preset, white: '+JSON.stringify(r.sel));
ok(r.g1.filter(x=>x[0]!=='are').every(x=>x[1]==='FLOW Viral White'&&!x[2]),'words around it keep their style: '+JSON.stringify(r.g1));
ok(r.red[0]==='Glow Pop Up'&&r.red[1]==='red','red words glow red: '+r.red);
ok(r.off[0]==='FLOW Viral White'&&!r.off[1],'Glow again = off, back to FLOW Viral White: '+r.off);
ok(r.yel[0]==='FLOW Viral Yellow'&&!r.yel[1],'yellow on a glow piece = no glow (only white/red glow): '+r.yel);
ok(r.rc[0]==='Glow Pop Up'&&r.rc[1]==='red','recolour keeps the preset: '+r.rc);
ok(/white and red/.test(r.grn),'green can\'t glow: '+r.grn);
ok(!errs.length,errs.join('\n'));
console.log('word glow neo ok');await b.close()})().catch(e=>{console.log('FAIL',e);process.exit(1)});

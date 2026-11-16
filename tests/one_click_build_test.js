// "Build captioned timeline" makes the captions AND builds in one click; style dropdowns show FLOW's own styles.
const { chromium } = require('playwright');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1180,height:1300}});
const errs=[];p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
await p.addInitScript(()=>{window.__calls=[];
 window.flow={run:async(c,a)=>{window.__calls.push(c);
   if(c==='status')return{type:'status',resolve:true,project:'P',timeline:'T1',key:'k1',cached:true,env:true};
   if(c==='analyze')return{type:'analyzed',key:'k1',timeline:'T1',cached:true,fps:25,start:90000,end:91000,cuts:[],words:[['hi',90000,90010]],proxy:null};
   if(c==='plan'&&a&&a.only_saved)return{type:'no_plan',key:a.key};
   if(c==='plan'){window.__plan=a;return{type:'planned',key:a.key,fps:25,start:90000,look:a.look,pill:null,hook:null,size:'medium',
     captions:[{text:'100K DOLLARS',start:90000,end:90020,role:'Number',style:'FLOW Viral Red',words:[]},{text:'OKAY',start:90030,end:90050,role:'Normal',style:'FLOW Viral White',words:[]}]}}
   if(c==='pvsource')return{type:'pvsource',key:'k1',path:'/x/pv.mp4',cached:true,fps:25,start:90000,end:91000};
   if(c==='textscan')return{type:'textscan',key:'k1',text:[{lo:.08,hi:.2,score:.3}],y:.45,moved:true,busy:false};
   if(c==='build'){window.__built=a;return{type:'built',timeline:'T1 FLOW v1',captions:2,verified:2,hook_layers:0,problems:[]}}
   return{type:'error',msg:'x'}},
  readJSON:async()=>null,writeJSON:async()=>true,mkdir:async()=>true,exists:async()=>true,pick:async()=>[],pathOf:f=>f.name,prefs:async o=>o||{},tools:async()=>'/x',onEvent:()=>{}}});
await p.goto('file://'+require('path').resolve(__dirname,'../plugin/index.html'));await p.waitForTimeout(700);await p.click('#tabClip');await p.waitForTimeout(100);
if(await p.$eval('#tblWrap',e=>e.style.display)!=='none'){console.log('FAIL: caption table must be folded by default');process.exit(1)}
await p.click('#tabClip');await p.click('#listView');   // List view opens it
if(await p.$eval('#tblWrap',e=>e.style.display)!=='block'){console.log('FAIL: List view must open the caption table');process.exit(1)}
const ok=(c,m)=>{if(!c){console.log('FAIL: '+m);process.exit(1)}};
ok((await p.textContent('#plan')).includes('Build captioned timeline'),'button label');
await p.click('#plan');await p.waitForTimeout(500);
const calls=await p.evaluate(()=>window.__calls.join(' '));
ok(/plan.*build/.test(calls),'one click must run plan then build: '+calls);
ok(await p.evaluate(()=>window.__plan.look)==='viral','viral look is the default');
const sel=await p.$$eval('#tbl select',s=>s.map(x=>x.value));
ok(sel[0]==='FLOW Viral Red'&&sel[1]==='FLOW Viral White','dropdowns must show the planned FLOW styles, got '+sel);
// edit a line and rebuild
await p.fill('#tbl tr:nth-child(2) input','OKAY THEN');await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__built.captions[1].text)==='OKAY THEN','rebuild uses the edited text');
ok(!errs.length,errs.join('|'));
// live preview: loaded after the plan, dot cycles colour, edits are marked as changed
ok((await p.evaluate(()=>window.__calls.join(' '))).includes('pvsource'),'live preview video requested');
ok(await p.evaluate(()=>window.__built===undefined)===false,'built');
await p.click('#tbl tr:nth-child(2) .dot');
ok(await p.evaluate(()=>window.__plan&&1),'plan kept');
ok(await p.$eval('#tbl tr:nth-child(2) select',e=>e.value)==='FLOW Viral Yellow','tap cycles white to yellow');
ok(await p.$eval('#chgInfo',e=>/changed/.test(e.textContent)),'change counter shown');
ok(await p.$eval('#tbl tr:nth-child(2)',e=>e.classList.contains('chg')),'changed row marked');
ok(await p.$eval('#lpStage',e=>e.offsetHeight>100),'preview stage visible');
ok(await p.$eval('#exGo',e=>e.closest('.card').style.display==='none'),'export card hidden (export is not part of FLOW)');
await p.evaluate(()=>{setListView(false);$('lpStage').scrollIntoView({block:'center'})});   // table clicks scrolled the column: bring the preview back for the drag
// framing: auto-placed before the first build, boxes drawn, drag + size slider move things
ok(await p.evaluate(()=>window.__calls.join(' ')).then(c=>/textscan.*build/.test(c)),'text scan runs before the first build');
ok(await p.evaluate(()=>window.__built.y)===0.45||await p.evaluate(()=>Math.abs(window.__built.y-0.45)<1e-6),'build gets the auto-placed height');
ok(await p.$$eval('#lpBoxes div',d=>d.length)===1,'existing-text box drawn');
const bb=await p.$eval('#lpStage',e=>{const r=e.getBoundingClientRect();return{x:r.x,y:r.y,w:r.width,h:r.height}});
await p.mouse.move(bb.x+bb.w/2,bb.y+bb.h*0.25);await p.mouse.down();await p.mouse.up();
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
const y2=await p.evaluate(()=>window.__built.y);
ok(Math.abs(y2-0.75)<0.04||Math.abs(y2-0.78)<0.001,'dragging the preview sets the height, got '+y2);
await p.mouse.move(bb.x+bb.w/2,bb.y+bb.h*0.5);await p.mouse.down();await p.mouse.up();
await p.$eval('#lpSize',e=>{e.value=130;e.dispatchEvent(new Event('input'))});
await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
ok(Math.abs(await p.evaluate(()=>window.__built.scale)-1.3)<1e-6,'size slider reaches the build');
await p.click('#lpReset');await p.evaluate(()=>document.getElementById('build').click());await p.waitForTimeout(300);
ok(await p.evaluate(()=>window.__built.y)===null&&await p.evaluate(()=>window.__built.scale)===1,'reset goes back to the style defaults');
ok(!errs.length,errs.join('|'));
// live preview uses the pack template's real font and size (it drew Poppins Black for everything, 2026-11-16)
const look=await p.evaluate(()=>{plan.fonts={'Minimal Word Slide Up':['Inter','SemiBold']};plan.base_size={'Minimal Word Slide Up':.2};plan.scale=1;
  plan.captions[0].style='Minimal Word Slide Up';plan.captions[0].mul=1;const v=$('lpVid');v.currentTime=0;lpFrame();const b=$('lpCap');
  return {fam:b.style.fontFamily,w:b.style.fontWeight,px:parseFloat(b.style.fontSize),stage:$('lpStage').clientWidth,sh:b.style.textShadow}});
ok(/Inter/.test(look.fam)&&look.w==='600','pack style previews in its template font: '+JSON.stringify(look));
ok(Math.abs(look.px-.2*look.stage)<1,'pack style previews at its template size: '+JSON.stringify(look));
ok(await p.evaluate(()=>{plan.captions[0].style='FLOW Viral White';lpFrame();return $('lpCap').style.fontFamily===''}),'FLOW styles keep their own look');
console.log('one-click build ok');await b.close()})();

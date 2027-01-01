'use strict';
const el=id=>document.getElementById(id);
const preset=[[28,17],[-20,14],[17,13],[26,16]];
const roadside=[[24,23],[27,19],[-24,30],[25,23]];
const surroundings=['bank','plant','tree','leaves','log','fence','chest','lid','guards','player'];
const role=['','双刃斥候','弓手','剑盾手','萨满','长矛兵','重盾锤卫'];
const pad=n=>String(n).padStart(2,'0');
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
const active=(b,v)=>b.setAttribute('aria-pressed',String(v));
const reduce=window.matchMedia('(prefers-reduced-motion: reduce)');
const panel=el('details'),canvas=el('world'),routes=el('routes');
let inspector,stage,model,index=-1,defaultWidth=1,frame,lidMotion,chosen,revision=0,custom=false;
let replay,mode='overview',targetLift=0,displayId=0;
const muted=new Set(),layerElements=[];
const groups=[
  ['地面',['base','tuft','bank','plant']],['玩家',['player']],['哥布林',['guards']],
  ['断篱',['fence']],['倒木',['log']],['树冠',['leaves']]
];
function boxDetail(){return mode==='detail'&&chosen===model.focus.length-1;}
function isolated(){return mode==='overview'||(mode==='detail'&&!boxDetail());}
const motionHide=['guards','player','chest','lid','log','tree','leaves','fence','plant','tuft'];
function omitted(){
  if(mode==='motion')return motionHide;
  if(isolated())return surroundings;
  if(mode==='aerial'||boxDetail())return ['leaves','guards','player'];
  return [];
}
const part=(tag,text,cls)=>{
  const e=document.createElement(tag);
  if(cls)e.className=cls;
  if(text)e.textContent=text;
  return e;
};
const icon=name=>{
  const e=document.createElementNS('http://www.w3.org/2000/svg','svg');
  const u=document.createElementNS(e.namespaceURI,'use');
  u.setAttribute('href','#'+name);e.append(u);return e;
};
const click=(key,cb)=>el(key).addEventListener('click',cb);
const action=(label,fn)=>{
  const b=part('button',label);b.type='button';b.addEventListener('click',fn);return b;
};

const CAMP_INDEX=SITES.length;
let forestLoad,residents=[],fromAbove=false;
async function loadGlade(){
  if(!window.CAMP_GLADE){
    forestLoad??=new Promise((resolve,reject)=>{
      const script=part('script');
      script.src='glade-data.js';
      script.onload=resolve;
      script.onerror=()=>{forestLoad=null;reject(Error('无法读取林间合景'));};
      document.head.append(script);
    });
    await forestLoad;
  }
  return window.CAMP_GLADE;
}
async function clearingCast(cast,glade){
  const make=async(id,key,frame,at,yaw)=>{
    const actor=await cast.load(id);
    return {...actor.pose(key,frame-1,at,yaw),id,key,local:frame-1};
  };
  const onSite=async(i,key,frame)=>{
    const seq=await cut(cast,i,'daily');
    const pose=seq.at(seq.locate(key,frame))[0];
    const [x,y,q]=glade.origins[i];
    const [a,b,h]=pose.position;
    const r=q*Math.PI/2,c=Math.round(Math.cos(r)),s=Math.round(Math.sin(r));
    pose.position=[x+c*(a+13)-s*(b-12),y+s*(a+13)+c*(b-12),h];
    pose.yaw+=q*90;
    return pose;
  };
  return Promise.all([
    onSite(0,'SlipIn',42),onSite(1,'Sight',21),onSite(2,'Tighten',28),
    make('Ashpike','Idle',12,[34,6,0],-27),make('Oakguard','Idle',6,[10,-22,0],-25),
    make('Lumi','Stand',1,[-19,-65,0],52)
  ]);
}
function placeGlade(){
  const trees=!muted.has('tree'),crew=!muted.has('crew');
  stage.hidden=trees?new Set():new Set(['tree','leaves']);
  stage.actors=crew?residents:residents.filter(a=>a.id==='Lumi');
  active(el('birdEye'),fromAbove);
  active(el('woods'),trees);
  active(el('crew'),crew);
  replay.focusCast();
}

// The actor timeline and cloth have separate clocks. Do not run or advance
// the cloth in an obscured view, an inactive layer or a paused shot.
let breeze=0,blowing=false,reverseWind=false,windStamp=0;
function stopWind(){
  cancelAnimationFrame(breeze);breeze=0;windStamp=0;
}
function visibleCloth(){
  return stage.wind&&!stage.hidden.has(stage.fabric.key)&&!document.hidden&&!el('sheetView').open
    &&(mode==='camp'||index===1&&mode!=='motion');
}
function syncWind(){
  stopWind();
  const live=visibleCloth()&&blowing;
  el('windControls').hidden=index!==1||mode==='motion';
  el('gladeBreeze').hidden=mode!=='camp';
  active(el('gladeBreeze'),!!live);
  el('gladeBreeze').title=live?'暂停风旗':'让风旗随风摆动';
  active(el('windToggle'),!!live);
  el('windToggle').textContent=live?'暂停':'试风';
  active(el('windFlip'),reverseWind);
  el('windFlip').textContent=reverseWind?'正向':'反向';
  if(!live)return;
  function tick(now){
    if(!visibleCloth()||!blowing)return;
    const dt=windStamp?(now-windStamp)*.001:0;
    if(dt>=(mode==='camp'?1/24:1/30)-.001||!windStamp){
      windStamp=now;
      if(stage.wind.advance(dt,mode==='camp'?.48:(reverseWind?-1:1)*el('windPower').value/100)){
        stage.needsShadow=true;draw();
      }
    }
    breeze=requestAnimationFrame(tick);
  }
  breeze=requestAnimationFrame(tick);
}
function showFlag(){
  if(index!==1)return;
  closeSheet();
  view('detail',model.focus.findIndex(v=>v[0]==='断枝风旗'));
}
function wireWind(){
  click('gladeBreeze',()=>{blowing=!blowing;syncWind();});
  click('flagTour',()=>choose(1,false).then(showFlag).catch(failure));
  click('windFocus',showFlag);
  const reveal=()=>{if(stage.hidden.has('banner'))setVisible(['banner','ties'],true);};
  click('windToggle',()=>{blowing=!(visibleCloth()&&blowing);reveal();syncWind();});
  click('windFlip',()=>{reverseWind=!reverseWind;blowing=true;reveal();syncWind();});
  el('windPower').oninput=e=>{
    e.target.nextElementSibling.textContent=e.target.value+'%';
    blowing=true;reveal();syncWind();
  };
  click('windReset',()=>{
    blowing=reverseWind=false;
    el('windPower').value=62;el('windPower').nextElementSibling.textContent='62%';
    stage.wind.reset();stage.needsShadow=true;reveal();syncWind();repaint();
  });
  el('sheetView').addEventListener('close',syncWind);
  document.addEventListener('visibilitychange',syncWind);
  addEventListener('pagehide',stopWind);
  addEventListener('pageshow',()=>{if(model)syncWind();});
}
function flagPins(){
  if(!stage.fabric||mode!=='detail'||model.focus[chosen][0]!=='断枝风旗'||stage.hidden.has('banner')||document.body.classList.contains('clean'))return;
  for(const [x,z,y] of stage.fabric.motion.pins){
    const [a,b]=stage.project(x+.5,y+.5,z+.5);
    const dot=document.createElementNS(routes.namespaceURI,'circle');
    for(const [k,v] of Object.entries({cx:a,cy:b,r:4.5,fill:'#ffcf86',stroke:'#26231b','stroke-width':2}))dot.setAttribute(k,v);
    routes.append(dot);
  }
}
function draw() {
  if(!model)return;
  stage.draw();
  const {width,w,h,pitch}=stage;
  const unit=w/width;
  const meter=[.1,.25,.5,1,2,5,10].find(v=>unit*10*v>=Math.min(48,.075*w))||10;
  el('meter').style.width=unit*10*meter+'px';
  document.querySelector('.scale span').textContent=meter<1?Math.round(100*meter)+' cm':meter+' m';
  el('percent').textContent=Math.round(100*defaultWidth/width)+'%';
  const [gx,gy]=isolated()?stage.project(-13,12,-6):stage.project(0,0,-8);
  const ground=el('ground');
  ground.style.left=gx+'px';ground.style.top=gy+'px';
  const shelter=index===0||index===3;
  ground.style.width=(isolated()?(shelter?68:52):120)*unit+'px';
  ground.style.height=(isolated()?(shelter?51:index===2?25:39):88)*unit*Math.sin(pitch*Math.PI/180)+'px';
  ground.hidden=stage.hidden.has('base')||stage.raw||mode==='detail';
  routes.replaceChildren();
  flagPins();
  if(mode==='aerial'&&!inspector.solo){
    const colors=['#fff5d8','#ffc253','#73ffde'];
    for(const [i,path] of model.paths.entries()) {
      const points=path.map(([x,y])=>stage.project(x+.5,y+.5,.45));
      for(const [color,line] of [['#16221bc0',7],[colors[i],3.3]]) {
        const p=document.createElementNS(routes.namespaceURI,'polyline');
        p.setAttribute('points',points.map(a=>a.join(',')).join(' '));
        p.setAttribute('stroke',color);p.setAttribute('stroke-width',line);
        routes.append(p);
      }
      for(const v of [points[0],points.at(-1)]) {
        const dot=document.createElementNS(routes.namespaceURI,'circle');
        dot.setAttribute('cx',v[0]);dot.setAttribute('cy',v[1]);dot.setAttribute('r',5);
        dot.setAttribute('fill',colors[i]);dot.setAttribute('stroke','#182221');routes.append(dot);
      }
    }
  }
}
function repaint(){
  if(!displayId)displayId=requestAnimationFrame(()=>{displayId=0;draw();});
}
function cancelView() { cancelAnimationFrame(frame);frame=0; }
function compute(view) {
  const a=stage.aspect;
  const padHeight=stage.h/Math.max(stage.h*.50,stage.h-(stage.h<455?77:115));
  const fitted=(yaw,pitch,skip)=>{
    const {dx,dy,target}=stage.bounds(yaw,pitch,skip);
    if(dx<=2||dy<=2)return stage.fit(yaw,pitch,1.1,new Set(omitted()));
    return {yaw,pitch,origin:target,width:Math.max(dx*1.075,dy*a*padHeight)};
  };
  if(view==='camp'){
    if(fromAbove)return {yaw:0,pitch:89.999,width:Math.max(232,172*stage.w/Math.max(stage.h*.69,stage.h-100)),origin:[0,0,14]};
    return {yaw:24,pitch:a<1?37:26,width:Math.max(222,124*a),origin:[0,0,a<.85?36:21]};
  }
  if(view==='motion')return replay.camera();
  if(view==='overview')return fitted(...preset[index],stage.hidden);
  if(view==='road'){
    // 把道路与站位放在视野中间。高树自然伸出画外，避免压小晾架。
    const skip=index===2?new Set([...stage.hidden,'leaves','tree']):stage.hidden;
    return fitted(...roadside[index],skip);
  }
  if(view==='aerial')return fitted(0,89.999,stage.hidden);
  const [,origin,yaw,pitch,size]=model.focus[chosen];
  return {yaw,pitch,origin,width:Math.max(size,size*.75*a*(stage.h<430?1.08:1))};
}
function animate(goal,instant=false){
  cancelView();
  const start={width:stage.width,yaw:stage.yaw,pitch:stage.pitch,origin:stage.origin};
  const delta=((goal.yaw-start.yaw)%360+540)%360-180;
  const time=performance.now();
  function step(t){
    const done=instant||reduce.matches?1:clamp((t-time)/285,0,1);
    const k=1-Math.pow(1-done,3),mix=(a,b)=>a+(b-a)*k;
    stage.pose({
      origin:goal.origin.map((v,i)=>mix(start.origin[i],v)),
      yaw:start.yaw+delta*k,pitch:mix(start.pitch,goal.pitch),width:mix(start.width,goal.width)
    });
    if(done===1&&mode!=='detail'&&mode!=='motion')stage.anchor(isolated()?[-13,12,11]:[0,0,11]);
    draw();
    frame=done<1?requestAnimationFrame(step):0;
  }
  step(time);
}
function emptyView(){
  return model.parts.every(g=>stage.hidden.has(g.key)||g.key.startsWith('guard')&&stage.hidden.has('guards'));
}
function syncLayers(){
  const skip=new Set(omitted());
  stage.hidden=new Set([...skip,...muted]);
  for(const [btn,list] of layerElements){
    btn.hidden=list.every(k=>skip.has(k));
    active(btn,!list.some(k=>muted.has(k)));
  }
  el('focuses').lastElementChild.hidden=isolated()||mode==='aerial';
  el('lid').hidden=isolated()||mode==='aerial';
  el('guards').textContent=isolated()?'切到「路边」可对比玩家与哥布林。':
    mode==='aerial'?'路线按宽 70 cm、高 1.9 m 核对。':'守卫　'+model.guards.map(a=>role[a[0]]).join('、');
  stage.needsShadow=true;
  syncWind();
}
function setVisible(keys,value){
  inspector.clear();
  for(const key of keys)value?muted.delete(key):muted.add(key);
  if(!value)hideOverlay();
  syncLayers();
  if(emptyView()){
    for(const key of keys)muted.delete(key);
    syncLayers();
  }
  repaint();
}
function hideOverlay(){
  el('hint').hidden=true;
}
function closeSheet() {
  panel.classList.remove('open');
  el('sheet').setAttribute('aria-expanded','false');
  panel.scrollTop=0;
}
function view(next,detail,instant=false) {
  if(!model||(next==='camp')!==(index===CAMP_INDEX))return;
  inspector.clear();
  custom=false;
  chosen=detail;
  const was=mode;
  mode=next;
  if(was==='motion'&&next!=='motion'&&replay.site>=0){
    replay.leave();delete document.body.dataset.motion;
  }
  const film=next==='motion',camp=next==='camp';
  if(!film)stage.windSample=null;
  document.body.classList.toggle('inCamp',camp);
  el('siteTools').hidden=camp;
  el('gladeTools').hidden=!camp;
  if(!film&&!camp)el('lumi').hidden=true;
  el('compare').textContent=film?'动作对照':'四款对照';
  el('details').hidden=film||camp;
  el('story').hidden=el('transport').hidden=!film;
  document.body.classList.toggle('inMotion',film);
  if(film) {
    muted.clear();
    if(replay.site!==index||was!=='motion')replay.ready=replay.enter(index).catch(failure);
    else {replay.zoomed=false;stage.section=false;replay.cameraIcon();}
  }
  const flagView=mode==='detail'&&model.focus[detail][0]==='断枝风旗';
  panel.classList.toggle('flag-view',flagView);
  const hash=camp?'#camp':'#'+(index+1)+(film?'-motion':flagView?'-flag':'');
  if(flagView&&was!=='detail'&&!reduce.matches)blowing=true;
  if(location.hash!==hash){try{history.replaceState(null,'',hash);}catch(_){}}
  if(mode==='aerial')for(const key of ['base','tuft','bank','plant'])muted.delete(key);
  if(mode==='detail')muted.clear();
  if(camp){placeGlade();syncWind();stage.needsShadow=true;}
  else{
    syncLayers();
    if(emptyView()){
      muted.clear();syncLayers();
    }
  }
  for(const key of ['overview','motion','road','aerial'])active(el(key),next===key);
  [...el('focuses').children].forEach((b,i)=>active(b,i===detail));
  document.querySelector('.legend').hidden=mode!=='aerial';
  el('hint').hidden=mode!=='detail';
  if(mode==='detail')el('hint').textContent=model.focus[detail][5];
  inspector.view(flagView);
  stage.resize();
  const goal=compute(next);
  if(next!=='detail')defaultWidth=goal.width;
  animate(goal,instant);
}
function toggleLid(open,instant=false){
  cancelAnimationFrame(lidMotion);
  targetLift=open?1:0;
  active(el('lid'),open);
  active(el('cellLid'),open);
  el('cellLid').textContent=open?'合盖':'开盖';
  el('lid').querySelector('span').textContent=open?'合上木箱':'打开木箱';
  const time=performance.now(),from=stage.lift;
  const tick=t=>{
    const k=instant||reduce.matches?1:clamp((t-time)/420,0,1);
    stage.lift=from+(targetLift-from)*(.5-.5*Math.cos(Math.PI*k));
    stage.needsShadow=true;
    repaint();
    if(k<1)lidMotion=requestAnimationFrame(tick);
  };
  tick(time);
}
function toggleRaw(on){
  stage.raw=on;
  el('raw').querySelector('span').textContent=on?'体素原色':'自然光';
  active(el('raw'),on);repaint();
}
function restore(){
  inspector.clear();
  muted.clear();syncLayers();
  if(mode==='detail')repaint();else view(mode);
}
function reset(){
  fromAbove=false;
  muted.clear();toggleRaw(false);toggleLid(false,true);
  view(mode==='motion'||mode==='camp'?mode:'overview');
}
async function choose(id,keepView=true,force){
  if(id<0||id>CAMP_INDEX)return;
  const whole=id===CAMP_INDEX;
  stopWind();
  inspector.clear();
  ++stage.epoch;
  const token=++revision;
  const previous=mode;
  if(replay.site>=0){replay.leave();delete document.body.dataset.motion;}
  cancelView();cancelAnimationFrame(lidMotion);
  closeSheet();
  document.body.dataset.ready='0';
  el('loading').textContent=whole?'正在展开林间营地…':'正在展开建筑…';
  el('loading').hidden=false;
  let data=SITES[id],cast=[];
  if(whole){
    [data]=await Promise.all([loadGlade(),Rehearsal.loadBank()]);
    if(token!==revision)return;
    cast=await clearingCast(replay.actors,data);
    if(token!==revision)return;
  }
  if(!await stage.load(data)||token!==revision)return;
  model=stage.data;
  index=id;
  blowing=(id===1||whole)&&!reduce.matches;
  reverseWind=false;
  el('windPower').value=62;el('windPower').nextElementSibling.textContent='62%';
  stage.sun=whole?stage.axes(-52,35):stage.axes(-32,52);
  stage.resize();
  for(const btn of el('sites').children)active(btn,Number(btn.dataset.site)===id);
  residents=cast;
  muted.clear();
  fromAbove=false;
  if(whole){
    layerElements.length=0;
    el('focuses').replaceChildren();
    el('parts').replaceChildren();
    toggleLid(false,true);
    toggleRaw(false);
    view('camp',undefined,true);
    el('loading').hidden=true;
    document.title='林边营地 · 棘帽哥布林';
    document.body.dataset.ready='1';
    return;
  }
  const [x,y]=model.box;
  model={...model,focus:[...model.focus,
    ['老旧木箱',[x,y,8],index===1?-23:31,39,46,'盖板绕后沿铰轴转动，完全打开时为 94°。',['guards']]]};
  el('name').textContent=model.title;
  el('subtitle').textContent=model.subtitle;
  el('serial').textContent='营地 '+pad(id+1)+' / '+pad(SITES.length);
  el('size').textContent=model.size.map(n=>(n/10).toFixed(1)).join(' × ')+' m';
  el('focuses').replaceChildren(...model.focus.map(([name],i)=>{
    const btn=action('',()=>{ closeSheet();view('detail',i); });
    btn.append(part('span',pad(i+1),'index'),part('span',name),icon('focus'));
    return btn;
  }));
  layerElements.length=0;
  el('parts').replaceChildren();
  const components=Object.entries(model.layers).map(([key,label])=>[label,[key]]);
  for(const [label,list] of [...components,...groups]){
    if(!list.some(k=>k==='guards'||model.parts.some(g=>g.key===k)))continue;
    const button=action(label,()=>{
      const on=list.some(k=>muted.has(k));
      setVisible(list,on);
    });
    active(button,true);layerElements.push([button,list]);el('parts').append(button);
  }
  toggleLid(false,true);
  toggleRaw(false);
  view(force??(keepView&&['motion','road','aerial'].includes(previous)?previous:'overview'),undefined,true);
  el('loading').hidden=true;
  document.title=model.title+' · 棘帽营地';
  document.body.dataset.ready='1';

}
function manual(){
  custom=true;cancelView();hideOverlay();
  if(inspector.solo)return;
  if(mode==='camp'&&fromAbove){fromAbove=false;active(el('birdEye'),false);}
  for(const id of ['overview','road'])active(el(id),false);
  for(const b of el('focuses').children)active(b,false);
}
function pan(dx,dy) {
  const [r,v]=stage.axes(stage.yaw,stage.pitch);
  stage.origin=stage.origin.map((q,i)=>q+stage.width*(v[i]*dy-r[i]*dx)/stage.w);
}
function zoom(ratio,x=stage.w/2,y=stage.h/2){
  manual();
  const old=stage.width;
  stage.width=clamp(old/ratio,Math.min(11,defaultWidth/15),Math.max(defaultWidth*2.4,260));
  pan((stage.w/2-x)*(old/stage.width-1),(stage.h/2-y)*(old/stage.width-1));
  repaint();
}
function orbit(dx,dy){
  stage.yaw-=dx*220/canvas.clientWidth;
  stage.pitch=clamp(stage.pitch+dy*170/canvas.clientHeight,1,89.999);
}
function failure(e){
  console.error(e);
  el('loading').textContent='预览暂时无法显示。'+e.message;
  el('loading').hidden=false;
}
function bind(){
  wireWind();
  inspector=mountCampInspector();
  const pointers=new Map();
  let dragging=false;
  function locate(e){const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top];}
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  canvas.addEventListener('pointerdown',e=>{
    if(!model)return;
    canvas.setPointerCapture(e.pointerId);
    dragging=pointers.size>0;
    pointers.set(e.pointerId,locate(e));
    cancelView();
  });
  canvas.addEventListener('pointermove',e=>{
    if(!pointers.has(e.pointerId))return;
    const old=pointers.get(e.pointerId),now=locate(e);
    const dx=now[0]-old[0],dy=now[1]-old[1];
    if(!dx&&!dy||!dragging&&Math.hypot(dx,dy)<(e.pointerType==='touch'?8:4))return;
    dragging=true;
    manual();
    if(pointers.size===2) {
      const other=[...pointers].find(p=>p[0]!==e.pointerId)[1];
      const distance=where=>Math.hypot(other[0]-where[0],other[1]-where[1]);
      if(distance(old)>2&&distance(now)>2)zoom(distance(now)/distance(old),(other[0]+old[0])/2,(other[1]+old[1])/2);
      pan(dx/2,dy/2);
    }else if(e.shiftKey||e.buttons===2||e.buttons===4||mode==='aerial'&&!inspector.solo)pan(dx,dy);
    else orbit(dx,dy);
    pointers.set(e.pointerId,now);repaint();
  });
  for(const event of ['pointercancel','lostpointercapture','pointerup'])
    canvas.addEventListener(event,e=>pointers.delete(e.pointerId));
  canvas.addEventListener('wheel',e=>{
    e.preventDefault();
    const unit=e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1;
    zoom(Math.exp(-clamp(e.deltaY*unit,-180,180)*.0016),...locate(e));
  },{passive:false});
  canvas.addEventListener('dblclick',reset);
  window.addEventListener('keydown',e=>{
    if(e.ctrlKey||e.metaKey||e.altKey||el('sheetView').open)return;
    if(mode==='motion'&&e.target.tagName!=='INPUT'&&e.target.tagName!=='BUTTON'){
      if(e.key===' '){e.preventDefault();replay.toggle();return;}
      if(e.key===','||e.key==='.'){e.preventDefault();replay.seek(replay.f+(e.key===','?-1:1));return;}
    }
    if(/^[1-4]$/.test(e.key))choose(Number(e.key)-1).catch(failure);
    else if(e.key==='0'||e.key==='Home')reset();
    else if(e.key==='+'||e.key==='=')zoom(1.2);
    else if(e.key==='-')zoom(1/1.2);
    else if(e.key==='Escape'){closeSheet();if(document.body.classList.contains('clean'))el('present').click();else reset();}
    else if(e.key.startsWith('Arrow')&&e.target===canvas){
      e.preventDefault();manual();
      const dx=e.key==='ArrowLeft'?20:e.key==='ArrowRight'?-20:0;
      const dy=e.key==='ArrowUp'?20:e.key==='ArrowDown'?-20:0;
      if(e.shiftKey||mode==='aerial'&&!inspector.solo)pan(dx,dy);else orbit(dx,dy);
      repaint();
    }
  });
  for(const k of ['overview','motion','road','aerial'])click(k,()=>{closeSheet();view(k);});
  click('sheet',()=>{
    const open=panel.classList.toggle('open');
    el('sheet').setAttribute('aria-expanded',String(open));
  });
  click('restore',restore);
  click('lid',()=>{
    if(!el('cellLid').hidden){el('cellLid').click();return;}
    const slot=model.focus.findIndex(v=>v[0]==='老旧木箱');
    if(mode!=='detail'||chosen!==slot) {closeSheet();view('detail',slot);}
    toggleLid(!targetLift);
  });
  click('raw',()=>toggleRaw(!stage.raw));
  click('present',()=>{
    const clean=document.body.classList.toggle('clean');
    active(el('present'),clean);
  });
  if(!document.fullscreenEnabled)el('fullscreen').hidden=true;
  else click('fullscreen',async()=>{
    if(document.fullscreenElement)await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  });
  click('reset',reset);
  click('percent',()=>zoom(stage.width/defaultWidth));
  click('minus',()=>zoom(1/1.24));click('plus',()=>zoom(1.24));
  click('compare',()=>{replay.pause();compareAll().catch(failure);});
  click('sameScale',()=>compareAll(el('grid').dataset.kind!=='scale').catch(failure));
  click('closeCompare',()=>el('sheetView').close());
  el('camp').dataset.site=CAMP_INDEX;
  click('camp',()=>choose(CAMP_INDEX).catch(failure));
  click('birdEye',()=>{fromAbove=!fromAbove;view('camp');});
  for(const [id,key] of [['woods','tree'],['crew','crew']])click(id,()=>{
    inspector.clear();
    if(muted.has(key))muted.delete(key);else muted.add(key);
    placeGlade();repaint();
  });
  click('tour',()=>choose(0,false,'motion').catch(failure));
  for(const [i,site] of SITES.entries()){
    const b=action('',()=>choose(i).catch(failure));
    b.dataset.site=i;
    b.append(part('b',pad(i+1)),part('span',site.title));
    el('sites').append(b);
  }
  const fromHash=()=>clamp(parseInt(location.hash.slice(1),10)||1,1,SITES.length)-1;
  const loadAddress=()=>{
    if(!location.hash||location.hash==='#camp'){
      choose(CAMP_INDEX).catch(failure);
      return;
    }
    const scale=location.hash==='#shelters';
    const next=scale||location.hash.endsWith('-motion')?'motion':'overview';
    const flag=location.hash==='#2-flag';
    choose(fromHash(),true,next).then(()=>flag?showFlag():scale&&compareAll(true)).catch(failure);
  };
  addEventListener('hashchange',loadAddress);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)replay.pause();});
  addEventListener('pagehide',()=>replay.pause());
  new ResizeObserver(()=>{
    inspector.resize();stage.resize();
    if(!model)return;
    defaultWidth=compute(mode==='detail'?(isolated()?'overview':'road'):mode).width;
    if(custom)repaint();else animate(compute(mode),true);
  }).observe(canvas);
  loadAddress();
}

const stills=[
  ['锤卫接哨，斥候侧身进棚','SlipIn',49,19,10,117,[-21,3,22]],
  ['弓手逐级踩上独木梯','ClimbUp',85,-23,10,124,[-11,2,26]],
  ['萨满持杖，单手收紧腰绳','Tighten',41,65,16,81,[-8,6,16.5]],
  ['长矛兵守口，斥候蜷身小睡','Curl',27,-16,7,109,[-10,3,22]]
];
// 两座棚用相同的正交宽度、仰俯角与玩家站姿，左右镜像取景让出门口。
// 这里的角色和标尺只在对照图中出现，场景与动作的世界尺寸不变。
const shelterShots=new Map([
  [0,{clip:'SlipIn',frame:47,side:1,x:31}],
  [3,{clip:'Settle',frame:25,side:-1,x:-55}]
]);
function markPlayer(tile,shot,at,side){
  const point=h=>shot.project(at[0],at[1],h);
  const [x,head]=point(17),foot=point(0)[1];
  const line=part('span','','ruler'),label=part('span','玩家 1.70 m','heightLabel');
  const percent=y=>(1+87*y/shot.h)+'%';
  line.style.top=percent(head);
  line.style.left=100*(x/shot.w+side*8.5/shot.width)+'%';
  line.style.height=87*(foot-head)/shot.h+'%';
  label.style.left=clamp(x*100/shot.w+side*3.5,12,88)+'%';
  label.style.top=percent(head-shot.w*2/shot.width);
  tile.append(line,label);
}
let sheetVersion=0;
async function compareAll(scale=false){
  const dialog=el('sheetView'),grid=el('grid');
  stopWind();
  const film=scale||mode==='motion',kind=scale?'scale':film?'motion':'still';
  if(!dialog.open)dialog.showModal();
  if(grid.dataset.kind===kind&&grid.dataset.ready==='1')return;
  const token=++sheetVersion;
  grid.dataset.kind=kind;grid.dataset.ready='0';
  grid.replaceChildren();dialog.scrollTop=0;
  const toggle=el('sameScale');
  active(toggle,scale);
  toggle.textContent=scale?(mode==='motion'?'动作对照':'四款对照'):'两棚同尺';
  toggle.title=scale?'返回'+toggle.textContent:'用同一把标尺比较两座棚和玩家';
  el('compareTitle').textContent=scale?'营棚同尺对照':film?'棘帽哥布林 · 营地动作':'棘帽哥布林营地';
  dialog.querySelector('.sheethead span').textContent=scale?'相同视距与比例，选一座继续看动作':film?'选一处，从这个动作继续看':'选一处打开三维模型';
  if(film)await Rehearsal.loadBank();
  if(token!==sheetVersion)return;
  const buffer=part('canvas');
  buffer.width=1344;buffer.height=716;
  const shot=new Stage(buffer);
  shot.w=buffer.width;shot.h=buffer.height;
  shot.aspect=shot.w/shot.h;
  shot.cache=stage.cache;
  const actors=film?new CampActors(shot):null;
  const frames=[];
  const openTile=async i=>{
    dialog.close();
    await choose(i,false,film?'motion':'overview');
    if(film){
      await replay.ready;
      if(index===i&&replay.branch==='daily'&&mode==='motion')replay.seek(frames[i]);
    }
  };
  const ids=scale?[...shelterShots.keys()]:[...SITES.keys()];
  const tiles=new Map();
  for(const i of ids){
    const entry=SITES[i];
    const tile=action('',()=>openTile(i).catch(failure));
    tile.disabled=true;
    const front=part('canvas');front.width=buffer.width;front.height=buffer.height;
    const cap=part('figcaption');
    const dimensions=entry.size.map((n,j)=>'宽深高'[j]+' '+(n/10).toFixed(1)).join(' × ')+' m';
    cap.append(part('b',pad(i+1)),part('strong',entry.title),part('span',scale?dimensions:film?stills[i][0]:entry.subtitle));
    tile.append(front,cap);grid.append(tile);
    tiles.set(i,front);
  }
  try{
    for(const [i,front] of tiles){
      await shot.load(SITES[i]);
      if(token!==sheetVersion)return;
      if(film){
        const [,clip,frame,yaw,pitch,width,origin]=stills[i];
        const seq=await cut(actors,i,'daily');
        if(token!==sheetVersion)return;
        const ref=scale?shelterShots.get(i):null;
        frames[i]=seq.locate(ref?.clip??clip,ref?.frame??frame);
        shot.hidden=new Set(motionHide);
        shot.actors=seq.at(frames[i]).filter(a=>scale||a.id!=='Lumi');
        shot.onlyLead=i===2;
        const pull=shot.actors.find(a=>a.key==='Tighten');
        shot.cord=pull?CAMP_MARKS.pull[pull.local]:null;
        if(scale){
          const player=shot.actors.find(a=>a.id==='Lumi');
          player.position=[ref.x,-11,0];player.yaw=-16*ref.side;
          shot.pose({yaw:8*ref.side,pitch:8,width:118,origin:[-14,3,22]});
          markPlayer(front.parentNode,shot,player.position,ref.side);
        }else shot.pose({yaw,pitch,width,origin});
      }else{
        shot.hidden=new Set(surroundings);
        const [yaw,pitch]=preset[i];
        shot.pose(shot.fit(yaw,pitch,1.105));
      }
      shot.draw();
      front.getContext('2d').drawImage(buffer,0,0);
      front.parentNode.disabled=false;
    }
    if(token===sheetVersion)grid.dataset.ready='1';
  }finally{
    shot.gl.getExtension('WEBGL_lose_context')?.loseContext();
  }
}
try{
  stage=new Stage(canvas);
  replay=new Rehearsal(stage);
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();replay.pause();el('loading').hidden=false;el('loading').textContent='显示设备已暂停，正在等待恢复…';});
  canvas.addEventListener('webglcontextrestored',()=>{replay.dispose();stage=new Stage(canvas);replay=new Rehearsal(stage);choose(Math.max(0,index)).catch(failure);});
  bind();
}catch(e){failure(e);}

'use strict';
const el=k=>document.getElementById(k);
const many=q=>[...document.querySelectorAll(q)];
const pressed=(b,yes)=>b.setAttribute('aria-pressed',String(yes));
const setText=(id,text)=>el(id).textContent=text;
const pins=many('.pin'),bench=new Bench();
const parts=KIT.kinds,lookup=(kind,wood=timber)=>KIT.models[wood+'_'+kind];
const summaries={
  drive_shaft:'两端同轴相接，轴身保留木种',
  pinion:'8 齿，轮缘啮合时反向转动',
  spur_gear:'12 齿，带动小齿轮时两圈换三圈',
  angle_drive:'两根轴在箱体内转过直角',
  rope_pulley:'每次装一只。到「绕绳试装」连接两轮',
  flywheel:'木辐、石芯和铁箍随轴转动',
  shaft_brake:'红柄下压，闸瓦夹住转鼓',
  hand_crank:'握木柄施力，后端接轴',
  water_wheel:'束起叶板和轮毂，安装后展开成双圈水车',
  wide_water_wheel:'加宽叶板，仍由轮心向两侧接轴',
  piston_pump:'曲轴带动活塞，左下取水，右上排水'
};
let mode='parts',kind='water_wheel',waterKind=kind,timber='spruce';
let yaw=.54,pitch=.26,zoom=1,panX=0,panY=0,common=false,play=false,braked=false;
let angle=0,direction=1,previous=null,pending=0,thumbsNeeded=true;
const canvas=Scene.canvas;
const duo=()=>mode==='parts'?[lookup(kind).item,lookup(kind).placed]:[lookup(waterKind).reference,lookup(waterKind).placed];
const cm=m=>m.size.map(s=>s*m.mm/10).join(' × ')+' cm';
function caption(){
  many('[data-mode]').forEach(b=>pressed(b,b.dataset.mode===mode));
  many('[data-wood]').forEach(b=>{
    const full=mode==='join'&&bench.complete;
    b.disabled=full;pressed(b,!full&&b.dataset.wood===timber);
  });
  many('[data-kind]').forEach(b=>pressed(b,b.dataset.kind===kind));
  many('[data-wheel]').forEach(b=>pressed(b,b.dataset.wheel===waterKind));
  const assembling=mode==='join';
  el('studio').classList.toggle('joining',assembling);
  el('bench').hidden=el('assembly').hidden=!assembling;
  el('displays').hidden=assembling;
  el('scale').hidden=el('rack').hidden=mode!=='parts';
  el('water').hidden=mode!=='size';
  el('brake').hidden=mode!=='parts'||kind!=='shaft_brake';
  el('reverse').hidden=mode==='parts'&&kind!=='hand_crank';
  pressed(el('scale'),common);pressed(el('reverse'),direction<0);
  pressed(el('play'),play);setText('play',play?'暂停':'试转');
  pressed(el('brake'),braked);setText('brake',braked?'松闸':'合闸');
  el('play').disabled=mode==='parts'&&kind==='shaft_brake'&&braked;
  if(assembling){
    const b=bench;
    const [goal,note]=b.goal;
    setText('goal',goal);setText('note',note);
    el('assembly').classList.toggle('blocked',b.blocked&&b.preview);
    setText('heading','两轴试装');
    setText('detail',b.connected?'已接好，试转查看转向':b.preview?'预览中，尚未用绳':'先放部件，再用绳连接');
    const d=(b.track.distance/10).toFixed(2);
    const path=(b.track.length/10).toFixed(2);
    setText('span','轴距 '+d+' 米'+(b.connected||b.preview?'　平面绳长约 '+path+' 米':''));
    for(const [i,btn] of pins.entries()){
      const status=b.connected?(i===0?'主动轮':'从动轮'):!b.wood[i]?'装绳轮':
        b.first===i?'起点':b.preview?'接到这里':b.armed?'从这里起绳':'拆'+(b.wood[i]==='spruce'?'云杉':'白桦')+'轮';
      btn.textContent=(i?'乙　':'甲　')+status;
      btn.classList.toggle('selected',b.first===i);
      btn.classList.toggle('next',!b.wood[i]||b.armed&&b.first!==i);
      btn.disabled=b.connected;
    }
    el('take').disabled=!b.complete||b.connected;
    setText('take',b.armed?'已拿绳子':'拿绳子');pressed(el('take'),b.armed);
    el('cancel').disabled=!b.armed;el('cut').disabled=!b.connected;
    el('block').disabled=b.connected;
    setText('block',b.blocked?'移开障碍':'模拟遮挡');pressed(el('block'),b.blocked);
    for(const id of ['gap','rise']){
      el(id).disabled=b.connected;
      document.querySelector('output[for="'+id+'"]').textContent=(+el(id).value/10).toFixed(1)+' m';
    }
    for(const btn of many('[data-wrap]')){
      btn.disabled=b.connected;pressed(btn,btn.dataset.wrap===b.wrap);
    }
    setText('tips','左键旋转　右键平移　R 切换绕法　Esc 取消');
  }else{
    const [a,b]=duo();
    const type=mode==='parts'?kind:waterKind;
    setText('heading',lookup(type).title);
    setText('leftSize',cm(a));setText('rightSize',cm(b));
    if(mode==='parts'){
      setText('detail',summaries[type]);
      setText('left','物品');setText('leftInfo','5 cm 格');
      setText('right','安装');setText('rightInfo','10 cm 格');
      setText('tips',(common?'同一比例':'分别取景')+'　左键旋转　右键平移　滚轮或双指缩放　双击复位');
    }else{
      setText('left','现有转子');setText('leftInfo','直径 1.6 米');
      setText('right','待接入');setText('rightInfo','直径 3.6 米');
      setText('detail','同一比例，直径为原来的 2.25 倍');
      setText('waterSpec','12 片木叶　叶宽 '+(type==='water_wheel'?'0.8':'1.4')+' 米　整周净空半径至少 1.84 米');
      setText('tips','尺寸含两端轴头　左键旋转　右键平移　滚轮或双指缩放');
    }
  }
  request();
}
function centerView(){panX=panY=0;zoom=1}
function camera(){
  yaw=mode==='join'?.23:.54;pitch=mode==='join'?.16:.26;centerView();
}
function tab(next){
  if(mode==='join')bench.cancel();
  mode=next;play=mode==='join'&&bench.connected;
  if(mode==='parts')thumbsNeeded=true;
  if(mode==='size'&&kind.endsWith('water_wheel'))waterKind=kind;
  angle=0;direction=1;braked=false;previous=null;
  camera();caption();
}
function choose(k){
  kind=k;angle=0;direction=1;braked=false;centerView();
  if(kind.endsWith('water_wheel'))waterKind=kind;
  caption();
}
for(const key of parts){
  const btn=document.createElement('button');
  btn.dataset.kind=key;btn.title=summaries[key];
  btn.append(document.createElement('canvas'),lookup(key).title.slice(2));
  btn.onclick=()=>choose(key);
  el('rack').append(btn);
}
for(const btn of many('[data-mode]'))btn.onclick=()=>tab(btn.dataset.mode);
for(const btn of many('[data-wood]'))btn.onclick=()=>{
  timber=btn.dataset.wood;thumbsNeeded=true;caption();
};
for(const btn of many('[data-wheel]'))btn.onclick=()=>{waterKind=btn.dataset.wheel;caption()};
el('scale').onclick=()=>{common=!common;centerView();caption()};
el('play').onclick=()=>{play=!play;previous=null;caption()};
el('brake').onclick=()=>{braked=!braked;play=!braked;caption()};
el('reverse').onclick=()=>{direction*=-1;caption()};
el('front').onclick=()=>{yaw=pitch=0;centerView();request()};
el('side').onclick=()=>{yaw=mode==='join'?1.12:Math.PI/2;pitch=0;centerView();request()};
el('reset').onclick=()=>{camera();request()};
for(const btn of many('[data-wrap]'))btn.onclick=()=>{bench.setWrap(btn.dataset.wrap);caption()};
function end(i){
  const before=bench.connected;
  bench.end(i,timber);
  if(!before&&bench.connected)play=true;
  caption();
}
pins.forEach((btn,i)=>btn.onclick=()=>end(i));
el('take').onclick=()=>{bench.take();caption()};
el('cancel').onclick=()=>{bench.cancel();caption()};
el('cut').onclick=()=>{bench.untie();caption()};
el('block').onclick=()=>{bench.blocked=!bench.blocked;caption()};
el('gap').oninput=el('rise').oninput=()=>{bench.setLayout(+el('gap').value,+el('rise').value);caption()};
window.addEventListener('keydown',e=>{
  if(mode!=='join'||bench.connected||e.ctrlKey||e.metaKey||e.altKey||e.repeat)return;
  if(e.key==='Escape')bench.cancel();
  else if(e.key.toLowerCase()==='r')bench.setWrap(bench.wrap==='open'?'crossed':'open');
  else return;
  caption();
});

// A straight strand uses the natural cord colours of FoundryModels.Piece(Casting.Rope).
const cord=[1,.91,.76,1.28].map(gain=>({data:btoa(String.fromCharCode(0,0,0,
  ...[178,138,83].map(c=>Math.round(c*gain)),0))}));
const hits=[];
function drawAssembly(w,h){
  const b=bench,t=b.track,half=t.gap*.5,rise=t.rise*.5;
  const s=zoom*Math.min((w-18)/(t.gap+14),(h-122)/(Math.abs(t.rise)+13));
  const view=Scene.view((.5+panX)*w,(.5+panY)*h+8,w,h,s/100,yaw,pitch);
  for(let i=0;i<2;i++){
    const side=i===0?-1:1;
    const x=side*half,y=side*rise;
    view.model(lookup('drive_shaft',i?'birch':'spruce').placed,b.phase[i],[x,y,8]);
    if(b.wood[i]){
      const colour=b.first===i?[1,.73,.30,.16]:undefined;
      view.model(lookup('rope_pulley',b.wood[i]).placed,b.phase[i],[x,y,0],false,colour);
    }
    const uv=view.project([100*x,100*y,b.wood[i]?0:400]);
    hits[i]=[...uv,Math.max(20,s*(b.wood[i]?4.5:3))];
    const btn=pins[i];
    const left=Math.min(w-btn.offsetWidth/2-3,Math.max(btn.offsetWidth/2+3,uv[0]))+'px';
    const top=Math.min(h-49,Math.max(83,uv[1]+s*(b.wood[i]?4.6:3.2)+19))+'px';
    if(btn.style.left!==left)btn.style.left=left;
    if(btn.style.top!==top)btn.style.top=top;
  }
  if(b.preview||b.connected){
    const tint=b.connected?undefined:b.blocked?[1,.21,.13,.76]:[.28,1,.78,.66];
    for(let i=0;i<t.count;i++){
      const [x,y,z,a]=t.point(i*t.length/t.count-b.phase[0]*t.radius);
      const c=Math.cos(a)*.5,sn=Math.sin(a)*.5;
      const ink=cord[i%13===0?3:i%3];
      view.draw(ink,100,[x-c+sn,y-c-sn,z-.5],Scene.roll(a),tint);
    }
  }
}
function drawPair(w,h){
  const pair=duo(), column=window.innerWidth<=550, margin=column?27:w<630?57:46;
  const sw=column?w:w/2,sh=column?h/2:h;
  const scales=pair.map((m,i)=>Scene.frame(m,sw*.875,sh-2*margin,yaw,pitch,
    (i===1||mode==='size')&&(play||angle!==0)&&m.layers.every(l=>l.motion==='roll')));
  if(common||mode==='size')scales.fill(Math.min(...scales));
  for(const [i,m] of pair.entries()){
    const view=Scene.view(((column?0:i)+.5+panX)*sw,((column?i:0)+.5+panY)*sh+3,w,h,scales[i]*zoom,yaw,pitch);
    const a=i===0&&mode==='parts'?0:angle;
    const center=Scene.center(m);
    if(m===lookup('hand_crank').placed)center[0]=0;
    view.model(m,a,center,braked);
  }
}
function request(){
  if(!pending&&!document.hidden)pending=requestAnimationFrame(render);
}
function render(now){
  pending=0;
  const dt=previous===null?0:Math.min(.1,(now-previous)/1000);
  previous=play?now:null;
  if(play){
    const step=dt*direction;
    if(mode==='join')bench.advance(step*1.9);
    else angle+=step*((mode==='size'||kind.endsWith('water_wheel')) ? .45 : 1.55);
  }
  if(thumbsNeeded&&mode==='parts'){
    many('[data-kind]').forEach(b=>Scene.thumb(lookup(b.dataset.kind).placed,b.firstChild));
    thumbsNeeded=false;
  }
  const w=canvas.clientWidth,h=canvas.clientHeight;
  Scene.begin(w,h,Math.min(2,window.devicePixelRatio||1));
  if(mode==='join')drawAssembly(w,h);else drawPair(w,h);
  if(play)request();
}
const fingers=new Map();
let moved=false,downSide=-1;
function pick(e){
  const r=canvas.getBoundingClientRect();
  return hits.findIndex(([x,y,d])=>Math.hypot(x-e.clientX+r.left,y-e.clientY+r.top)<d);
}
const distance=()=>{const [a,b]=fingers.values();return Math.max(1,Math.hypot(a.x-b.x,a.y-b.y))};
const limit=(x,max)=>Math.max(-max,Math.min(max,x));
function scale(r){zoom=Math.max(.4,Math.min(4.5,zoom*r));request()}
canvas.oncontextmenu=e=>e.preventDefault();
canvas.onpointerdown=e=>{
  if(fingers.size>=2||e.button>2)return;
  canvas.setPointerCapture(e.pointerId);
  const pan=e.button!==0||e.shiftKey;
  fingers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan});
  moved=fingers.size!==1;downSide=mode==='join'&&!pan?pick(e):-1;
};
canvas.onpointermove=e=>{
  const old=fingers.get(e.pointerId);
  if(!old){
    canvas.style.cursor=mode==='join'&&pick(e)>=0?'pointer':'grab';return;
  }
  const dx=e.clientX-old.x,dy=e.clientY-old.y;
  if(!moved&&Math.hypot(dx,dy)<(e.pointerType==='touch'?8:4))return;
  const w=canvas.clientWidth/(mode!=='join'&&window.innerWidth>550?2:1);
  const h=canvas.clientHeight/(mode!=='join'&&window.innerWidth<=550?2:1);
  const d=fingers.size===2?distance():0;
  moved=true;
  old.x=e.clientX;old.y=e.clientY;
  if(d||old.pan){
    panX=limit(panX+dx/w/fingers.size,zoom/2);
    panY=limit(panY+dy/h/fingers.size,zoom/2);
  }else{
    yaw-=dx/w*220*Math.PI/180;
    pitch=limit(pitch+dy/h*170*Math.PI/180,Math.PI/2);
  }
  if(d)scale(distance()/d);else request();
};
canvas.onpointerup=e=>{
  if(fingers.delete(e.pointerId)&&!moved&&mode==='join'&&downSide>=0&&pick(e)===downSide)end(downSide);
};
canvas.onpointercancel=canvas.onlostpointercapture=e=>{if(fingers.delete(e.pointerId))moved=true};
canvas.onwheel=e=>{
  e.preventDefault();
  const unit=e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1;
  scale(Math.exp(-limit(e.deltaY*unit,180)*.0016));
};
canvas.ondblclick=()=>{camera();request()};
document.addEventListener('visibilitychange',()=>{previous=null;request()});
new ResizeObserver(()=>{thumbsNeeded=true;request()}).observe(el('studio'));
const entry=location.hash.slice(1);
tab(['join','size'].includes(entry)?entry:'parts');

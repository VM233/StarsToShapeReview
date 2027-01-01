'use strict';
const $=id=>document.getElementById(id),cv=$('water'),gl=cv.getContext('webgl2',{antialias:true,alpha:true});
if(!gl)throw Error('需要 WebGL 2');
const {PI,sin,cos,max,min,hypot}=Math,clamp=(v,a,b)=>min(b,max(a,v)),add=(p,q,s=1)=>p.map((v,i)=>v+s*q[i]),mul=(p,s)=>p.map(v=>v*s),unit=p=>mul(p,1/(hypot(...p)||1)),cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
const step=(a,b,t)=>{const s=clamp((t-a)/(b-a),0,1);return s*s*(3-2*s)};
// Distances in metres, lap time in seconds. The small fish share a route.
const smallRoute={period:20,radius:3.8,depth:1.55,spacing:.82,hook:.47,beats:35};
const routes={
 small:smallRoute,
 large:{period:26,radius:5.7,depth:1.98,spacing:1.36,hook:.75,beats:33},
 king:{period:30,radius:6.3,depth:2.2,spacing:1.48,hook:.8,beats:31},
 neon:smallRoute,
 golden:smallRoute,
 goldenLarge:{...smallRoute,hook:.75}
};
const route=school.map(m=>routes[m.id]);
const bite=6.1,release=bite+3.2,up=[0,1,0],I=[[1,0,0],up,[0,0,1]];
const plop=new Audio('../../../Assets/GameResources/Resources/WorldAudio/Bite1.wav');
plop.preload='auto';plop.volume=.54;plop.preservesPitch=false;
const audioRow=document.createElement('div'),meter=document.createElement('span'),soundKey=document.createElement('button');
audioRow.style.cssText='width:100%;align-items:center;gap:10px;flex-wrap:wrap';
meter.style.cssText='height:9px;flex:1;min-width:88px;border-radius:5px';
audioRow.append(soundKey,meter);$('jump').after(audioRow);
let audible=true;
function renderSound(){
 audioRow.style.display=mode===2?'flex':'none';
 const span=plop.duration||.636,p=route[k].period,l=bite/p*100,r=(bite+span)/p*100;
 soundKey.textContent=(audible?'浮漂下沉':'静音')+' · 367–'+Math.ceil((bite+span)*60)+' 帧';
 soundKey.setAttribute('aria-pressed',String(audible));soundKey.title=audible?'静音':'开启声音并重播';
 meter.style.background='linear-gradient(90deg,#ffffff22 '+l+'%,#facf89 '+l+'% '+r+'%,#ffffff22 '+r+'%)';
}
function listen(before){
 if(!run||!audible||mode!==2||document.hidden||now<bite||now>=bite+(plop.duration||.636)){plop.pause();return}
 if(before<bite||plop.paused&&!plop.ended){
  plop.currentTime=now-bite;plop.playbackRate=+$('rate').value;
  plop.play().catch(e=>{if(e.name!=='AbortError'){audible=false;renderSound();soundKey.textContent='点此有声重看'}})
 }
}
plop.onloadedmetadata=renderSound;
soundKey.onclick=()=>{audible=!audible;if(audible)$('jump').click();else plop.pause();renderSound()};
$('rate').onchange=()=>{plop.playbackRate=+$('rate').value};
document.addEventListener('visibilitychange',()=>{if(document.hidden){run=false;update()}});
let wide=false,k=0,mode=0,now=0,yaw=0,tilt=.14,zoom=1,run=true;
function free(i,t){
 const a=(t-4.5)*2*PI/route[k].period,beat=2*a+i*2.4,pulse=sin(4*a+i*.91),ang=a+[-.34,.46,.02,-.43,.28][i]+.055*sin(beat)+.043*pulse;
 const r=(route[k].radius+(i-2)*route[k].spacing)*(1-.034*(1-pulse));
 return [r*sin(ang),-route[k].depth+.18*(sin(beat)+(i%3-1)*.45),r*.87*cos(ang)];
}
function bob(t){
 const age=max(0,t-1),p=free(2,4.5);
 return [p[0]+school[k].dims[0]*.025+.17*(1-Math.exp(-age*.45)),.021*sin(age*3.6)+.012*sin(age*6.1)-(t>=bite&&t<=release?(.10+.055*sin((t-bite)*7))*step(bite,bite+.16,t)*(1-step(release-.2,release,t)):0),p[2]];
}
// The bait is suspended below the float. Use the lip, not the body's centre.
function feeding(t){
 const m=school[k],p=bob(t);
 return [p[0]-m.dims[0]*.025,p[1]-route[k].hook-(m.mouth+.5-m.dims[1]/2)*.05,p[2]];
}
// Travel along the same lane, slowing at the float. The previous straight
// chord cut through the inner lanes on the return. Both seam speeds match.
function visit(t){
 if(t<bite){
  const u=(t-1.65)/(bite-1.65);
  return 1.65+4.45*u*(1-u)*(1-u)+2.85*u*u*(3-2*u);
 }
 if(t<=release)return 4.5;
 const u=(t-release)/(route[k].period-release);
 return 4.5+(route[k].period-4.5)*u*u*(3-2*u)-(route[k].period-release)*u*u*(1-u);
}
function point(i,t){
 if(mode!==2||i!==2||t<1.65||t>route[k].period)return free(i,t);
 const reach=step(1.65,bite,t)*(1-step(release,13.4,t)),p=free(2,visit(t));
 return add(p,add(feeding(t),free(2,4.5),-1),reach);
}
function pose(i,t){
 const p=point(i,t),v=mul(add(point(i,t+.002),point(i,t-.002),-1),250),reach=mode===2&&i===2?step(3.9,bite,t)*(1-step(release,11.2,t)):0;
 const x=unit(add(mul(v,1-reach),[1,0,0],reach*.47)),z=unit(cross(x,up)),y=cross(z,x);
 return {p,v,mat:[x,y,z],freq:(2*PI*route[k].beats*t/route[k].period+i*1.7),power:1-.61*reach};
}
const program=gl.createProgram();
for(const [type,src] of [[gl.VERTEX_SHADER,`#version 300 es
layout(location=0)in vec3 pos;layout(location=1)in vec3 rgb;
uniform mat3 axes,view;uniform vec3 at,center,scale;uniform vec4 tail;uniform float fade;
out vec4 color;
void main(){
 vec3 p=pos;
 float weight=clamp((.20-p.x/max(.01,tail.x))*1.34,0.,1.);
 p.z+=tail.x*tail.z*weight*weight*sin(tail.y-5.*weight);
 vec3 q=(at-center+axes*p)*view;
 gl_Position=vec4(q*scale,1.);color=vec4(rgb,fade);
}`],[gl.FRAGMENT_SHADER,`#version 300 es
precision highp float; in vec4 color;out vec4 pixel;void main(){pixel=color;}`]]){
 const sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));gl.attachShader(program,sh)
}
gl.linkProgram(program);gl.useProgram(program);
if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
const U=Object.fromEntries('axes view at center scale tail fade'.split(' ').map(n=>[n,gl.getUniformLocation(program,n)]));
gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
function mesh(data,type=gl.TRIANGLES){
 const vao=gl.createVertexArray(),buf=gl.createBuffer();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);
 gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.STATIC_DRAW);
 for(let j=0;j<2;j++){gl.enableVertexAttribArray(j);gl.vertexAttribPointer(j,3,gl.FLOAT,false,24,j*12)}
 return {vao,type,n:data.length/6,buf}
}
function draw(obj,p=[0,0,0],mat=I,alpha=1,len=0,phase=0,power=1){
 gl.uniformMatrix3fv(U.axes,false,mat.flat());gl.uniform3fv(U.at,p);gl.uniform1f(U.fade,alpha);gl.uniform4f(U.tail,len,phase,.123*power,0);
 gl.bindVertexArray(obj.vao);gl.drawArrays(obj.type,0,obj.n)
}
function box(d,center,size,col,skip=()=>false){
 for(let a=0;a<3;a++)for(let sign of [-1,1]){
  if(skip(a,sign))continue;
  const light=[.78,.93,.62,1.14,.89,1][a*2+(sign+1)/2],color=col.map(v=>v*light);
  for(const b of [0,1,3,0,3,2]){
   const v=[...center],j=(a+1)%3,l=(a+2)%3;
   v[a]+=sign*size[a]*.5;v[j]+=((b&1)-.5)*size[j];v[l]+=((b>>1)-.5)*size[l];d.push(...v,...color)
  }
 }
}
for(const m of school){
 const raw=Uint8Array.from(atob(m.points),ch=>ch.charCodeAt(0)),verts=[],all=new Set();
 for(let j=0;j<raw.length;j+=6)all.add(raw.slice(j,j+3).join());
 if(all.size!==m.count)throw Error('重复格');
 for(let j=0;j<raw.length;j+=6){
  const a=Array.from(raw.slice(j,j+3)),pos=a.map((x,l)=>(x+.5-m.dims[l]/2)*.05);
  box(verts,pos,[.05,.05,.05],Array.from(raw.slice(j+3,j+6),x=>x/255),(l,s)=>{const b=[...a];b[l]+=s;return all.has(b.join())})
 }
 m.mesh=mesh(verts)
}
// Procedural float from FishingLine.shader, with a fine leader to the hook depth.
const floats=[];
for(const [w,h,y,c] of [[.055,.13,-.095,[.27,.16,.08]],[.105,.062,-.019,[.93,.83,.63]],[.105,.062,.037,[.87,.19,.075]],[.048,.11,.114,[.96,.68,.22]]])box(floats,[0,y,0],[w,h,w],c);
const cork=mesh(floats),hooks=school.map((m,i)=>{const d=[],h=route[i].hook;box(d,[0,-h+.016,0],[.032,.032,.032],[1,.74,.34]);box(d,[0,-(h+.14)/2,0],[.006,h-.14,.006],[.85,.97,.97]);return mesh(d)});
const tracks=school.map((m,j)=>{k=j;return Array.from({length:5},(_,i)=>{const d=[];for(let s=0;s<=250;s++)d.push(...free(i,route[k].period*s/250),...(i===2?[1,.84,.48]:[.55,.86,.87]));return mesh(d,gl.LINE_STRIP)})});
const initial=school.findIndex(m=>'#'+m.id===location.hash);
k=initial<0?0:initial;
const grid=[];
for(let x=-14;x<=14;x++)for(let sign of [-1,1])grid.push(x,-4,sign*14,.55,.88,.92);
for(let z=-14;z<=14;z++)for(let sign of [-1,1])grid.push(sign*14,-4,z,.55,.88,.92);
const floor=mesh(grid,gl.LINES),ripples=mesh(Array.from({length:81},(_,i)=>[cos(i*PI/40),0,sin(i*PI/40),.78,1,.99]).flat(),gl.LINE_STRIP);
function paint(){
 const dpr=min(devicePixelRatio,2),width=Math.round(cv.clientWidth*dpr),height=Math.round(cv.clientHeight*dpr);
 if(width!==cv.width||height!==cv.height){cv.width=width;cv.height=height}
 if(!height||!width)return;
 gl.viewport(0,0,width,height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const overview=mode===1||(mode===2&&wide);
 const own=pose(2,now),angle=yaw+(overview?0:Math.atan2(-own.mat[0][2],own.mat[0][0]));
 const right=[cos(angle),0,-sin(angle)],out=[sin(angle)*cos(tilt),sin(tilt),cos(angle)*cos(tilt)],view=[right,cross(out,right),out];
 const m=school[k],length=m.dims[0]*.05,span=(overview?(route[k].radius+3.6)*2.1:length*(mode===2?2.55:1.73))/zoom;
 // Keep the full dorsal and pelvic fins in frame for deep-bodied fish.
 const vertical=overview?span*.88:max(span*(mode===2?.72:.57),m.dims[1]*.05*1.4+(mode===2?.52:0));
 const px=min(width/span,height/vertical);
 gl.uniform3f(U.scale,2*px/width,2*px/height,-.028);
 gl.uniformMatrix3fv(U.view,false,view.flat());gl.uniform3fv(U.center,overview?[0,-route[k].depth,0]:add(own.p,up,mode===2?.26:0));
 gl.depthMask(false);draw(floor,undefined,I,.155);
 if(overview)tracks[k].forEach((v,i)=>draw(v,undefined,I,i===2?.95:.35));
 gl.depthMask(true);
 for(const i of (overview?[0,1,3,4,2]:[2])){
  const o=pose(i,now);draw(m.mesh,o.p,o.mat,1,length,o.freq,o.power)
 }
 if(mode===2&&now>=1&&now<release+1.1){
  const p=bob(now);p[1]+=max(0,1.62-now)*2+max(0,now-release)*2;
  draw(cork,p);draw(hooks[k],p);
  if(now<release+.3)for(let j=0;j<2;j++){const r=.085+((now*.4+j*.2)%.4);draw(ripples,[p[0],0,p[2]],I.map(v=>mul(v,r)),.5-r)}
 }
 $('phase').textContent=mode===2?now<1?'巡游':now<1.65?'落漂':now<bite?'趋饵':now<release?'咬钩':now<13.4?'脱钩回游':'归群':mode===1?'五尾鱼群':'跟随游动';
 $('tag').textContent=mode===1?'俯视轨迹 · 亮线为趋饵成员':m.title+'　/　'+(mode===2?'浮漂与唇端':'侧面跟随');
 $('readout').textContent='中心深度 '+(-own.p[1]).toFixed(2)+' m　·　游速 '+hypot(...own.v).toFixed(2)+' m/s';
 $('time').textContent=now.toFixed(2)+' s';$('seek').value=now;
 meter.style.boxShadow=now>=bite&&now<bite+(plop.duration||.636)?'0 0 0 1px #facf89':'none';
 $('time').title='第 '+(1+Math.floor(now*60))+' 帧 · 60 fps';
 const metres=overview?2:.25;$('scale').style.width=px*metres/dpr+'px';$('scale').textContent=metres===2?'2 m':'25 cm'
}
function reset(){yaw=0;zoom=1;tilt=mode===1||mode===2&&wide?1.29:mode===2?.10:.16}
$('wide').onclick=()=>{wide=!wide;reset();update()};
function update(){
 plop.pause();renderSound();
 $('wide').hidden=mode!==2;$('wide').textContent=wide?'看唇端':'看全群';
 for(const [group,index] of [['species',k],['modes',mode]])[...$(group).children].forEach((b,i)=>b.setAttribute('aria-pressed',i===index));
 $('size').textContent=school[k].dims.map(v=>v*5).join(' × ')+' cm　·　'+school[k].count+' 格';
 $('seek').max=route[k].period;$('play').textContent=run?'暂停':'播放';paint()
}
for(const [id,names] of [['species',school.map(m=>m.title)],['modes',['近看游动','鱼群轨迹','趋饵与回游']]])names.forEach((name,j)=>{
 const b=document.createElement('button');b.textContent=name;$(id).append(b);b.onclick=()=>{if(id==='species')k=j;else {mode=j;wide=false}now=0;run=true;reset();update()}
});
$('reset').onclick=()=>{reset();paint()};$('jump').onclick=()=>{mode=2;wide=false;now=5.2;run=true;reset();update()};$('play').onclick=()=>{run=!run;update()};
$('seek').oninput=e=>{run=false;now=+e.target.value;update()};
addEventListener('keydown',e=>{if(e.target.matches('select,input'))return;if(e.code==='Space')$('play').click();else if(e.key.startsWith('Arrow')){run=false;now=clamp(now+(e.key==='ArrowRight'?1:-1)/60,0,route[k].period);update()}else return;e.preventDefault()});
const fingers=new Map(),gap=()=>hypot(...add(...[...fingers.values()],-1));
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);fingers.set(e.pointerId,[e.clientX,e.clientY])};
cv.onpointermove=e=>{
 const last=fingers.get(e.pointerId);if(!last)return;
 const before=fingers.size===2?gap():0;fingers.set(e.pointerId,[e.clientX,e.clientY]);
 if(before)zoom=clamp(zoom*gap()/before,.5,3);
 else {yaw-=(e.clientX-last[0])*.009;tilt=clamp(tilt+(e.clientY-last[1])*.008,-1.54,1.54)}
 paint()
};
cv.onlostpointercapture=e=>fingers.delete(e.pointerId);cv.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-e.deltaY*.001),.5,3);paint()};
let prev=performance.now();function frame(ts){if(run){const before=now;now=(now+max(0,ts-prev)*.001*+$('rate').value)%route[k].period;listen(before);paint()}prev=ts;requestAnimationFrame(frame)}
update();requestAnimationFrame(frame);

'use strict';
(()=>{
  const $=id=>document.getElementById(id);
  const {frames,fps,dig,leap,land,release,contact,duration}=frostData;
  const canvas=$('scene'),camera=$('camera'),seek=$('seek'),audio=$('audio'),play=$('play');
  const fx=$('fx'),sound=$('sound'),speed=$('speed'),end=contact+duration*fps;
  let draw;
  try {draw=frostScene(canvas,frostData)}
  catch(e){$('issue').textContent=e.message;return}
  let angle=[0,0],zoom=1,k=0,raf,playing=false;
  const enabled=b=>b.getAttribute('aria-pressed')==='true';
  const host=location.protocol==='file:'?null:new URL(location.href).origin;
  const send=data=>{if(host&&parent!==window)parent.postMessage(data,host)};
  function report(){
    send({type:'motion-preview',file:'Animations/FrostBomb.mp4',
      frame:playing||camera.value==='item'?null:k+1});
  }
  const marks=[
    [dig,'砸地'],[19,'拔冰'],[34,'后仰'],[release,'扑砸'],[land,'撑地'],
    [contact,'炸裂'],[contact+8,'破冰'],[contact+fps,'霜场'],[contact+fps*2+9,'冰浪'],[end-5,'消融']
  ];
  const cue=document.createElement('span');
  cue.id='cue';
  for(const [value,name] of marks){
    const button=document.createElement('button');
    button.textContent=name+' '+(value+1);
    button.onclick=()=>{
      if(camera.value==='item'||['burst','slope','rift'].includes(camera.value)&&value<contact||camera.value==='hand'&&value>=contact){
        camera.value='track';reset();
      }
      locate(value);
    };
    $('marks').append(button);
  }
  $('marks').append(cue);
  function paint(){
    draw(k,camera.value,angle,zoom,enabled(fx));
    seek.value=k;
    $('time').textContent=(k+1)+' / '+frames+' 帧';
    seek.setAttribute('aria-valuetext',$('time').textContent);
    const item=camera.value==='item';
    cue.textContent=item?'5 厘米格　半透明蓝冰':k<dig?'抬拳':k<15?'拳下裂冰':k<28?'双手拔冰':
      k<leap?'后仰蓄力':k<release?'跃起前扑':k<land?'双手砸出':k<contact?'双拳撑地':
      k<contact+fps?'碎冰炸开':k<end?'寒霜脉冲 '+(1+Math.floor((k-contact)/fps))+' / '+duration:'霜场已散';
    $('cues').textContent=item?'':frostData.cues.filter(([a,b])=>a<=k+1&&k+1<=b)
      .map(([a,b,name])=>name+' '+a+'–'+b+' 帧').join('　');
    for(const [i,node] of Array.from($('marks').querySelectorAll('button')).entries())
      node.setAttribute('aria-pressed',String(!item&&k===marks[i][0]));
  }
  function pause(){
    playing=false;audio.pause();cancelAnimationFrame(raf);
    play.textContent=k===frames-1?'重播':'播放';
    report();
  }
  function tick(){
    if(!playing)return;
    const frame=Math.min(frames-1,Math.floor(audio.currentTime*fps+1e-5));
    if(frame!==k){k=frame;paint()}
    raf=requestAnimationFrame(tick);
  }
  function locate(frame){
    k=Math.max(0,Math.min(frames-1,frame));
    pause();audio.currentTime=k/fps;paint();
  }
  play.onclick=async()=>{
    if(playing){pause();return}
    if(camera.value==='item'){camera.value='track';reset()}
    if(k===frames-1)locate(0);
    playing=true;play.textContent='暂停';report();
    try{
      await audio.play();
      if(playing){cancelAnimationFrame(raf);tick()}
    }catch(error){
      if(error.name!=='AbortError'){$('issue').textContent=error.message;pause()}
    }
  };
  audio.onended=()=>{k=frames-1;pause();paint()};
  audio.onerror=()=>{$('issue').textContent='未能读取原片声轨，请检查 Animations/FrostBomb.mp4。';pause()};
  audio.onpause=()=>{if(audio.paused&&playing)pause()};
  speed.onchange=()=>{audio.playbackRate=parseFloat(speed.value)};
  seek.max=frames-1;
  seek.oninput=()=>locate(+seek.value);
  $('prev').onclick=()=>locate(k-1);
  $('next').onclick=()=>locate(k+1);
  sound.onclick=()=>{audio.muted=enabled(sound);sound.setAttribute('aria-pressed',String(!audio.muted))};
  fx.onclick=()=>{fx.setAttribute('aria-pressed',String(!enabled(fx)));paint()};
  function reset(){
    angle=[0,0];zoom=1;paint();report();
    send(camera.value==='item'?{type:'model-selection',file:'Models/FrostBomb.vox',name:'霜冻炸弹'}
                             :{type:'model-selection',file:null});
  }
  $('reset').onclick=reset;
  camera.onchange=()=>{
    if(camera.value==='item')pause();
    if(['burst','slope','rift'].includes(camera.value)&&k<contact-8)locate(contact+fps+5);
    if(camera.value==='hand'&&k>=contact)locate(34);
    reset();
  };
  const move=(x,y,s)=>{
    angle[0]-=x;angle[1]=Math.max(-.45,Math.min(1.32,angle[1]+y));
    zoom=Math.max(.45,Math.min(4.5,zoom*s));
    paint();
  };
  const fingers=new Map();
  function span(){
    const [a,b]=fingers.values();
    return Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY);
  }
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId);fingers.set(e.pointerId,e);
  };
  canvas.onlostpointercapture=e=>fingers.delete(e.pointerId);
  canvas.onpointermove=e=>{
    const was=fingers.get(e.pointerId);
    if(!was)return;
    const distance=fingers.size===2?span():0;
    fingers.set(e.pointerId,e);
    if(distance>0)move(0,0,span()/distance);
    else if(fingers.size===1)move((e.clientX-was.clientX)*.009,(e.clientY-was.clientY)*.008,1);
  };
  canvas.addEventListener('wheel',e=>{e.preventDefault();move(0,0,Math.exp(-e.deltaY*.001))},{passive:false});
  canvas.onkeydown=e=>{
    const args={ArrowRight:[.15,0,1],ArrowLeft:[-.15,0,1],ArrowDown:[0,-.12,1],
      ArrowUp:[0,.12,1],'+':[0,0,1.2],'-':[0,0,1/1.2]}[e.key];
    if(args){e.preventDefault();move(...args)}
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
  window.addEventListener('pagehide',pause);
  report();
  new ResizeObserver(()=>{
    const scale=Math.min(devicePixelRatio,1920/canvas.clientWidth,1080/canvas.clientHeight);
    canvas.width=Math.max(1,Math.round(canvas.clientWidth*scale));
    canvas.height=Math.max(1,Math.round(canvas.clientHeight*scale));
    paint();
  }).observe(canvas);
})();

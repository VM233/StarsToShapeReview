'use strict';
// The same marks as animation-audio.json, scheduled on the audio clock. Scrubbing is silent.
class FoleyPlayer {
  constructor(){
    this.sources=new Set();
    this.buffers=new Map();
    this.on=true;
  }
  stop(){
    for(const source of this.sources){
      source.onended=null;
      source.stop();
      source.disconnect();
    }
    this.sources.clear();
  }
  async ready(events){
    if(!this.on||!events.length)return;
    const ctx=this.ctx??=new AudioContext();
    const resume=ctx.resume();
    for(const {sound} of events)if(!this.buffers.has(sound)){
      const data=CAMP_FOLEY[sound].data;
      const arr=Uint8Array.fromBase64?Uint8Array.fromBase64(data):Uint8Array.from(atob(data),c=>c.charCodeAt(0));
      this.buffers.set(sound,ctx.decodeAudioData(arr.buffer));
    }
    await Promise.all([resume,...this.buffers.values()]);
  }
  async queue(events,base,now,speed,valid){
    const ctx=this.ctx;
    if(!this.on||!ctx||ctx.state!=='running')return;
    for(const c of events){
      if(c.until<=base)continue;
      const buffer=await this.buffers.get(c.sound);
      if(!valid())return;
      const sound=ctx.createBufferSource(),gain=ctx.createGain();
      sound.buffer=buffer;
      sound.playbackRate.value=c.rate*speed;
      gain.gain.value=c.gain;
      const time=now+(c.at-base)/(speed*CAMP_MARKS.fps);
      const offset=Math.max(0,ctx.currentTime-time)*c.rate*speed;
      if(offset>=buffer.duration)continue;
      sound.connect(gain);gain.connect(ctx.destination);
      sound.onended=()=>{this.sources.delete(sound);sound.disconnect();gain.disconnect();};
      this.sources.add(sound);
      sound.start(Math.max(ctx.currentTime,time),offset);
      sound.stop(now+(c.until-base)/(speed*CAMP_MARKS.fps));
    }
  }
}

class Rehearsal {
  // 行为、全营和同尺对照共用一套角色与动作。
  static async loadBank(){
    if(!window.CAMP_MOVES){
      if(!Rehearsal.pending)Rehearsal.pending=new Promise((resolve,reject)=>{
        const lib=document.createElement('script');
        lib.src='camp-motion.js';lib.onload=resolve;
        lib.onerror=()=>{Rehearsal.pending=null;reject(Error('没有读取到营地动作包'));};
        document.head.append(lib);
      });
      await Rehearsal.pending;
    }
  }
  constructor(stage){
    this.stage=stage;
    this.actors=new CampActors(stage);
    this.audio=new FoleyPlayer();
    this.f=0;this.tick=0;this.turn=0;
    this.speed=1;this.loop=false;this.zoomed=false;
    this.player=true;
    this.links=[];
    this.listen();
  }
  listen(){
    const add=(key,fn)=>{const b=el(key);b.addEventListener('click',fn);this.links.push(()=>b.removeEventListener('click',fn));};
    add('lumi',()=>{
      this.player=!this.player;
      this.focusCast();repaint();
    });
    add('play',()=>this.toggle());
    add('prevFrame',()=>this.seek(this.f-1));
    add('nextFrame',()=>this.seek(this.f+1));
    add('sound',()=>{
      this.audio.on=!this.audio.on;
      this.soundIcon();
      if(this.playing)this.play();
    });
    add('rate',()=>{
      this.speed=this.speed===1?.5:this.speed===.5?.25:this.speed===.25?1.5:1;
      el('rate').textContent=this.speed+'×';
      if(this.playing)this.play();
    });
    add('repeat',()=>{this.loop=!this.loop;active(el('repeat'),this.loop);});
    const focus=(inside,near)=>{
      this.stage.section=inside;
      this.zoomed=near;
      this.cameraIcon();
      custom=false;
      const shot=this.camera();
      defaultWidth=shot.width;
      animate(shot);
    };
    add('inside',()=>focus(!this.stage.section,false));
    add('closeUp',()=>focus(false,!this.zoomed));
    const scroll=()=>this.seek(+el('seek').value);
    el('seek').addEventListener('input',scroll);
    this.links.push(()=>el('seek').removeEventListener('input',scroll));
    this.soundIcon();
  }
  dispose(){
    this.leave();
    this.links.forEach(fn=>fn());
    this.audio.ctx?.close();
  }
  camera(){
    const entry=['withdraw','lost','fight'].includes(this.branch);
    const hut=index===0||index===3;
    const loss=index===1?
      (this.zoomed?[13,14,80,52,[-26,-5,16]]:[13,18,108,69,[-23,-7,16]]):
      (this.zoomed?[48,18,74,44,[28,3,12]]:hut?[26,16,131,69,[7,1,19]]:[29,18,123,64,[9,1,14]]);
    const encounter=this.branch==='lost'?loss:index===1?
      (this.zoomed?[18,39,90,61,[-8,-6,16]]:[16,38,116,71,[-3,-7,16]]):
      hut?(this.zoomed?[14,15,76,46,[10+approachShift[index],-10,11]]:[-12,16,119,70,[-1,-5,18]]):
      (this.zoomed?[19,16,62,39,[8,-10,10]]:[-14,20,104,61,[-3,-7,14]]);
    const [yaw,pitch,w,h,origin]=entry?encounter:this.stage.section?
      [index===0?25:-25,38,113,66,[index===0?-19:-13,9,11]]:
      scenes[index][this.zoomed?'close':'wide'];
    const free=Math.max(this.stage.h*.54,this.stage.h-(this.stage.h<415?84:128));
    return {yaw,pitch,width:Math.max(w,h*this.stage.w/free),origin};
  }
  focusCast(){
    // The second actor continues to act and sound in a close-up, but can no longer obscure the wrist.
    this.stage.onlyLead=this.site===2&&this.zoomed&&!['withdraw','lost','fight'].includes(this.branch);
    this.stage.noPlayer=!this.player||this.stage.section;
    active(el('lumi'),this.player);
    el('lumi').hidden=mode!=='camp'&&(mode!=='motion'||this.branch==='noise'||this.stage.onlyLead||this.stage.section);
    this.stage.needsShadow=true;
  }
  cameraIcon(){
    const btn=el('inside');
    btn.hidden=!this.stage.data.parts.some(g=>g.section)||['withdraw','lost','fight'].includes(this.branch);
    if(btn.hidden&&this.stage.section){
      this.stage.section=false;
      custom=false;
    }
    active(btn,this.stage.section);
    btn.textContent=this.stage.section?'看外观':'看棚内';
    this.focusCast();
    active(el('closeUp'),this.zoomed);
    el('closeUp').lastElementChild.textContent=this.zoomed?'看全景':'看近景';
  }
  soundIcon(){
    active(el('sound'),this.audio.on);
    el('sound').replaceChildren(icon(this.audio.on?'soundMark':'muteMark'));
    el('sound').title=this.audio.on?'关闭声音':'开启声音';
  }
  setPlay(on){
    this.playing=on;
    const text=on?'暂停':this.seq&&this.f===this.seq.total-1?'重播':'播放';
    el('play').replaceChildren(icon(on?'pauseMark':'playMark'),part('span',text));
    el('play').setAttribute('aria-label',text);
  }
  pause(){
    ++this.tick;
    this.audio.stop();
    cancelAnimationFrame(this.raf);
    this.setPlay(false);
  }
  leave(){
    ++this.turn;
    this.pause();
    this.stage.actors=[];
    this.stage.cord=null;
    this.stage.obstacle(null);
    this.stage.trunk=null;
    el('lumi').hidden=true;
    this.stage.onlyLead=false;
    this.stage.section=false;
    this.stage.needsShadow=true;
    this.seq=null;
    this.site=-1;
  }
  seek(f){
    if(!this.seq)return;
    this.pause();
    this.paint(clamp(f,0,this.seq.total-1));
    this.setPlay(false);
  }
  toggle(){
    if(!this.seq)return;
    if(this.playing)this.pause();else this.play();
  }
  async play(){
    if(!this.seq)return;
    this.pause();
    const id=this.tick;
    if(this.f===this.seq.total-1)this.paint(0);
    const {audio,speed,seq}=this;
    this.setPlay(true);
    try{await audio.ready(seq.cues);}
    catch(e){
      audio.on=false;this.soundIcon();
      el('sound').title='声音加载失败，点击重试';
      console.warn('声音未启用',e);
    }
    if(id!==this.tick)return;
    const clock=audio.on&&audio.ctx?.state==='running'?()=>audio.ctx.currentTime:()=>performance.now()/1000;
    const start=clock(),base=this.f;
    audio.queue(seq.cues,base,start,speed,()=>this.tick===id);
    const update=()=>{
      if(this.tick!==id)return;
      const f=base+Math.floor((clock()-start)*CAMP_MARKS.fps*speed);
      if(f>=seq.total){
        this.paint(seq.total-1);this.pause();
        if(this.loop){this.paint(0);this.play();}
        return;
      }
      if(f!==this.f)this.paint(f);
      this.raf=requestAnimationFrame(update);
    };
    this.raf=requestAnimationFrame(update);
  }
  async enter(site){
    const info=scenes[site];
    this.zoomed=false;this.site=site;this.branch='daily';this.cameraIcon();
    el('sceneTitle').firstElementChild.textContent=info.title;
    const labels=[info.clear,info.blocked,'只闻脚步','越界后退','视线被挡','继续深入'];
    el('cases').replaceChildren(...labels.map((text,i)=>{
      const button=action(text,()=>this.select(scenarios[i],this.playing).catch(failure));
      button.dataset.case=scenarios[i];
      return button;
    }));
    el('story').scrollTop=0;
    await this.select('daily',false);
  }
  async select(branch,resume){
    const stamp=++this.turn;
    this.pause();
    this.seq=null;
    this.branch=branch;
    this.cameraIcon();
    document.body.dataset.motion='loading';
    for(const b of el('cases').children)active(b,b.dataset.case===branch);
    await Rehearsal.loadBank();
    if(stamp!==this.turn)return;
    const seq=await cut(this.actors,this.site,branch);
    if(stamp!==this.turn||mode!=='motion')return;
    this.stage.obstacle(branch==='blocked'?CAMP_MARKS.blocked[this.site]??null:null);
    this.stage.trunk=seq.trunk??null;
    if(seq.steps.some(s=>s.warning))this.stage.hidden.delete('fence');
    else this.stage.hidden.add('fence');
    this.seq=seq;
    if(!custom){
      const shot=this.camera();
      defaultWidth=shot.width;
      animate(shot,true);
    }
    this.f=0;
    this.step=null;
    this.timeline();
    this.paint(0);
    this.setPlay(false);
    document.body.dataset.motion='ready';
    if(resume)this.play();
  }
  timeline(){
    const {total,steps,cues}=this.seq;
    el('seek').max=String(total-1);
    const states=[],marks=[];
    const go=f=>{const running=this.playing;this.seek(f);if(running)this.play();};
    for(const s of steps){
      const node=action('',()=>go(s.start));
      node.append(part('b',pad(s.index+1)),part('span',s.name),part('small',((s.duration/24).toFixed(1))+' 秒'));
      const gate=part('div',null,'link');
      gate.append(part('i',s.index?'↓':'◆'),part('span',s.why));
      states.push(gate,node);
      const mark=part('i');
      mark.style.flex=s.duration;
      marks.push(mark);
      s.button=node;
    }
    el('path').replaceChildren(...states);
    el('ruler').replaceChildren(...marks);
    const bars=[];
    const levels=[];
    for(const [i,c] of cues.entries()){
      const tag=c.role+' · '+c.label+'  '+(c.at+1)+'–'+c.until+' 帧';
      const b=action('',()=>{this.seek(c.at);el('cueText').textContent=tag;});
      b.title=tag;
      b.setAttribute('aria-label',tag);
      b.style.left=(100*c.at/total)+'%';
      b.style.width=(100*(c.until-c.at)/total)+'%';
      let level=levels.findIndex(end=>end<=c.at);
      if(level<0)level=levels.length;
      levels[level]=c.until;
      b.style.top=(1+level*9)+'px';
      b.className='mark lane'+c.lane;
      b.addEventListener('mouseenter',()=>{if(!this.playing)el('cueText').textContent=tag;});
      b.addEventListener('mouseleave',()=>{if(!this.playing)this.caption();});
      c.bar=b;
      bars.push(b);
    }
    el('soundBars').style.height=Math.max(19,levels.length*9+2)+'px';
    el('soundBars').replaceChildren(...bars);
  }
  caption(){
    const now=this.seq.cues.filter(c=>this.f>=c.at&&this.f<c.until);
    const near=now.at(-1)??this.seq.cues.find(c=>c.at>this.f);
    el('cueText').textContent=near?(now.length?'':'下个声音 · ')+near.label+'  '+(near.at+1)+'–'+near.until+' 帧':'此后无声音标记';
    el('cueText').title=now.map(c=>c.role+' · '+c.label+'  '+(c.at+1)+'–'+c.until+' 帧').join('\n');
    el('cueText').classList.toggle('sounding',!!now.length);
    for(const c of this.seq.cues)c.bar.classList.toggle('sounding',now.includes(c));
  }
  paint(f){
    const {seq,stage}=this;
    this.f=f;
    const step=seq.stepAt(f);
    stage.sampleWind(f,CAMP_MARKS.fps);
    stage.actors=seq.at(f);
    this.focusCast();
    const tie=stage.actors.find(a=>a.key==='Tighten');
    stage.cord=tie?CAMP_MARKS.pull[tie.local]:null;
    stage.needsShadow=true;
    if(this.step!==step){
      this.step=step;
      el('decision').textContent=step.name;
      el('ordinal').textContent=pad(step.index+1)+' / '+pad(seq.steps.length);
      el('why').textContent=step.note;
      el('roles').replaceChildren(...step.tracks.map(t=>{
        const role=part('div',null,'role lane'+t.i);
        role.append(part('i'),part('b',jobs[t.actor.id]),part('span',t.label),part('small'));
        return role;
      }));
      for(const s of seq.steps)active(s.button,s===step);
      const path=el('path');
      if(path.scrollWidth>path.clientWidth){
        const b=step.button;
        const left=b.offsetLeft-b.previousElementSibling.offsetWidth-15;
        if(left<path.scrollLeft||b.offsetLeft+b.offsetWidth>path.scrollLeft+path.clientWidth)
          path.scrollLeft=Math.max(0,left);
      }else if(path.scrollHeight>path.clientHeight){
        const b=step.button;
        const top=b.offsetTop-b.previousElementSibling.offsetHeight;
        if(top<path.scrollTop||b.offsetTop+b.offsetHeight>path.scrollTop+path.clientHeight)path.scrollTop=top;
      }
    }
    for(const t of step.tracks){
      const pose=stage.actors[t.i];
      const role=el('roles').children[t.i];
      const current=role.querySelector('span');
      if(current.textContent!==pose.label)current.textContent=pose.label;
      role.lastElementChild.textContent=(pose.local+1)+' 帧';
      role.title=pose.key+' · '+(pose.local+1)+' / '+t.actor.clips[pose.key].frames;
    }
    el('counter').textContent=(f+1)+' / '+seq.total+' 帧';
    el('seek').value=f;
    el('seek').setAttribute('aria-valuetext',step.name+' 第 '+(f+1)+' 帧');
    el('needle').style.left=(100*(f+.5)/seq.total)+'%';
    el('prevFrame').disabled=f===0;el('nextFrame').disabled=f===seq.total-1;
    this.caption();
    stage.draw();
  }
}

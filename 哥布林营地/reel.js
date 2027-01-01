'use strict';
// Camera review of the real WebGL poses. One display frame per original 24 Hz sample.
async function motionReel(){
  const screen=document.createElement('canvas'), glImage=document.createElement('canvas');
  screen.width=glImage.width=1280;screen.height=glImage.height=720;
  const out=screen.getContext('2d',{alpha:false}),shot=new Stage(glImage);
  shot.aspect=16/9;
  const cast=new CampActors(shot);
  const start=()=>0, end=s=>s.total;
  const at=(key,offset=0)=>s=>s.locate(key)+offset;
  const edits=[
    [0,'daily',start,at('Feed'),'锤卫站稳，斥候进棚',[17,10,124,-22,1,19],[25,11,118,-21,1,20]],
    [1,'daily',start,at('Sight'),'弓留在梯外，双脚站稳再转身',[-38,9,136,-15,2,22],[-22,10,127,-13,3,24]],
    [2,'daily',start,end,'左手持杖，右手收绳',[48,15,87,-9,7,15],[72,15,64,-8,7,14]],
    [3,'daily',at('Settle',-49),at('Curl'),'退到草窝边，再坐下',[-17,8,126,-9,1,20],[-13,8,115,-10,2,20]],
    [3,'noise',at('Startle',-30),at('StepOut',37),'门外传来脚步，醒来辨方向',[-13,8,115,-10,2,20],[-7,8,124,-10,2,20]],
    [0,'withdraw',at('Whistle',-44),at('Whistle',77),'退过篱口，守卫放下武器',[-12,15,140,-2,-7,17.5],[-9,13,132,0,-8,18]],
    [1,'lost',at('Whistle',-27),end,'树干挡住视线，弓手收手',[8,20,118,-22,-5,17],[17,17,114,-22,-5,17]],
    [1,'fight',at('Whistle',-43),end,'警告后仍深入，弓手向下射击',[-10,22,115,-4,-7,16],[18,39,119,-3,-7,14]]
  ];
  const list=[],audio=[];
  let frames=0;
  for(const [site,branch,from,to,title,start,stop] of edits){
    const seq=await cut(cast,site,branch);
    const first=from(seq),end=to(seq);
    if(first<0||first>=end||end>seq.total)throw Error('镜头区间越界 '+title);
    const marks=[];
    for(const c of seq.cues)if(c.at>=first&&c.at<end){
      const event={...c,at:c.at+frames-first,until:Math.min(c.until,end)+frames-first};
      audio.push(event);marks.push(event);
    }
    list.push({site,branch,first,title,start,stop,seq,marks,in:frames,out:frames+end-first});
    frames+=end-first;
  }
  const background=out.createRadialGradient(666,320,20,630,340,812);
  ['#788975','#4d6154','#2d403b'].forEach((c,i)=>background.addColorStop(i*.5,c));
  const bottom=out.createLinearGradient(0,525,0,720);
  bottom.addColorStop(0,'#0a171500');bottom.addColorStop(.63,'#091714df');bottom.addColorStop(1,'#081310');
  const tint=['#ffd089','#96e6cf','#b3cdff'];
  function label(text,x,y,size,color='#fff6e8',weight=600,align='left'){
    out.textAlign=align;
    out.font=weight+' '+size+'px "Microsoft YaHei UI","Microsoft YaHei",sans-serif';
    out.fillStyle=color;
    out.fillText(text,x,y);
  }
  let current=null;
  async function frame(f,quality=.941){
    const clip=list.find(v=>f>=v.in&&f<v.out);
    const {seq,site,branch,marks}=clip;
    if(current!==clip){
      await shot.load(SITES[site]);
      shot.hidden=new Set(motionHide);
      if(seq.trunk)shot.trunk=seq.trunk;
      if(seq.steps.some(s=>s.warning))shot.hidden.delete('fence');
      shot.onlyLead=site===2;
      current=clip;
    }
    const t=f-clip.in+clip.first;
    shot.sampleWind(t,CAMP_MARKS.fps);
    shot.actors=seq.at(t).filter(p=>p.id!=='Lumi'||!['daily','noise'].includes(branch));
    const pull=shot.actors.find(a=>a.key==='Tighten');
    shot.cord=pull?CAMP_MARKS.pull[pull.local]:null;
    shot.needsShadow=true;
    const progress=(f-clip.in)/(clip.out-clip.in-1);
    const ease=.5-.5*Math.cos(progress*Math.PI);
    const [yaw,pitch,width,x,y,z]=clip.start.map((a,i)=>a+ease*(clip.stop[i]-a));
    shot.pose({yaw,pitch,width,origin:[x,y,z]});
    shot.draw();
    out.fillStyle=background;out.fillRect(0,0,1280,720);out.drawImage(glImage,0,0);
    out.fillStyle=bottom;out.fillRect(0,525,1280,195);
    out.fillStyle='#12211ef0';out.beginPath();out.roundRect(34,28,248,46,9);out.fill();
    label('棘帽营地',50,59,21,'#f6d394',600);
    out.fillStyle='#70806e';out.fillRect(151,41,1,20);
    label(SITES[site].title,169,59,21);
    const state=seq.stepAt(t);
    label(state.name,43,625,32,'#fff6e2',700);
    const w=out.measureText(state.name).width;
    label(clip.title,70+w,624,23,'#e1e8de',500);
    const live=marks.filter(c=>c.at<=f&&f<c.until).at(-1);
    if(live)label(live.label+'   '+(live.at+1)+'–'+live.until+' 帧',1237,624,21,tint[live.lane],600,'right');
    // Exact sound ranges in this cut. The colour identifies the speaker lane.
    const x0=44,span=1192/(clip.out-clip.in);
    out.fillStyle='#7f9186';out.fillRect(44,650,1192,2);
    for(const c of marks){
      out.fillStyle=tint[c.lane];
      out.fillRect(x0+(c.at-clip.in)*span,657+7*c.lane,Math.max(2,(c.until-c.at)*span-1),5);
    }
    const mark=x0+span*(f-clip.in+.5);
    out.fillStyle='#ffdfad';out.fillRect(mark-1.5,646,3,33);
    out.beginPath();out.arc(mark,650,5,0,Math.PI*2);out.fill();
    return screen.toDataURL('image/jpeg',quality).split(',')[1];
  }
  window.reel={frame,frames,audio,edits:list.map(x=>[x.in,x.out,x.title])};
  return {frames,audio,edits:reel.edits};
}

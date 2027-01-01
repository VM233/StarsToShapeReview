'use strict';
// 每次预演选择一组已知条件。片段只负责重现结果，不从动画帧推断命中、感知和岗位归属。
const jobs={
  Briar:'双刃斥候',Yewbow:'弓手',Thorncap:'剑盾手',Rootseer:'萨满',Ashpike:'长矛兵',Oakguard:'重盾锤卫'
};
const gestures={
  Idle:'守候',Lookout:'扫视',Listen:'侧耳辨向',Approach:'走近停稳',
  Whistle:'吹短哨',Feed:'吃口粮',SlipIn:'侧身入棚',SlipOut:'侧身出棚',
  BackIn:'退到卧草边',Settle:'坐下收身',Curl:'蜷身小睡',Startle:'惊醒起身',StepOut:'走出窝棚',
  ClimbUp:'攀上哨台',FaceRoad:'转向篱口',Sight:'俯察路面',FaceLadder:'回身看梯口',
  ClimbDown:'下到地面',Tighten:'收紧腰绳',RaiseShield:'举盾',PlantShield:'盾底压地',BarWay:'横矛',
  Attack:'出手',HighShot:'台上俯射'
};
const scenes=[
  {title:'换班进棚',clear:'准时交班',blocked:'接班受阻',team:['Briar','Oakguard'],
   wide:[23,12,115,67,[-13,-5,19]],close:[16,9,63,40,[-16,-3,13]]},
  {title:'弓手登台',clear:'上台轮值',blocked:'独木梯断裂',team:['Yewbow','Thorncap'],
   wide:[-23,13,112,66,[-7,-6,24]],close:[-68,12,62,52,[-19,1,20]]},
  {title:'收绳绷皮',clear:'绷紧兽皮',blocked:'腰绳断开',team:['Rootseer','Briar'],
   wide:[53,15,103,56,[-13,-9,14]],close:[74,22,43,30,[-8,6,12]]},
  {title:'棚内轮休',clear:'退进草窝',blocked:'铺位已占',team:['Briar','Ashpike'],
   wide:[-18,10,115,65,[-5,-6,19]],close:[6,6,56,35,[-16,5,11]]}
];
// 两个棚的守卫让开侧桩和屋檐。越界者过篱后走到相同的相对位置，再开始闪避。
const approachShift=[10,0,0,5];
const scenarios=['daily','blocked','noise','withdraw','lost','fight'];
function story(site,branch){
  const info=scenes[site], steps=[];
  const daily=branch==='daily', blocked=branch==='blocked', heard=branch==='noise';
  const map=(at,yaw)=>[[at[0]-13,at[1]+12,at[2]],yaw];
  const spots=[
    [map(...CAMP_MARKS.side),[[-49,-4,0],17]],
    [map(CAMP_MARKS.base,180),[[6,-13,0],-13]],
    [map(...CAMP_MARKS.worker),[[-35,-5,0],17]],
    [map(...CAMP_MARKS.mat),[[11,-16,0],-17]]
  ][site];
  const step=(why,name,note,a='Idle',b='Idle')=>steps.push({why,name,note,actions:[a,b]});
  const part=(key,from,to,label)=>({key,from,to,label});
  const done=()=>({info,spots,steps});
  const breach=!(daily||heard||blocked);
  if(breach){
    spots[1]=[[23+approachShift[site],-5,0],-62];
    if(site===2&&branch!=='lost')spots[1]=[[19,-6,0],-59];
    if(site===1)spots[1]=[[30,-4,0],-56];
    if(site===0){
      spots[0]=[[-36,-14,0],52];
      spots[1]=[[28+approachShift[site],-1,0],-57];
    }
    if(branch==='lost')spots[1]=site===1?[[5,-9,0],-32]:[[35,21,0],-22];
  }
  let observer=1;
  const {grip,pullEnd,pull}=CAMP_MARKS;
  const release=part('Tighten',pullEnd+1,pull.length,'松开绳结');
  if(site===0){
    if(blocked){
      spots[1]=[[-48,-7,0],17];
      step('接班人未到','原哨留岗','锤卫被挡在后方，斥候继续看路，不进棚。','Lookout','Idle');
      return done();
    }
    if(breach){
      step('交班完毕','锤卫守住缺口','斥候在棚边留意动静，锤卫看守前方的缺口。','Idle','Lookout');
    }else{
      step('天色将晚','走到哨位','锤卫走到缺口旁。站稳并看清入口后，斥候就能离岗。','Idle','Approach');
    }
    if(daily){
      step('锤卫到位且门口空闲','拢刀侧进','锤卫开始看路，斥候收拢双刀，侧身避开卷起的皮帘。','SlipIn','Lookout');
      step('前哨有人','棚下轮食','斥候吃自带的口粮。锤卫留在缺口旁。','Feed','Idle');
      step('轮食结束','让出棚门','侧身退回空地，下一人才能进来。','SlipOut','Lookout');
      return done();
    }
  }else if(site===1){
    if(blocked){
      step('独木梯已断','留守地面','弓手在树下看路，剑盾手仍守篱口。','Lookout','Idle');
      return done();
    }
    if(daily){
      step('踏木完整、台上无人','逐级攀上','弓留在梯外，四个脚窝依次落脚，最后提腕越过台沿。','ClimbUp','Lookout');
      step('双脚上台','转向路口','弓手先转头，再踩着木板分步转过来。','FaceRoad','Idle');
    }else{
      spots[0]=map(CAMP_MARKS.top,branch==='lost'?-39:breach?46:0);
    }
    step('台面稳固','高处观察','剑盾手看守篱口，弓手在上面确认视野。','Sight','Idle');
    if(daily||heard){
      step(heard?'听见台下脚步':'轮值结束','回看梯口',heard?'只听见动静，弓手不瞄准。地面哨兵侧耳辨向。':'下方空闲，转回梯口再退下去。','FaceLadder',heard?'Listen':'Lookout');
      step('回程可走','沿脚窝下台',heard?'退到地面后只查最初响动的位置，不能据此锁定玩家。':'面朝树干退下，双脚依次落地。','ClimbDown','Lookout');
      return done();
    }
    observer=0;
  }else if(site===2){
    if(blocked){
      step('右侧腰绳已断','停止绷皮','架上没有可握的绳头，萨满不伸手，斥候留意路口。','Idle','Lookout');
      return done();
    }
    step('腰绳松动','伸手够绳','萨满左手持杖，右掌向上摸到皮面一侧的绳结。',part('Tighten',1,grip,'握住绳结'),'Idle');
    step('已经抓稳','向外收绳','手腕向身侧拉，绳头跟着手走。',part('Tighten',grip+1,pullEnd,'向外拉紧'),'Idle');
    if(daily||heard){
      step(heard?'草丛传来脚步':'绳已绷紧',heard?'停手听声':'松手收回',heard?'萨满松开绳结，斥候转向声源。':'放开腰绳，右手收回身侧。',release,heard?'Listen':'Idle');
      if(daily)return done();
    }
  }else{
    if(blocked){
      spots[0]=[[-35,-14,0],20];
      step('铺位已占','棚外等候','斥候留在檐外，让出进出草窝的路。长矛兵继续值守。');
      return done();
    }
    if(daily){
      step('空床且有人值守','面朝门退入','斥候沿门柱收起耳尖，背向卧草退入。','BackIn','Lookout');
      step('抵达卧草边','坐下收身','脚跟留在地面，身体后移，慢慢合眼。','Settle','Idle');
    }else{
      spots[0][0][1]+=16;
      if(breach)step('轮休中','守住棚外','一人蜷在草窝里，长矛兵负责观察篱口。','Curl','Lookout');
    }
    if(daily||heard){
      step('有人守口','蜷身小睡','闭眼时呼吸带动耳尖和下颌，仍能听见附近的声音。','Curl','Lookout');
      step(heard?'门外出现脚步':'轮到接岗','抬头起身',heard?'长矛兵辨向，斥候醒来。两人都只知道声音来自哪里。':'先睁眼，再把身体从草窝上抬起来。','Startle',heard?'Listen':'Idle');
      step('门口通畅','走出棚口',heard?'斥候走出棚口接岗，长矛兵仍在外面守着。':'斥候按自己的脚印走出来，让开卧草。','StepOut','Lookout');
      if(daily)return done();
    }
  }
  if(heard){
    if(site===0)step('听见路边的脚步','侧耳辨向','锤卫辨认来向。没有目击者，不吹短哨。','Idle','Listen');
    step('只知道原位置','走近查看','走到声源附近查空就停下。听到脚步不能持续追人。','Idle','Approach');
    return done();
  }
  const who=jobs[info.team[observer]];
  const other=site===2?release:site===3?'Startle':'Listen';
  const pair=(a,b)=>observer?[b,a]:[a,b];
  step('首位目击者看清越界','只响一声短哨',who+'示警。同伴只知道哨位，不能跟吹或隔墙锁人。',...pair('Whistle',other));
  if(branch==='withdraw'){
    step('警告期内退出','恢复守望','玩家退过篱口就撤警。守卫放下武器，留出主路。',...pair('Lookout','Idle'));
  }else if(branch==='lost'){
    if(site===1){
      step('树干挡住视线','收弓查找','弓手撤销瞄准，剑盾手去查最后的位置。','Idle','Approach');
    }else{
      step('视线和去路被挡','撤警辨向','树根挡住直路，守卫只记得最后看见的位置。',...pair('Listen','Idle'));
    }
  }else{
    if(site===0)step('继续靠近缺口','稳住塔盾','锤卫把盾沿压到地上，等对方走进槌头能触及的位置。','Idle','PlantShield');
    if(site===1)step('仍在场内且可见','盾手掩护','剑盾手举盾守口。弓手留在台上，确认同伴已让开箭路。','Idle','RaiseShield');
    if(site===3)step('继续靠近棚口','横矛拦路','先用矛杆隔开距离。横拦时不造成伤害。','Idle','BarWay');
    step('警告已过且出手条件成立','独立出手',who+'完成出手。玩家'+(site===2?'退步':'侧移')+'躲避，原招收回后重新判断。',...pair(site===1?'HighShot':'Attack','Idle'));
  }
  return done();
}

// 衔接同一角色的片段。Root 的位移只用于该样片的视觉摆放。
function advance(at,yaw,bones){
  const a=yaw*Math.PI/180,c=Math.cos(a),s=Math.sin(a);
  return [[at[0]+(c*bones[12]-s*bones[14])*.5,at[1]+(s*bones[12]+c*bones[14])*.5,at[2]+bones[13]*.5],
          yaw+Math.atan2(bones[2],bones[0])*180/Math.PI];
}
async function cut(actors,site,branch){
  const seq=story(site,branch);
  const cast=await Promise.all(seq.info.team.map(id=>actors.load(id)));
  const lumi=await actors.load('Lumi');
  const slots=seq.spots;
  let clock=0;
  const cues=[];
  for(const [ix,step] of seq.steps.entries()){
    // Rehearsal decisions do not wait for the last gesture. A listener can finish in the next state.
    const warning=step.actions.includes('Whistle');
    const windowFrames=branch==='withdraw'?27:branch==='lost'?[20,20,23,23][site]:Math.round(1.33*CAMP_MARKS.fps);
    const tracks=step.actions.map((value,i)=>{
      const {key,from=1,to,label}=typeof value==='string'?{key:value}:value;
      const actor=cast[i],clip=actor.clips[key],end=to??clip?.frames;
      const [at,yaw]=slots[i],start=from-1;
      if(!clip||start<0||start>=end||end>clip.frames)throw Error(actor.id+' · '+key+' 帧区间无效');
      const pose=f=>actor.pose(key,f,at,yaw);
      if(end===clip.frames)slots[i]=advance(at,yaw,pose(end-1).bones);
      const previous=seq.steps[ix-1];
      const carry=previous?.warning?previous.tracks[i]:null;
      const remaining=carry?Math.max(0,carry.length+carry.delay-previous.duration):0;
      const delay=warning&&key!=='Whistle'?5:remaining;
      for(const mark of clip.cues){
        if(mark.frame<=start||mark.frame>end)continue;
        const origin=mark.frame-1-start;
        const at=clock+delay+origin;
        cues.push({...mark,role:jobs[actor.id],lane:i,at,
          until:at+mark.end-mark.frame+1,step:ix});
      }
      const length=end-start;
      return {actor,i,key,start,end,delay,at,yaw,length,carry,label:label||gestures[key],pose};
    });
    // 扫视和呼吸随主动作走，不能把同伴的操作拖到一次扫视结束。
    const active=tracks.filter(t=>t.key!=='Idle'&&t.key!=='Lookout');
    const timed=active.length?active:tracks.filter(t=>t.key!=='Idle');
    const duration=warning?windowFrames:Math.max(0,...timed.map(t=>t.length+t.delay))||36;
    Object.assign(step,{tracks,warning,start:clock,duration,index:ix});
    if(branch==='noise'&&step.why.includes('脚步')){
      const sound='@CombatAudio/StepGrass1.wav';
      cues.push({at:clock,until:clock+Math.ceil(CAMP_FOLEY[sound].seconds*24),role:'路边',lane:2,step:ix,
        label:'外来脚步',sound,gain:.35,rate:1});
    }
    clock+=duration;
  }
  seq.total=clock;
  seq.stepAt=f=>seq.steps.findLast(s=>s.start<=f);
  // 预览图和剪辑标记使用动作本身的帧号，插删前面的步骤时仍落在同一姿势。
  seq.locate=(key,frame=1)=>{
    for(const step of seq.steps)for(const t of step.tracks){
      if(t.key!==key||frame<=t.start||frame>t.end)continue;
      const f=step.start+t.delay+frame-1-t.start;
      if(f>=seq.total||!seq.at(f).some(a=>a.key===key&&a.local===frame-1))break;
      return f;
    }
    throw Error(key+' 第 '+frame+' 帧未在当前预演中出现');
  };
  seq.cues=cues;
  const visitor=travelerPath(lumi,site,branch,seq);
  const shot=seq.steps.find(s=>s.tracks[0].key==='HighShot');
  seq.cues.sort((a,b)=>a.at-b.at);
  for(const mark of seq.cues)mark.until=Math.min(mark.until,seq.total);
  seq.at=f=>{
    const step=seq.stepAt(f);
    const poses=step.tracks.map(t=>{
      const elapsed=f-step.start;
      if(t.carry&&elapsed<t.delay){
        const a=t.carry,local=a.end-t.delay+elapsed;
        return {...a.pose(local),key:a.key,id:a.actor.id,local,label:a.key==='Whistle'?'收起警戒':a.label};
      }
      const progress=Math.max(0,elapsed-t.delay);
      const span=step.duration-t.delay-1;
      let sample=Math.min(t.length-1,progress);
      if((t.key==='Idle'||t.key==='Lookout')&&span<t.length-1){
        // 短暂停留只截取一趟自然呼吸或转头。
        sample=Math.min(progress,span-progress);
      }else if(t.key==='Idle'||t.key==='Lookout'){
        sample=Math.round((t.length-1)*progress/Math.max(1,span));
      }
      const local=t.start+sample;
      return {...t.pose(local),key:t.key,id:t.actor.id,local,label:elapsed<t.delay?'守候':t.label};
    });
    if(site===3&&branch==='blocked'){
      const [pt,yaw]=mapBed();
      const actor=cast[0],key='Curl',local=f%(actor.clips[key].frames-1);
      poses.push({...actor.pose(key,local,pt,yaw),key,id:actor.id,local});
    }
    // The first arrow stays on the actual fence when the archer reaches for the next one.
    if(shot&&f>=shot.start+22){
      const arrow=shot.tracks[0].pose(19);
      poses.push({...arrow,retained:true,key:'HighShot',id:'Yewbow',local:19});
    }
    const player=visitor(f);
    if(player)poses.push(player);
    return poses;
  };
  return seq;
}
function mapBed(){
  const [[x,y,z],yaw]=CAMP_MARKS.mat;
  return [[x-13,y+28,z],yaw];
}

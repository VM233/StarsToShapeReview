'use strict';
// Original Lumi mesh, upright posture and walk from the terminal. The ground path is in 10 cm units.
// A foot remains planted while the opposite one steps, including half-steps at either end.
function travelerPath(lumi,site,branch,seq){
  const warning=seq.steps.find(s=>s.warning);
  const road=[1,-37],gate=[1,-19.5];
  const walk=lumi.clips.Walk;
  let yaw=[-48,-32,42,-36][site];
  let from=[[39,-37],[16,-37],[-28,-37],[28,-37]][site];
  const legs=[];
  const add=(at,span,n,end)=>{
    const start=legs.length?legs.at(-1).end:from;
    if(at<0||legs.length&&at<legs.at(-1).at+legs.at(-1).span)throw Error('玩家走位时间重叠');
    const leg={start,end,at,span,n};
    legs.push(leg);
    for(let i=0;i<n;i++){
      const foot=at+Math.round((i+1)*span/n);
      const y=start[1]+(end[1]-start[1])*Math.min(1,(i+1)/(n-1));
      const stone=y<=-32;
      const sound='@CombatAudio/Step'+(stone?'Stone':'Grass')+(1+i%3)+'.wav';
      const step=seq.stepAt(foot);
      seq.cues.push({at:foot,until:foot+Math.ceil(CAMP_FOLEY[sound].seconds*CAMP_MARKS.fps),
        role:'玩家',label:'玩家 · '+(stone?'石路':'草地')+(i%2?'右脚':'左脚'),lane:2,
        step:step.index,sound,gain:.27,rate:1});
    }
  };
  if(warning){
    const seen=warning.start;
    yaw=180;
    if(branch==='lost'){
      // Behind a tree at the side of the clearing. There is no second sighting when Lumi moves on.
      yaw=site===1?-90:96;
      from=site===1?[-32,-17.5]:[17,-11.5];
      seq.trunk=site===1?[-34,-5,0]:[30,0,0];
      add(seen+1,40,5,site===1?[-50,-17.5]:[32,-11.5]);
    }else{
      from=road;
      add(seen-40,40,5,gate);
      if(branch==='withdraw')add(seen+20,40,5,road);
      if(branch==='fight'){
        // 绷皮架前的斥候已在近处，玩家进入刃距后直接退步。
        add(seen+(site===2?10:16),16,2,[1,-15]);
        if(site===1)add(seen+34,24,3,[10,-14.5]);
        if(site===0)add(seen+34,40,5,[6+approachShift[site],-14]);
        if(site===3)add(seen+34,16,2,[1+approachShift[site],-15]);
        const attack=seq.steps.find(s=>s.tracks.some(t=>t.key==='Attack'||t.key==='HighShot'));
        // A sidestep starts on the visible wind-up. No hit or damage result is assumed.
        const stop=[[-3,-15],[-3,-15],[1,-24],[-8,-15.5]][site];
        stop[0]+=approachShift[site];
        add(attack.start-(site===1?12:6),site===1?32:25,site===1?4:3,stop);
      }
    }
  }
  return f=>{
    if(branch==='noise')return null;
    let point=from;
    for(const leg of legs){
      if(f<leg.at)break;
      if(f>=leg.at+leg.span){point=leg.end;continue;}
      const {start,end}=leg,n=leg.n;
      const phase=(f-leg.at)*n/leg.span,beat=Math.floor(phase),q=phase-beat;
      const rest=beat/(n-1);
      const a=Math.max(0,(beat-1)/(n-1)),b=Math.min(1,(beat+1)/(n-1));
      const swing=a+(b-a)*(.5-.5*Math.cos(Math.PI*q)),centre=.5*(swing+rest);
      const diff=end.map((v,i)=>v-start[i]);
      const pos=[start[0]+diff[0]*centre,start[1]+diff[1]*centre,0];
      const local=Math.round((phase%2)*walk.frames/2)%walk.frames;
      const actor=lumi.pose('Walk',local,pos,yaw);
      const bones=actor.bones.slice();
      const ang=yaw*Math.PI/180,c=Math.cos(ang),s=Math.sin(ang);
      for(let i=0;i<2;i++){
        const offset=16*(5+i)+12,travels=i!==beat%2;
        const d=((travels?swing:rest)-centre)*2;
        bones[offset]=4*(1-2*i)+d*(diff[0]*c+diff[1]*s);
        if(!travels)bones[offset+1]=0;
        bones[offset+2]=d*(diff[1]*c-diff[0]*s);
      }
      return {...actor,bones,key:'Walk',id:'Lumi',local};
    }
    return {...lumi.pose('Stand',0,[...point,0],yaw),key:'Stand',id:'Lumi',local:0};
  };
}

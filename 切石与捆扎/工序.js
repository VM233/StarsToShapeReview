"use strict";
// 单位为秒，时间仅供审阅。时间点决定全部可见内容，倒放、定位和暂停共用同一套姿态。
function ease(t,a,b) {
  const x=Math.max(0,Math.min(1,(t-a)/(b-a)));
  return x*x*(3-2*x);
}
const still={offset:[0,0,0]};
const shift=(x,y,z)=>({offset:[x,y,z]});
function lift(t) {
  return shift(0,15*t+27*t**4,-9*ease(t,.34,1));
}
function shaft(motion,turns) {
  const a=turns*2*Math.PI,c=Math.cos(a),s=Math.sin(a);
  const rotation=motion.axis==="z"?[c,s,0,-s,c,0,0,0,1]:[c,0,-s,0,1,0,s,0,c];
  const [x,y,z]=motion.pivot;
  return {rotation,offset:motion.pivot.map((v,i)=>v-rotation[i]*x-rotation[i+3]*y-rotation[i+6]*z)};
}
function rockForms(rock) {
  return [rock,rock==="andesite"?"masonry":rock+"_masonry",rock+"_brick"];
}

function workshopStage(view,id,recipe) {
  const parts=[];
  // 按真实部件拆批。每批只传一次网格，运行时仅移动、转动或沿绳路改变可见长度。
  function add(layers,role,pose=()=>still,extra={}) {
    parts.push({layers,role,pose,...extra});
  }
  const m=view.motion;
  if(!m) {
    if(id==="trio") {
      add(view.layers.filter(l=>!l.name.startsWith("顶捆")),"");
      add(view.layers.filter(l=>l.name.startsWith("顶捆")),"top",t=>t>=1?null:lift(ease(t,0,1)));
    } else add(view.layers,"");
    return {...view,parts};
  }

  const binder=id==="binder", fit=binder?view.fits[recipe]:null;
  const feed=1.25, start=binder?2.65:feed, done=binder?6.8:5.6;
  const take=done+1.15, end=take+1;
  const stops=binder?[feed,start,done,end]:[feed,done,end];
  const travel=fit?fit.travel:m.dx;
  const advance=t=>binder?ease(t,start,4.15):ease(t,1.65,3.58);
  const back=t=>ease(t,done-1,done);
  const turns=t=>binder?
    ease(t,feed,start)+3*ease(t,start,5.95):
    -4*ease(t,start,done-.1);
  const spin=t=>shaft(m,turns(t));
  const slide=t=>shift(travel*(advance(t)-back(t)),0,0);
  for(const layer of view.layers) {
    if(m.spin.includes(layer.name)) add([layer],layer.name==="卷轴"?"spool":layer.name==="轮刃"?"blade":"drive",spin);
    else if(layer.name===m.slide) add([layer],binder?"jaw":"feed",slide);
    else if(binder) {
      const [x,y,z,d]=m.bed;
      const onBed=([i,j,k])=>i>=x&&i<m.jaw&&j===y-1&&k>=z&&k<z+d;
      add([layer],layer.name==="导绳"?"guide":"frame",undefined,{split:onBed});
    } else add([layer],"frame");
  }
  function carry(t,offset,gap=0,delay=0) {
    if(t<=delay||t>=end)return null;
    const p=lift(1-ease(t,0,feed)+ease(t,take,end));
    if(delay&&t<feed)p.offset[1]=lift(1-ease(t,delay,feed)).offset[1];
    return shift(offset[0]+gap,offset[1]+p.offset[1],offset[2]+p.offset[2]);
  }
  let processingStep;
  if(!binder) {
    // 滑床送入原岩，刃口的前后两侧分开让出一个整刃宽。尾端越过圆刃才换成加工样。
    const stock=workshop.samples[recipe.rock], cut=workshop.samples[recipe.cut];
    const [ax,ay,az]=m.pivot, width=5*50/view.mm, level=9;
    const reach=Math.sqrt(m.bladeRadius**2-(ay-level-width)**2);
    const enter=ax-reach-width, exit=ax+reach;
    const position=t=>3.75+m.dx*advance(t)+9*ease(t,3.58,4.8);
    processingStep=t=>position(t)<enter?2:position(t)<exit?3:4;
    function stone(t,half) {
      const x=position(t);
      const kerf=.5*(ease(x,enter-.55,enter)-ease(x,exit,exit+1.25));
      return carry(t,[x,level,az-1+(half?kerf:-kerf)]);
    }
    const slices={unit:50/view.mm,split:p=>p[2]>=2};
    add([stock],"stock",(t,half)=>position(t)<exit?stone(t,half):null,slices);
    add([cut],"output",(t,half)=>position(t)>=exit?stone(t,half):null,slices);
  } else {
    const item=workshop.views[recipe+"_placed"];
    const upright=recipe==="rick"||recipe==="wheat";
    const [w,h,d]=item.size;
    const phase=t=>ease(t,4.15,5.85);
    processingStep=t=>t<=start?2:advance(t)<1?3:4;
    const spoolOrder=([x,y,z])=>(y-8.5+Math.atan2(z+.5-m.pivot[2],x+.5-m.pivot[0])/(2*Math.PI))/6;
    add([m.thread],"thread",t=>{
      const fraction=ease(t,feed,start)-phase(t);
      return fraction>0?{...spin(t),fraction}:null;
    },{order:spoolOrder});
    // 连续的板条、作物和草茎各自落下。散料铺宽到活动压板前，内收后保留原格。
    const gap=-travel;
    function lane([x,y,z]) {
      if(recipe==="carrots")return y>=4?3:z>4?1:0;
      if(recipe==="wheat") {
        const reach=y<=5?1:2;
        return x<=4-reach?0:x>=4+reach?gap:Math.floor(gap/2);
      }
      if(recipe==="rick")return (z*3+Math.floor(z/2))%(gap+1);
      if(recipe.endsWith("_boards"))return (y+(z>=4?1:0))%3;
      return (y*3+Math.floor(z/2)*5+(y%2))%(gap+1);
    }
    // 各层沿同一水平轨迹进场，下层先落；在板上只允许沿夹口方向平移。
    function section(point) {
      const i=lane(point), y=point[1];
      const tier=recipe==="wheat"?i/gap:recipe==="carrots"?(i===3?1:0):Math.floor(y*3/h)/2;
      return i+32*Math.round(tier*2);
    }
    const payload=(t,sectionId)=>{
      const i=sectionId%32;
      const dx=Math.min(i,gap*(1-advance(t)));
      const raised=recipe.endsWith("_boards")||recipe==="carrots"&&i===3?1-ease(t,3.75,4.15):0;
      const p=carry(t,fit.offset,dx,.13*Math.floor(sectionId/32));
      if(p)p.offset[1]-=raised;
      return p;
    };
    add(item.layers.filter(l=>l.name!=="扎绳"),"stock",payload,{split:section});
    // 横捆从底面向上合拢，立捆从背面绕向前方，突出的结头最后收紧。
    function knotOrder([x,y,z]) {
      if(!upright) {
        if(z===0&&recipe==="bale"||x>5&&recipe==="carrots")return 1;
        return .01+.96*Math.atan2(Math.abs(z+.5-d/2),h/2-y-.5)/Math.PI;
      }
      if(recipe==="wheat"&&z===1)return 1;
      return .01+.96*Math.atan2(Math.abs(x+.5-w/2),z+.5-d/2)/Math.PI;
    }
    if(item.loose)add([item.loose],"loose",(t,i)=>{
      const p=payload(t,i);
      return p&&{...p,fraction:-phase(t)};
    },{split:section,order:p=>-knotOrder(p),exclusive:true});
    add(item.layers.filter(l=>l.name==="扎绳"),"ties",t=>{
      const fraction=phase(t), p=carry(t,fit.offset);
      return p&&fraction>0?{...p,fraction}:null;
    },{order:knotOrder});
  }
  function stageAt(t) {
    if(t===0||t===end)return 0;
    if(t<=feed)return 1;
    if(t>=done)return t>take?6:5;
    return processingStep(t);
  }
  return {...view,parts,feed,start,done,take,end,stops,stageAt,size:fit?.size||view.size};
}

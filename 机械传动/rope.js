'use strict';
// The input is a pair of independently mounted equal-radius pulleys, in 100 mm cells.
class Loop {
  constructor(gap,rise,wrap){
    this.gap=gap;this.rise=rise;
    this.axis=Math.atan2(rise,gap);
    const D=this.distance=Math.hypot(gap,rise);
    const R=this.radius=KIT.links.grooveRadiusCells;
    if(D<=2*R)throw RangeError('轮槽没有切线');
    this.sign=KIT.links.wraps[wrap];
    const a=this.a=wrap==='crossed'?Math.asin(2*R/D):0;
    this.line=D*Math.cos(a);
    this.half=this.line+R*(Math.PI+2*a);
    this.length=this.half*2;
    this.count=Math.ceil(this.length);
  }
  point(distance){
    const {line,half,length,a,radius:r,sign,axis,distance:d}=this;
    const s=((distance%length)+length)%length;
    const back=s>=half, u=back?s-half:s;
    const dir=back?-1:1;
    const start=dir*(-d/2);
    let x,y,z=0,theta;
    if(u<line){
      const t=u/line;
      x=start+dir*(r*Math.sin(a)+u*Math.cos(a));
      y=(back?-sign:1)*r*Math.cos(a)*(1-2*t*(sign<0));
      // A shallow front/back deviation only on the free spans. End tangents are planar.
      if(sign<0)z=-dir*.82*Math.sin(Math.PI*t)**2;
      theta=back?Math.PI+a:-a;
    }else{
      const sweep=(u-line)/r;
      const heading=back?-Math.PI/2+a-sweep:
        sign<0?-Math.PI/2-a+sweep:Math.PI/2-sweep;
      x=-start+r*Math.cos(heading);y=r*Math.sin(heading);
      theta=heading+(!back&&sign<0?Math.PI/2:-Math.PI/2);
    }
    const c=Math.cos(axis),b=Math.sin(axis);
    return [c*x-b*y,b*x+c*y,z,theta+axis];
  }
}

class Bench{
  constructor(){
    this.wood=[null,null];
    this.phase=[0,0];
    this.wrap='open';this.connected=false;this.blocked=false;
    this.first=null;this.rope=false;
    this.setLayout(24,0);
  }
  setLayout(gap,rise){
    if(this.connected)throw Error('请先解绳');
    this.track=new Loop(gap,rise,this.wrap);
  }
  setWrap(wrap){
    if(this.connected)throw Error('请先解绳');
    this.wrap=wrap;this.setLayout(this.track.gap,this.track.rise);
  }
  get complete(){return this.wood.every(Boolean)}
  get preview(){return this.first!==null&&!this.connected}
  get armed(){return this.rope&&!this.connected}
  get goal(){
    if(this.connected)return [this.wrap==='open'?'平绕，两轮同向':'交叉绕，两轮反向','解绳后可以更换绕法，两只绳轮保留在各自的轴上'];
    if(!this.complete)return [this.wood.some(Boolean)?'在另一根轴上装绳轮':'分别装上两只绳轮','点轴端装一只。可以换木种，也可以先调横距和高差'];
    if(!this.armed)return ['拿起绳子','现在两轴各自独立。甲轴接动力，乙轴暂时不动'];
    if(!this.preview)return ['选第一只绳轮','点任一轮槽起绳，选定第一端不消耗材料'];
    if(this.blocked)return ['绳路有阻挡','移开障碍再接第二端，绳子仍在手里'];
    return ['确认另一端','切换平绕和交叉绕可预览方向。再次点起点取消'];
  }
  end(i,wood){
    if(this.connected)return;
    if(!this.wood[i]){
      this.wood[i]=wood;return;
    }
    if(!this.armed){this.wood[i]=null;return}
    if(this.first===i){this.first=null;return}
    if(this.first===null){this.first=i;return}
    if(!this.blocked){
      this.connected=true;
      this.rope=false;
      this.first=null;
    }
  }
  take(){if(this.complete&&!this.connected)this.rope=true}
  cancel(){this.rope=false;this.first=null}
  untie(){this.connected=false;this.cancel()}
  advance(delta){
    this.phase[0]+=delta;
    if(this.connected)this.phase[1]+=delta*this.track.sign;
  }
}

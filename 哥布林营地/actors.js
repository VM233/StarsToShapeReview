'use strict';
// 每个角色只有一份顶点、分面底色和蒙皮。场景使用与终端相同的列主序姿势。
class CampActors {
  constructor(stage) {
    this.stage=stage;
    this.cast=new Map();
  }
  load(id) {
    if(!this.cast.has(id))this.cast.set(id,this.decode(id));
    return this.cast.get(id);
  }
  async decode(id) {
    const bytes=s=>Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),c=>c.charCodeAt(0));
    const src=new Blob([bytes(id==='Lumi'?LUMI_WALK:CAMP_MOVES[id])]).stream().pipeThrough(new DecompressionStream('gzip'));
    const {mesh,clips}=await new Response(src).json();
    const gl=this.stage.gl,vao=gl.createVertexArray(),size=mesh.count*16;
    const xyz=new Float32Array(bytes(mesh.points).buffer),ix=new Uint16Array(bytes(mesh.indices).buffer);
    const joints=bytes(mesh.joints),tint=bytes(mesh.colors),data=new Float32Array(ix.length*12);
    for(let i=0;i<ix.length;i++) {
      const j=ix[i],k=i*12;
      data[k]=xyz[j*3];data[k+1]=xyz[j*3+1];data[k+2]=xyz[j*3+2];data[k+3]=joints[j];
      data[k+4]=tint[i*4];data[k+5]=tint[i*4+1];data[k+6]=tint[i*4+2];
    }
    // 换轴后恢复原面朝向。所有三角形来自整格硬面，每面一个法线。
    for(let i=0;i<data.length;i+=36) {
      for(let j=0;j<3;j++) {
        const a=i+(j+1)%3,b=i+(j+2)%3;
        const n=(data[b+12]-data[b])*(data[a+24]-data[a])-(data[a+12]-data[a])*(data[b+24]-data[b]);
        if(n!==0) data[i+8+j]=data[i+20+j]=data[i+32+j]=Math.sign(n);
      }
    }
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
    for(let a=0;a<3;a++) {
      gl.enableVertexAttribArray(a);
      gl.vertexAttribPointer(a,4,gl.FLOAT,false,48,a*16);
    }
    gl.bindVertexArray(null);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.stage.instances);
    const geom={id,vao,size:ix.length,data};
    if(id==='Yewbow'){
      const spans=geom.arrow=[];
      for(let i=0;i<ix.length;i+=3){
        if(joints[ix[i]]!==CAMP_MARKS.arrow)continue;
        const prev=spans.at(-1);
        if(prev&&prev[0]+prev[1]===i)prev[1]+=3;
        else spans.push([i,3]);
      }
      if(!spans.length)throw Error('弓箭部件缺失');
    }
    for(const clip of Object.values(clips))clip.data=new Float32Array(bytes(clip.data).buffer);
    return {id,clips,pose(key,frame,position,yaw=0){
      const clip=clips[key];
      if(!clip||frame<0||!Number.isInteger(frame)||frame>=clip.frames)throw Error(id+' · '+key+' 无效帧 '+(frame+1));
      return {mesh:geom,bones:clip.data.subarray(frame*size,(frame+1)*size),position,yaw};
    }};
  }
}

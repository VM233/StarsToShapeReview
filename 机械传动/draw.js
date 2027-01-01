'use strict';
// Orthographic viewer. All positions use source cells, all distances use millimetres.
const Scene = (() => {
  const canvas = document.getElementById('scene');
  const gl = canvas.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true});
  if(!gl) {
    const fail=document.querySelector('#fail'); fail.hidden=false;
    fail.textContent='需要支持 WebGL 2 的浏览器，也可在待接入中直接查看 VOX 文件。';
    throw Error('WebGL 2 unavailable');
  }
  function shader(type,src) {
    const s=gl.createShader(type);
    gl.shaderSource(s,src); gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
    return s;
  }
  const pg=gl.createProgram();
  gl.attachShader(pg,shader(gl.VERTEX_SHADER,`#version 300 es
  precision highp float;
  layout(location=0) in vec3 cell;
  layout(location=1) in float side;
  layout(location=2) in vec3 colour;
  layout(location=3) in float rough;
  layout(location=4) in vec4 exposure;
  uniform mat3 eye,pose;
  uniform vec3 delta,scale,shift;
  flat out vec3 base,N;
  flat out float polish;
  out float ao;
  const int ids[6]=int[6](0,1,2,2,1,3);
  void main(){
    int a=int(side)/2;
    int i=ids[gl_VertexID];
    vec3 p=cell, n=vec3(0.);
    p[a]+=mod(side,2.);
    n[a]=mod(side,2.)*2.-1.;
    p[(a+1)%3]+=float(i%2);p[(a+2)%3]+=float(i/2);
    N=eye*pose*n;
    gl_Position=vec4((eye*(pose*p+delta))*scale+shift,1.);
    base=colour/255.;polish=rough;ao=exposure[i];
  }`));
  gl.attachShader(pg,shader(gl.FRAGMENT_SHADER,`#version 300 es
  precision highp float;
  flat in vec3 base,N;
  flat in float polish;
  in float ao;
  uniform vec4 wash;
  out vec4 frag;
  void main(){
    vec3 L=normalize(vec3(-.43,.82,-.55));
    float diffuse=max(0.,dot(N,L));
    vec3 light=vec3(.64,.67,.72)+.15*N.y+vec3(.68,.61,.51)*diffuse;
    vec3 col=base*light;
    if(polish>0.){
      vec3 r=reflect(vec3(0.,0.,1.),N);
      float high=smoothstep(-.2,.42,r.y);
      float studio=pow(max(0.,dot(r,normalize(vec3(-.85,.32,-.34)))),8.);
      float edge=pow(1.-abs(N.z),4.);
      float band=exp(-abs(dot(r,normalize(vec3(.27,.9,.23)))+.12)*7.);
      col=base*(.65+.25*diffuse+.49*high+.35*studio+.5*band)+(.14*band+.28*studio+.22*edge)*(1.-polish);
    }
    col=col*(.76+.24*ao);
    col=mix(col,wash.rgb,wash.a);
    frag=vec4(col,1.);
  }`));
  gl.linkProgram(pg);
  if(!gl.getProgramParameter(pg,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pg));
  gl.useProgram(pg);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LESS);
  const U=Object.fromEntries(['pose','eye','shift','scale','wash','delta'].map(k=>[k,gl.getUniformLocation(pg,k)]));
  const cache=new Map();
  function mesh(layer){
    if(cache.has(layer))return cache.get(layer);
    const raw=atob(layer.data), rows=[], occupied=new Set();
    const code=(x,y,z)=>x*65536+y*256+z, stride=[65536,256,1];
    for(let i=0;i<raw.length;i+=7){
      const x=(raw.charCodeAt(i)<<24)>>24,y=(raw.charCodeAt(i+1)<<24)>>24,z=(raw.charCodeAt(i+2)<<24)>>24;
      const c=[raw.charCodeAt(i+3),raw.charCodeAt(i+4),raw.charCodeAt(i+5)];
      const tag=raw.charCodeAt(i+6);
      rows.push([x,y,z,c,tag?KIT.rough[tag]:0]);occupied.add(code(x,y,z));
    }
    const f=[];
    for(const [x,y,z,col,rough] of rows){
      const pos=code(x,y,z);
      for(let a=0;a<3;a++)for(const s of [-1,1]){
        const n=pos+stride[a]*s;
        if(occupied.has(n))continue;
        f.push(x,y,z,a*2+(s+1)/2,...col,rough);
        for(let i=0;i<4;i++){
          const u=stride[(a+1)%3]*(i%2?1:-1),v=stride[(a+2)%3]*(i>=2?1:-1);
          const side=Number(occupied.has(n+u))+Number(occupied.has(n+v));
          f.push(side===2?0:1-(side+Number(occupied.has(n+u+v)))*.32);
        }
      }
    }
    const buffer=gl.createBuffer(),vao=gl.createVertexArray();
    gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(f),gl.STATIC_DRAW);
    for(const [i,width,off] of [[0,3,0],[1,1,3],[2,3,4],[3,1,7],[4,4,8]]){
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i,width,gl.FLOAT,false,48,off*4);gl.vertexAttribDivisor(i,1);
    }
    const result={vao,buffer,count:f.length/12};
    cache.set(layer,result);return result;
  }
  const I=[1,0,0,0,1,0,0,0,1],zero=[0,0,0],clear=[0,0,0,0];
  const roll=a=>[Math.cos(a),Math.sin(a),0,-Math.sin(a),Math.cos(a),0,0,0,1];
  const turn=a=>[Math.cos(a),0,-Math.sin(a),0,1,0,Math.sin(a),0,Math.cos(a)];
  const sub=(a,b)=>a.map((v,i)=>v-b[i]);
  function begin(w,h,ratio){
    const width=Math.round(w*ratio),height=Math.round(h*ratio);
    if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height}
    gl.viewport(0,0,width,height);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  }
  function view(x,y,width,height,pxPerMM,yaw,pitch){
    const s=Math.sin(yaw),c=Math.cos(yaw),a=Math.sin(pitch),b=Math.cos(pitch);
    const eye=[c,-a*s,-b*s, 0,b,-a, s,a*c,b*c];
    gl.uniformMatrix3fv(U.eye,false,eye);
    gl.uniform3f(U.shift,x/width*2-1,1-y/height*2,0);
    const draw=(layer,mm,delta=zero,pose=I,wash=clear)=>{
      const gpu=mesh(layer);
      gl.bindVertexArray(gpu.vao);
      gl.uniformMatrix3fv(U.pose,false,pose);
      gl.uniform4fv(U.wash,wash);gl.uniform3fv(U.delta,delta);
      gl.uniform3f(U.scale,mm*pxPerMM*2/width,mm*pxPerMM*2/height,mm/16000);
      gl.drawArraysInstanced(gl.TRIANGLES,0,6,gpu.count);
    };
    const project=([u,v,w])=>[x+(u*c+w*s)*pxPerMM,y-(v*b+(w*c-u*s)*a)*pxPerMM];
    const model=(record,angle,offset=zero,braked=false,wash=clear)=>{
      for(const layer of record.layers){
        let delta=offset,pose=I;
        switch(layer.motion){
          case 'roll':pose=roll(angle);break;
          case 'turn':pose=turn(-angle);break;
          case 'lift':delta=[offset[0],offset[1]+2*Math.sin(angle),offset[2]];break;
          case 'orbit':delta=[offset[0]+2*(Math.cos(angle)-1),offset[1]+2*Math.sin(angle),offset[2]];break;
          case 'clamp':if(braked)delta=[offset[0],offset[1]+2*(Math.abs(Math.sin(angle))+Math.abs(Math.cos(angle)))-3,offset[2]];break;
          case 'fixed':break;
          default:throw Error('Unknown joint '+layer.motion);
        }
        draw(layer,record.mm,delta,pose,wash);
      }
    };
    return {draw,model,project};
  }
  const center=m=>m.low.map((v,i)=>-v-m.size[i]/2);
  const frame=(m,wide,tall,yaw,pitch,spin)=>{
    let [x,y,z]=m.size;
    if(spin){
      x=y=2*Math.max(...[0,1].map(i=>Math.max(-m.low[i],m.low[i]+m.size[i])));
    }
    const s=Math.abs(Math.sin(yaw)),c=Math.abs(Math.cos(yaw)),a=Math.abs(Math.sin(pitch)),b=Math.abs(Math.cos(pitch));
    return Math.min(wide/(x*c+z*s),tall/(y*b+(x*s+z*c)*a))/m.mm;
  };
  function thumb(m,output){
    const w=output.clientWidth,h=output.clientHeight;
    begin(w,h,2);
    const yaw=.60,pitch=.29;
    const g=view(w/2,h/2,w,h,frame(m,w*.95,h*.94,yaw,pitch,false),yaw,pitch);
    g.model(m,0,center(m));
    output.width=canvas.width;output.height=canvas.height;
    output.getContext('2d').drawImage(canvas,0,0);
  }
  return {canvas,begin,view,thumb,frame,center,roll,sub};
})();

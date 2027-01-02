"use strict";
// VOX 的分面颜色在源格内解析。活动件用刚体矩阵，法线不跨格面插值。
function workshopViewer(canvas) {
  const gl = canvas.getContext("webgl2", {alpha:false, antialias:true});
  if (!gl) throw new Error("当前浏览器缺少 WebGL 2，可在工作终端直接查看 VOX。");
  const vertex = `#version 300 es
  layout(location=0) in vec3 pos;
  layout(location=1) in vec3 norm;
  layout(location=2) in vec4 pigment;
  uniform mat3 object, camera, light;
  uniform vec3 move, center;
  uniform vec2 scale;
  uniform float radius, unit, highlight;
  uniform highp int pass;
  out vec3 n, world, sun;
  flat out vec4 color;
  void main() {
    color=pigment;
    n=object*norm;
    world=object*(pos*unit)+move;
    vec3 p=world-center;
    sun=(light*p)/radius;
    sun.z*=-.5;
    vec3 q=camera*p;
    gl_Position=pass==0 ? vec4(sun,1.) : vec4(q.xy*scale,-q.z/(radius*2.),1.);
  }`;
  const fragment = `#version 300 es
  precision highp float;
  uniform highp int pass;
  uniform sampler2D depthMap;
  uniform mat3 camera, light;
  uniform float radius, unit, highlight;
  in vec3 n, world, sun;
  flat in vec4 color;
  out vec4 pixel;
  void main() {
    if(pass==0) {pixel=vec4(1.);return;}
    vec3 L=vec3(light[0].z,light[1].z,light[2].z);
    vec3 eye=vec3(camera[0].z,camera[1].z,camera[2].z);
    vec3 coord=sun*.5+.5;
    float shade=0.;
    if(max(abs(sun.x),abs(sun.y))<.996) {
      for(int i=-1;i<=1;i++) for(int j=-1;j<=1;j++)
        shade+=step(texture(depthMap,coord.xy+vec2(float(i),float(j))/1024.).r,coord.z-.0018)/9.;
    }
    if (color.a<0.) {
      float vignette=smoothstep(.0,1.75,length((world.xz)/radius));
      vec3 ivory=mix(vec3(.93,.896,.809),vec3(.866,.827,.74),vignette);
      pixel=vec4(ivory*(1.-.22*shade),1.);
      return;
    }
    float key=max(dot(n,L),0.)*(1.-.85*shade);
    float lit=.71+.105*n.y+.365*key;
    vec3 tint=color.rgb*lit*mix(vec3(.98,1.,1.04),vec3(1.04,1.018,.976),key);
    if(color.a>0.) {
      float g=pow(max(dot(n,normalize(eye+L)),0.),color.a);
      tint+=vec3(.115,.115,.103)*g*(1.-shade);
    }
    pixel=vec4(mix(tint,vec3(1.,.78,.32),highlight),1.);
  }`;
  const program=gl.createProgram();
  for(const [kind,text] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]) {
    const shader=gl.createShader(kind);
    gl.shaderSource(shader,text);
    gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program,shader);
    gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const u={};
  for(const name of ["object","camera","move","center","scale","light","radius","pass","depthMap","unit","highlight"])
    u[name]=gl.getUniformLocation(program,name);
  const vector=(k,v)=>gl.uniform3fv(u[k],v);
  const matrix=(k,v)=>gl.uniformMatrix3fv(u[k],false,v);
  const shadow=gl.createTexture(), target=gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D,shadow);
  gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,1024,1024);
  for (const p of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D,p,gl.NEAREST);
  gl.bindFramebuffer(gl.FRAMEBUFFER,target);
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,shadow,0);
  gl.drawBuffers([gl.NONE]);
  gl.readBuffer(gl.NONE);
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) throw new Error("阴影图初始化失败");
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);
  gl.enable(gl.DEPTH_TEST);
  const identity=[1,0,0,0,1,0,0,0,1];
  function basis(a,b) {
    const c=Math.cos(a),s=Math.sin(a),h=Math.cos(b),t=Math.sin(b);
    return [c,-s*t,s*h,0,h,t,s,c*t,-c*h];
  }
  matrix("light",basis(-.64,.94));
  const buf=gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER,buf);
  for(let i=0;i<3;i++) {
    gl.enableVertexAttribArray(i);
    gl.vertexAttribPointer(i,i===2?4:3,gl.FLOAT,false,40,i*12);
  }
  let scene, batches, radius, ground, maxW, maxH, dirty;
  let yaw, pitch, zoom;
  const sizeLimit=4096, maxFloats=sizeLimit*6*6*10+60;
  const array=new Float32Array(maxFloats);
  const corners=[[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]];
  function load(view) {
    scene=view;
    const [w,h,d]=view.size;
    radius=Math.hypot(w,h,d)*.71;
    maxW=Math.hypot(w,d);
    maxH=h;
    let index=0;
    const ranges=[];
    let total=0;
    for(const part of view.parts) {
      const groups=new Map();
      for(const layer of part.layers) {
        const bytes=atob(layer.cells);
        total+=bytes.length/4;
        if(total>sizeLimit) throw new Error("请检查单景格数");
        const inks=layer.colors.map(v=>[v.slice(0,6),parseInt(v.slice(6),16)]);
        const faces=new Map();
        if(layer.paint) for (const rule of layer.paint.split(" ")) {
          const [side,base,paint]=rule.split(":");
          faces.set(side+base,paint);
        }
        for(let i=0;i<bytes.length;i+=4) {
          const point=[0,1,2].map(j=>bytes.charCodeAt(i+j)+(layer.offset?.[j]||0));
          const [ink,metal]=inks[bytes.charCodeAt(i+3)];
          const group=part.split?.(point)??0;
          if(!groups.has(group)) groups.set(group,new Map());
          const bucket=groups.get(group), key=point.join();
          if(bucket.has(key)) throw new Error("格位重复 "+key);
          bucket.set(key,{point,ink,metal,faces});
        }
      }
      for(const [group,cells] of groups) {
        const first=index/10, ordered=Array.from(cells.values());
        if(part.order)ordered.sort((a,b)=>part.order(a.point)-part.order(b.point));
        for(const {point,ink,metal,faces} of ordered) {
          for(let side=0;side<6;side++) {
            const ax=side>>1, sg=side%2?1:-1, b=(ax+1)%3, c=(ax+2)%3;
            const normal=[0,0,0], adj=point.slice();
            normal[ax]=sg;adj[ax]+=sg;
            // 绳头一直是封闭格面，按绕线顺序截取完整的格。
            if(!part.order&&cells.has(adj.join())) continue;
            const color=faces.get(side+ink)||ink;
            let ao=0;
            for(const other of [b,c]) for(const sign of [-1,1]) {
              adj[other]+=sign;
              if(cells.has(adj.join())) ao++;
              adj[other]-=sign;
            }
            const strength=(1-ao*.066)*(point[1]===0?.91:1);
            const rgb=[0,2,4].map(j=>strength*parseInt(color.slice(j,j+2),16)/255);
            rgb.push(metal===2?24:metal===8?32:0);
            for(const [a,v] of corners) {
              const p=point.slice();
              if(sg>0) p[ax]++;
              p[b]+=a;p[c]+=v;
              push(p,normal,rgb);
            }
          }
        }
        const role=part.role==="frame"&&group===true?"feed":part.role;
        const points=ordered.map(v=>v.point);
        ranges.push({part,group,role,first,count:index/10-first,points,steps:part.order&&points.map(part.order)});
      }
    }
    function push(p,n,tint) {
      array.set(p,index);array.set(n,index+3);array.set(tint,index+6);index+=10;
    }
    batches=ranges;
    ground=index/10;
    for(const [a,b] of corners) push([(a-.5)*radius*100,-.01,(b-.5)*radius*100],[0,1,0],[0,0,0,-1]);
    gl.bufferData(gl.ARRAY_BUFFER,array.subarray(0,index),gl.STATIC_DRAW);
    dirty=true;
    phase=0;
    hover="";
    reset();
  }
  function reset() {
    yaw=scene.angle??.53;
    pitch=scene.elevation??.42;
    zoom=1;
    draw();
  }
  let phase=0, camera, center, scale, hover="";
  const origin=[0,0,0];
  function draw(next=phase) {
    if(!scene) return;
    dirty ||= next!==phase;
    phase=next;
    const ratio=Math.min(devicePixelRatio,2);
    const width=Math.max(1,Math.round(canvas.clientWidth*ratio)), height=Math.max(1,Math.round(canvas.clientHeight*ratio));
    if(width!==canvas.width || height!==canvas.height) {canvas.width=width;canvas.height=height;}
    const [w,h,d]=scene.size;
    const span=Math.min(width/(maxW*1.08),height/(maxH*.97+maxW*.45))*zoom;
    scale=span/ratio;
    gl.uniform2f(u.scale,2*span/width,2*span/height);
    gl.uniform1f(u.radius,radius);
    camera=basis(yaw,pitch);
    center=[w*.5,h*.49,d*.5];
    matrix("camera",camera);
    vector("center",[0,center[1],0]);
    if(dirty)for(const b of batches) {
      const p=b.part.pose(phase,b.group);
      b.visible=p?b.points.length:0;
      if(p&&b.steps) {
        const last=b.steps.findIndex(s=>b.part.exclusive?s>=p.fraction:s>p.fraction);
        if(last!==-1)b.visible=last;
      }
      if(!b.visible)continue;
      b.rotation=p.rotation||identity;
      b.offset=[p.offset[0]-center[0],p.offset[1],p.offset[2]-center[2]];
    }
    function objects() {
      for(const b of batches) {
        if(!b.visible)continue;
        matrix("object",b.rotation);vector("move",b.offset);
        gl.uniform1f(u.unit,b.part.unit||1);
        gl.uniform1f(u.highlight,hover&&hover===b.role ? .22 : 0);
        gl.drawArrays(gl.TRIANGLES,b.first,b.part.order?b.visible*36:b.count);
      }
    }
    if(dirty) {
      gl.bindTexture(gl.TEXTURE_2D,null);
      gl.bindFramebuffer(gl.FRAMEBUFFER,target);
      gl.viewport(0,0,1024,1024);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.uniform1i(u.pass,0);
      objects();
      gl.bindFramebuffer(gl.FRAMEBUFFER,null);
      gl.bindTexture(gl.TEXTURE_2D,shadow);
      dirty=false;
    }
    gl.viewport(0,0,width,height);
    gl.clearColor(.866,.827,.74,1);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.uniform1i(u.pass,1);
    objects();
    matrix("object",identity);vector("move",origin);
    gl.uniform1f(u.unit,1);
    gl.drawArrays(gl.TRIANGLES,ground,6);
    viewer.onview?.(project);
  }
  function project(x,y,z) {
    const q=[x-center[0],y-center[1],z-center[2]];
    const dot=i=>camera[i]*q[0]+camera[i+3]*q[1]+camera[i+6]*q[2];
    return [canvas.clientWidth/2+dot(0)*scale,canvas.clientHeight/2-dot(1)*scale];
  }
  // 在各部件当前的局部坐标中做射线与原格的相交测试。机架也遮挡后面的操作点。
  function hit(x,y) {
    const u=(x-canvas.clientWidth/2)/scale, v=(canvas.clientHeight/2-y)/scale;
    let best=Infinity, role="";
    for(const b of batches) {
      if(!b.visible)continue;
      const ro=[0,0,0], rd=[0,0,0], unit=b.part.unit||1;
      for(let i=0;i<3;i++) {
        const j=i*3;
        const ray=camera[j]*u+camera[j+1]*v+camera[j+2]*radius*2+(i===1?center[1]:0)-b.offset[i];
        for(let k=0;k<3;k++) {
          const r=b.rotation[3*k+i]/unit;
          ro[k]+=ray*r;
          rd[k]-=camera[j+2]*r;
        }
      }
      for(let j=0;j<b.visible;j++) {
        let near=0,far=best;
        const point=b.points[j];
        for(let i=0;i<3;i++) {
          const a=point[i]-ro[i],d=rd[i];
          if(Math.abs(d)<1e-8) {
            if(a>0||a< -1){far=-1;break;}
          } else {
            const f=a/d, g=(a+1)/d;
            near=Math.max(near,Math.min(f,g));
            far=Math.min(far,Math.max(f,g));
            if(near>far)break;
          }
        }
        if(near<=far&&near<best) {best=near;role=b.role;}
      }
    }
    return role;
  }
  const fingers=new Map();
  const gap=()=>{const [p,q]=fingers.values();return Math.hypot(p.clientX-q.clientX,p.clientY-q.clientY);};
  const magnify=factor=>{zoom=Math.max(.5,Math.min(4,zoom*factor));draw();};
  let tap;
  function point(e) {
    const r=canvas.getBoundingClientRect();
    return hit(e.clientX-r.left,e.clientY-r.top);
  }
  function highlight(role) {
    if(hover===role)return;
    hover=role;
    canvas.style.cursor=role?"pointer":"";
    draw();
  }
  canvas.onpointerdown=e=>{
    if(e.button!==0)return;
    canvas.setPointerCapture(e.pointerId);
    fingers.set(e.pointerId,e);
    tap=fingers.size===1?e:null;
    highlight("");
  };
  canvas.onpointerup=e=>{
    const click=tap?.pointerId===e.pointerId;
    tap=null;
    fingers.delete(e.pointerId);
    if(click&&viewer.onpick)viewer.onpick(point(e));
  };
  canvas.onlostpointercapture=e=>{fingers.delete(e.pointerId);tap=null;};
  canvas.onpointerleave=()=>highlight("");
  canvas.onpointermove=e=>{
    const last=fingers.get(e.pointerId);
    if(!last) {
      if(!fingers.size&&viewer.canPick) {
        const role=point(e);
        highlight(viewer.canPick(role)?role:"");
      }
      return;
    }
    if(tap&&Math.hypot(tap.clientX-e.clientX,tap.clientY-e.clientY)<5)return;
    tap=null;
    const distance=fingers.size===2 && gap();
    fingers.set(e.pointerId,e);
    if(fingers.size===1) {
      yaw-=(e.clientX-last.clientX)*.009;
      pitch=Math.min(1.54,Math.max(.04,pitch+(e.clientY-last.clientY)*.009));
      draw();
    } else if(distance) magnify(gap()/distance);
  };
  canvas.addEventListener("wheel",e=>{e.preventDefault();magnify(Math.exp(-e.deltaY*.001));},{passive:false});
  const viewer={load,draw,reset,hit};
  new ResizeObserver(()=>draw()).observe(canvas);
  return viewer;
}

/* Z-up，世界单位为一格。VOX 与可视剖层由同一份整数占格生成。 */
'use strict';
class Stage {
  constructor(canvas) {
    this.canvas=canvas;
    const gl=this.gl=canvas.getContext('webgl2',{antialias:true,alpha:true,preserveDrawingBuffer:true});
    if(!gl) throw new Error('此浏览器没有启用 WebGL 2。请在支持硬件加速的浏览器查看，或在工作终端打开 VOX。');
    const vertex='#version 300 es\n'+String.raw`precision highp float;
layout(location=0) in vec4 cell;
layout(location=1) in vec4 pigment;
layout(location=2) in vec4 corner;
${clothVertex}
${hitVertex}
uniform vec3 rightAxis,upAxis,toEye;
uniform vec3 sunX,sunY,toSun;
uniform vec3 target;
uniform vec2 span;
uniform float scale,lift;
uniform vec3 hinge,prop;
uniform bool isDepth,rigged,looseEnd;
uniform vec3 knot;
uniform mat3 threadBasis;
uniform mat4 bones[32];
uniform vec3 location;
uniform vec2 heading;
flat out vec3 normal;
flat out vec4 color;
out vec3 lightUVW,worldPoint;
out float openness;

void main() {
    if(rigged)tagSurface(hitSlot,gl_VertexID/3);
    else tagVoxel(ivec3(cell.xyz),gl_InstanceID);
    vec3 p;
    if(rigged) {
      // 终端网格的坐标为横、高、纵，恢复为营地的横、纵、高。每个生物格占半个世界格。
      mat4 bone=bones[int(cell.w)];
      mat2 face=mat2(heading.x,heading.y,-heading.y,heading.x);
      p=(bone*vec4(cell.xyz,1.)).xzy*.5;
      p.xy=face*p.xy;
      p+=location;
      normal=mat3(bone)*corner.xyz;
      normal=normal.xzy;
      normal.xy=face*normal.xy;
      color=vec4(pigment.rgb/255.,0.);
      openness=1.;
    } else {
    int side=int(cell.w);
    int axis=side/2;
    int a=(axis+1)%3;
    int b=(axis+2)%3;
    int i=gl_VertexID;
    bool positive=(side&1)!=0;
    int j=positive?i:((i&1)<<1)+((i&2)>>1);
    vec3 delta=vec3(0.);
    delta[axis]=positive?1.:0.;
    delta[a]=float(j&1);
    delta[b]=float(j>>1);
    p=(cell.xyz-vec3(128,128,16)+delta)*scale;
    normal=vec3(0.);
    normal[axis]=positive?1.:-1.;
    if(looseEnd) {
        p=knot+threadBasis*(p-vec3(.5,.5,0.));
        normal=threadBasis*normal;
    }else if(lift!=0.) {
        mat2 turn=mat2(cos(lift),sin(lift),-sin(lift),cos(lift));
        p.yz=hinge.yz+turn*(p.yz-hinge.yz);
        normal.yz=turn*normal.yz;
    }
    p+=prop;
    color=vec4(pigment.rgb/255.,pigment.a);
    openness=corner[j]/255.;
    }
    p=drape(p.xzy).xzy;
    worldPoint=p;
    vec3 L=p-vec3(0.,0.,25.);
    vec3 lightPos=vec3(dot(L,sunX)/105.,dot(L,sunY)/115.,-dot(L,toSun)/160.);
    lightUVW=lightPos*.5+.5;
    vec3 v=p-target;
    vec3 camera=vec3(2.*dot(v,rightAxis)/span.x,2.*dot(v,upAxis)/span.y,-dot(v,toEye)/240.);
    gl_Position=vec4(isDepth?lightPos:camera,1.);
}`;
    const fragment='#version 300 es\n'+String.raw`
precision highp float;
precision highp sampler2DShadow;
uniform sampler2DShadow sunDepth;
uniform vec3 toEye,toSun;
uniform bool raw;
flat in vec3 normal;
flat in vec4 color;
in vec3 lightUVW,worldPoint;
uniform bool fabricActive;
in float openness;
${hitFragment}
layout(location=0) out vec4 pixel;

float shadow(vec3 p, float angle) {
    float bias=.00028+.00040*min(2.5,(1.-angle)/max(.10,angle));
    float answer=0.;
    vec2 texel=1./vec2(textureSize(sunDepth,0));
    for(int a=-1;a<=1;a++)
      for(int b=-1;b<=1;b++)
        answer+=texture(sunDepth, vec3(p.xy+vec2(a,b)*texel*1.27,p.z-bias));
    return answer/9.;
}

void main() {
    surfaceId=hitId;
    if(raw) { pixel=vec4(color.rgb,1.);return; }
    vec3 n=fabricActive?normalize(cross(dFdx(worldPoint),dFdy(worldPoint))):normalize(normal);
    float incidence=dot(n,toSun);
    float direct=max(0.,incidence);
    float exposure=direct>0. ? shadow(lightUVW,incidence) : 0.;
    float sky=.5+.5*n.z;
    vec3 base=pow(color.rgb,vec3(2.2));
    vec3 hemi=mix(vec3(.23,.166,.132),vec3(.52,.59,.76),sky);
    vec3 bounce=vec3(.145,.119,.093)*max(dot(n,normalize(vec3(.9,-.5,.15))),0.);
    vec3 sun=vec3(1.46,1.24,.91)*exposure*direct;
    vec3 light=(hemi+bounce)*openness*openness+sun*(.5+.5*openness);
    float rim=max(0.,dot(n,normalize(vec3(.45,1.,.7))));
    vec3 result=base*(light+.19*rim);
    if(color.a>0.) {
        float rough=color.a==8.?.37:.31;
        float spec=pow(max(0.,dot(normalize(toEye+toSun),n)),2./(rough*rough));
        result+=base*(.85*spec*exposure+.24*sky);
    }
    vec3 corrected=pow(max(result,vec3(0.)),vec3(1./2.2));
    pixel=vec4(corrected,1.);
}`;
    const compile=(type,src)=>{
      const s=gl.createShader(type);
      gl.shaderSource(s,src);
      gl.compileShader(s);
      if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    };
    const vert=compile(gl.VERTEX_SHADER,vertex);
    const program=source=>{
      const p=gl.createProgram();
      gl.attachShader(p,vert);
      gl.attachShader(p,compile(gl.FRAGMENT_SHADER,source));
      gl.linkProgram(p);
      if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      const u={};
      for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){
        const {name}=gl.getActiveUniform(p,i);
        u[name]=gl.getUniformLocation(p,name);
      }
      return {p,u};
    };
    this.main=program(fragment);
    this.shadow=program('#version 300 es\nprecision highp float;void main(){}');
    this.sun=this.axes(-32,52);
    this.side=Math.min(2048,gl.getParameter(gl.MAX_TEXTURE_SIZE));
    this.tex=gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D,this.tex);
    gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,this.side,this.side);
    for(const type of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,type,gl.LINEAR);
    for(const axis of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,axis,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL);
    this.frame=gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER,this.frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,this.tex,0);
    gl.drawBuffers([gl.NONE]);
    gl.readBuffer(gl.NONE);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw new Error('无法分配实体阴影深度图');
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    this.actors=[];
    this.instances=gl.createBuffer();
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.CULL_FACE);
    gl.clearColor(0,0,0,0);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.instances);
    for(let i=0;i<3;i++) {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribDivisor(i,1);
    }
    this.cache=new Map();
    this.hidden=new Set();
    this.lift=0;
    this.raw=false;
    this.yaw=32;
    this.pitch=26;
    this.width=155;
    this.origin=[0,0,18];
    this.epoch=0;
  }
  axes(horizontal,vertical) {
    const a=horizontal*Math.PI/180,b=vertical*Math.PI/180;
    const c=Math.cos(a),s=Math.sin(a),v=Math.cos(b),w=Math.sin(b);
    return [[c,s,0],[-s*w,c*w,v],[s*v,-c*v,w]];
  }
  async load(data) {
    const id=++this.epoch;
    let bytes=this.cache.get(data.config);
    if(!bytes) {
      const zipped=Uint8Array.from(atob(data.faces),v=>v.charCodeAt(0));
      const raw=new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip'));
      bytes=new Uint8Array(await new Response(raw).arrayBuffer());
      if(data.parts.reduce((n,g)=>n+(g.n+(g.section?.n??0))*12,0)!==bytes.length)throw new Error('模型数据长度不符');
      this.cache.set(data.config,bytes);
    }
    if(id!==this.epoch)return false;
    this.actors=[];
    this.obstacle(null);
    this.section=false;
    this.trunk=null;
    this.data=data;
    this.fabric=data.parts.find(g=>g.motion?.type==='cloth');
    this.wind=this.fabric?new WindCloth(this.fabric.motion):null;
    this.windTrack=this.windSample=null;
    this.bytes=bytes;
    this.hidden=new Set();
    this.lift=0;
    const gl=this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER,this.instances);
    gl.bufferData(gl.ARRAY_BUFFER,bytes,gl.STATIC_DRAW);
    this.needsShadow=true;
    return true;
  }
  // One pose per actor frame. Rewinding reuses the original cloth positions.
  sampleWind(f,fps) {
    if(!this.wind)return;
    if(!this.windTrack)this.windTrack={solver:new WindCloth(this.fabric.motion),samples:[]};
    const {solver,samples}=this.windTrack;
    while(samples.length<=f){
      solver.advance(1/fps,.48);
      samples.push(solver.offsets.slice());
    }
    this.windSample={offsets:samples[f],rect:solver.rect,across:solver.across};
  }
  obstacle(entry) {
    if(this.broken===entry)return;
    const gl=this.gl;
    this.brokenBytes=null;
    if(entry) {
      if(!this.data.parts.some(g=>g.key===entry.key))throw Error('受损部件与营地不符');
      const bytes=Uint8Array.from(atob(entry.data),v=>v.charCodeAt(0));
      if(bytes.length%12)throw Error('受损部件数据不完整');
      this.damagedLayer??=gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER,this.damagedLayer);
      gl.bufferData(gl.ARRAY_BUFFER,bytes,gl.STATIC_DRAW);
      this.damagedCount=bytes.length/12;
      this.brokenBytes=bytes;
    }
    this.broken=entry;
    this.needsShadow=true;
  }
  resize() {
    const w=Math.max(1,this.canvas.clientWidth),h=Math.max(1,this.canvas.clientHeight);
    const dpr=Math.min(window.devicePixelRatio,2,3150/w,2410/h);
    const W=Math.round(w*dpr),H=Math.round(h*dpr);
    if(this.canvas.width!==W||this.canvas.height!==H) {
      this.canvas.width=W;
      this.canvas.height=H;
    }
    this.aspect=w/h;
    this.w=w;
    this.h=h;
  }
  bounds(yaw,pitch,skip=new Set()) {
    const [r,u]=this.axes(yaw,pitch);
    let xmin=1e6,xmax=-1e6,ymin=1e6,ymax=-1e6;
    const bytes=this.bytes;
    for(const g of this.data.parts) {
      if(skip.has(g)||skip.has(g.key)||skip.has('guards')&&g.key.startsWith('guard'))continue;
      const end=(g.first+g.n)*12;
      for(let j=g.first*12;j<end;j+=12) {
        const x=(bytes[j]-127.5)*g.scale,y=(bytes[j+1]-127.5)*g.scale,z=(bytes[j+2]-15.5)*g.scale;
        const a=r[0]*x+r[1]*y,b=u[0]*x+u[1]*y+u[2]*z;
        if(a<xmin)xmin=a;if(a>xmax)xmax=a;if(b<ymin)ymin=b;if(b>ymax)ymax=b;
      }
    }
    const target=r.map((v,i)=>v*(xmax+xmin)/2+u[i]*(ymax+ymin)/2);
    return {target,dx:xmax-xmin+2,dy:ymax-ymin+2};
  }
  fit(yaw,pitch,pad=1.115,skip=this.hidden) {
    const b=this.bounds(yaw,pitch,skip);
    return {yaw,pitch,origin:b.target,width:Math.max(b.dx,b.dy*this.aspect)*pad};
  }
  pose({yaw,pitch,origin,width}) {
    this.yaw=yaw;
    this.pitch=pitch;
    this.width=width;
    this.origin=origin.slice();
  }
  project(x,y,z) {
    const [r,u]=this.axes(this.yaw,this.pitch);
    const v=[x-this.origin[0],y-this.origin[1],z-this.origin[2]];
    const dot=(t)=>v[0]*t[0]+v[1]*t[1]+v[2]*t[2];
    return [this.w*(.5+dot(r)/this.width),this.h*.5-this.w*dot(u)/this.width];
  }
  // 围绕物体本身旋转；fit 返回的原点沿视线移到场景中部，投影保持不变。
  anchor(pt=[0,0,15]) {
    const n=this.axes(this.yaw,this.pitch)[2];
    const d=n.reduce((s,v,i)=>s+v*(pt[i]-this.origin[i]),0);
    this.origin=this.origin.map((v,i)=>v+n[i]*d);
  }
  pullCord(u) {
    // Two 10 cm cells slide out of the binding; the fixed hide and the crook do not stretch.
    const gl=this.gl, [x,y,z]=this.cord, len=Math.hypot(x,y,z);
    if(len<.01)return;
    if(!this.endBuffer){
      const rows=[];
      const pigment=depth=>{
        // Look up the exposed knot face on the existing rack, including its material index.
        for(let q=0;q<this.bytes.length;q+=12)
          if(this.bytes[q]===123&&this.bytes[q+1]===139&&this.bytes[q+2]===28+depth&&this.bytes[q+3]===2)
            return this.bytes.slice(q+4,q+8);
        throw Error('绳结挂点已变更，请重新核对绷皮动作。');
      };
      for(let i=0;i<2;i++){
        const rgba=pigment(1-i);
        for(let side=0;side<6;side++){
          if(side===4+i||side<4)rows.push(128,128,16+i,side,...rgba,255,255,255,255);
        }
      }
      this.endBuffer=gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER,this.endBuffer);
      this.endBytes=new Uint8Array(rows);
      gl.bufferData(gl.ARRAY_BUFFER,this.endBytes,gl.STATIC_DRAW);
    }else gl.bindBuffer(gl.ARRAY_BUFFER,this.endBuffer);
    const k=Math.hypot(x,y),a=-y/k,b=x/k,h=-x/len,l=-y/len,v=-z/len;
    gl.uniform1i(u.looseEnd,1);
    gl.uniform1f(u.scale,1);
    gl.uniform3f(u.knot,-4.5+x,11+y,13.22+z);
    gl.uniformMatrix3fv(u.threadBasis,false,[a,b,0,-v*b,v*a,h*b-l*a,h,l,v]);
    for(let i=0;i<3;i++)gl.vertexAttribPointer(i,4,gl.UNSIGNED_BYTE,false,12,4*i);
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,10);
    gl.uniform1i(u.looseEnd,0);
  }
  pass(shader,depth) {
    const gl=this.gl,{p,u}=shader;
    const [r,b,n]=this.axes(this.yaw,this.pitch);
    gl.useProgram(p);
    gl.uniform1i(u.isDepth,depth);
    gl.uniform3fv(u.target,this.origin);
    gl.uniform2f(u.span,this.width,this.width/this.aspect);
    gl.uniform3fv(u.rightAxis,r);
    gl.uniform3fv(u.upAxis,b);
    gl.uniform3fv(u.toEye,n);
    gl.uniform3fv(u.sunX,this.sun[0]);
    gl.uniform3fv(u.sunY,this.sun[1]);
    gl.uniform3fv(u.toSun,this.sun[2]);
    if(!depth) {
      surfaceProbe(this.canvas)?.bindCell(u.probeCell);
      gl.uniform1i(u.raw,this.raw);
      gl.uniform1i(u.sunDepth,0);
    }
    gl.bindVertexArray(null);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.instances);
    gl.uniform1i(u.rigged,0);
    const [x,y]=this.data.box;
    gl.uniform3f(u.hinge,x,y+5,6);
    for(let slot=0;slot<this.data.parts.length;slot++){
      const g=this.data.parts[slot];
      if(this.hidden.has(g)||this.hidden.has(g.key)||this.hidden.has('guards')&&g.key.startsWith('guard'))continue;
      if(!depth)gl.uniform1i(u.hitSlot,slot+1);
      if(g===this.fabric)bindCloth(gl,u,this.windSample??this.wind);
      gl.uniform1f(u.scale,g.scale);
      gl.uniform1f(u.lift,g.key==='lid'?-this.lift*94*Math.PI/180:0);
      const changed=this.broken?.key===g.key;
      if(changed)gl.bindBuffer(gl.ARRAY_BUFFER,this.damagedLayer);
      const visible=this.section&&g.section?g.section:g;
      const start=changed?0:visible.first*12;
      for(let i=0;i<3;i++)gl.vertexAttribPointer(i,4,gl.UNSIGNED_BYTE,false,12,start+4*i);
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,changed?this.damagedCount:visible.n);
      if(g===this.fabric)bindCloth(gl,u,null);
      if(changed)gl.bindBuffer(gl.ARRAY_BUFFER,this.instances);
    }
    const extras=this.data.parts.length;
    if(this.trunk){
      if(!depth)gl.uniform1i(u.hitSlot,extras+1);
      if(!this.tree){
        const bytes=Uint8Array.from(atob(CAMP_TRUNK),v=>v.charCodeAt(0));
        this.tree=gl.createBuffer();this.treeCount=bytes.length/12;this.treeBytes=bytes;
        gl.bindBuffer(gl.ARRAY_BUFFER,this.tree);
        gl.bufferData(gl.ARRAY_BUFFER,bytes,gl.STATIC_DRAW);
      }else gl.bindBuffer(gl.ARRAY_BUFFER,this.tree);
      gl.uniform1f(u.lift,0);
      gl.uniform1f(u.scale,1);
      gl.uniform3fv(u.prop,this.trunk);
      for(let i=0;i<3;i++)gl.vertexAttribPointer(i,4,gl.UNSIGNED_BYTE,false,12,4*i);
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP,0,4,this.treeCount);
      gl.uniform3f(u.prop,0,0,0);
    }
    if(this.cord){
      if(!depth)gl.uniform1i(u.hitSlot,extras+2);
      this.pullCord(u);
    }
    if(this.actors.length) {
      gl.uniform1i(u.rigged,1);
      for(const [i,actor] of this.actors.entries()) {
        if(!depth)gl.uniform1i(u.hitSlot,extras+3+i);
        if(this.onlyLead&&actor!==this.actors[0]||this.noPlayer&&actor.id==='Lumi')continue;
        const {mesh,bones,position,yaw}=actor;
        gl.bindVertexArray(mesh.vao);
        gl.uniform3fv(u.location,position);
        const angle=yaw*Math.PI/180;
        gl.uniform2f(u.heading,Math.cos(angle),Math.sin(angle));
        gl.uniformMatrix4fv(u['bones[0]'],false,bones);
        if(actor.retained){
          for(const [first,n] of mesh.arrow)gl.drawArrays(gl.TRIANGLES,first,n);
        }else gl.drawArrays(gl.TRIANGLES,0,mesh.size);
      }
      gl.bindVertexArray(null);
    }
  }
  draw() {
    if(!this.data)return;
    const gl=this.gl;
    if(this.needsShadow&&!this.raw) {
      gl.bindFramebuffer(gl.FRAMEBUFFER,this.frame);
      gl.bindTexture(gl.TEXTURE_2D,null);
      gl.viewport(0,0,this.side,this.side);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      this.pass(this.shadow,true);
      this.needsShadow=false;
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    const probe=surfaceProbe(this.canvas);
    probe?.begin(gl,this.canvas.width,this.canvas.height);
    gl.bindTexture(gl.TEXTURE_2D,this.tex);
    gl.viewport(0,0,this.canvas.width,this.canvas.height);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    this.pass(this.main,false);
    probe?.finish();
  }
}

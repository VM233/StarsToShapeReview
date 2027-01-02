'use strict';
// Metres in glTF space. Playback, reverse scrubbing and video capture sample the same scene.
function frostScene(canvas, data) {
  const gl = canvas.getContext('webgl2',{alpha:false,antialias:true,stencil:true});
  if(!gl)throw Error('此设备没有 WebGL 2。可切换到视频查看投掷与爆炸。');
  const {fps,dig,leap,land,release,contact,end,radius,duration,pulse}=data;
  const {sin,cos,PI,min,max,abs,sqrt}=Math, tau=2*PI;
  const unpack=(s,T)=>new T(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);
  const poses=unpack(data.poses,Float32Array),grips=unpack(data.grips,Float32Array);
  const I=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
  const clamp=x=>max(0,min(1,x));
  const ramp=(a,b,x)=>{const t=clamp((x-a)/(b-a));return t*t*(3-2*t)};
  const blend=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
  const start=Array.from(grips.subarray(release*16+12,release*16+15));
  const target=[0,.825,8],flight=(contact-release)/fps;
  function center(k) {
    if(k<=release)return Array.from(grips.subarray(k*16+12,k*16+15));
    const t=(k-release)/fps,p=blend(start,target,t/flight);
    p[1]+=4.905*t*(flight-t);
    return p;
  }
  function program(vs,fs) {
    const p=gl.createProgram();
    for(const [type,src] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
      const s=gl.createShader(type);
      gl.shaderSource(s,'#version 300 es\nprecision highp float;\n'+src);
      gl.compileShader(s);
      if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
      gl.attachShader(p,s);gl.deleteShader(s);
    }
    gl.linkProgram(p);
    if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
    const locations=new Map();
    for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){
      const name=gl.getActiveUniform(p,i).name.replace('[0]','');
      locations.set(name,gl.getUniformLocation(p,name));
    }
    return {p,u:name=>locations.get(name)};
  }
  const projection=`
    uniform vec3 eye, right, up, pivot;
    uniform vec2 span;
    vec4 project(vec3 p){
      vec3 d=p-pivot;
      return vec4(dot(d,right)/span.x,dot(d,up)/span.y,-dot(d,eye)/2048.,1.);
    }`;
  const floor=program(projection+`
    out vec3 pos;
    void main(){
      vec2 xy=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
      vec3 world=pivot+right*xy.x*span.x+up*xy.y*span.y;
      pos=world-eye*(world.y/eye.y);
      gl_Position=vec4(xy,clamp(project(pos).z,-.999,.999),1.);
    }`,`
    in vec3 pos;
    uniform vec3 pivot;
    out vec4 color;
    float hash(vec2 p){
      vec3 p3=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
      p3+=dot(p3,p3.yzx+33.33);
      return fract((p3.x+p3.y)*p3.z);
    }
    void main(){
      // Ten-centimetre snow and exposed slate. No animated decals.
      vec2 tile=floor(pos.xz*10.);
      float bed=hash(floor(tile*.125));
      float chips=hash(floor((tile+2.)*.333));
      float grain=hash(tile);
      float snow=bed*.37+chips*.45+grain*.18;
      vec3 c=mix(vec3(.23,.30,.38),vec3(.34,.42,.49),snow);
      if(snow>.78)c+=vec3(.056,.064,.067);
      vec2 d=(tile+.5)*.1-pivot.xz;
      float depth=dot(d,d);
      color=vec4(mix(vec3(.071,.11,.16),c,1./(1.+.021*depth)),1.);
    }`);
  const solid=program(projection+`
    layout(location=0) in vec3 v;
    layout(location=1) in vec3 n;
    layout(location=2) in vec3 albedo;
    layout(location=3) in float joint;
    layout(location=4) in vec3 offset;
    layout(location=5) in vec3 size;
    layout(location=6) in vec3 spin;
    layout(location=7) in vec4 ink;
    uniform mat4 skin[24],object;
    uniform bool rig,shadow;
    uniform float iceOpacity;
    out vec3 normal,position;
    flat out vec4 paint;
    flat out float grazing;
    mat3 rotate(vec3 a){
      vec3 s=sin(a),c=cos(a);
      return mat3(c.z,s.z,0,-s.z,c.z,0,0,0,1)*mat3(c.y,0,-s.y,0,1,0,s.y,0,c.y)*mat3(1,0,0,0,c.x,s.x,0,-s.x,c.x);
    }
    void main(){
      grazing=0.;
      if(rig){
        mat4 bone=skin[int(joint)];
        position=(bone*vec4(v*.05,1)).xyz;
        normal=mat3(bone)*n;
        paint=vec4(albedo,0.);
      }else{
        mat3 rot=rotate(spin);
        position=(object*vec4(offset+rot*(v*size),1)).xyz;
        normal=mat3(object)*rot*n;
        paint=ink;
        if(iceOpacity>0.){
          vec3 radial=mat3(object)*normalize(offset);
          grazing=1.-smoothstep(.08,.60,abs(dot(eye,radial)));
        }
      }
      if(shadow)position=vec3(position.x+position.y*.49,.004,position.z-position.y*.36);
      gl_Position=project(position);
    }`,`
    in vec3 normal,position;
    flat in vec4 paint;
    flat in float grazing;
    uniform float iceOpacity;
    uniform bool shadow;
    uniform vec3 eye;
    out vec4 color;
    void main(){
      if(shadow){color=vec4(.048,.089,.143,iceOpacity>0.?.20:.42);return;}
      vec3 l=normalize(vec3(-.49,1.,.36));
      vec3 n=normalize(normal);
      float diffuse=max(0.,dot(l,n));
      float rim=max(0.,dot(normalize(vec3(.66,.49,-.75)),n));
      float side=max(0.,dot(normalize(vec3(1.,.37,.56)),n));
      if(iceOpacity>0.){
        // A single flat tint per face. The ground and hands are already in
        // the colour buffer. Milky cracks transmit less than clear ice.
        float milk=smoothstep(.66,.88,paint.r);
        float edge=pow(1.-clamp(dot(eye,n),0.,1.),5.);
        vec3 sky=mix(vec3(.58,.79,.95),vec3(.96,1.,1.),max(0.,n.y));
        vec3 c=paint.rgb*(vec3(.63,.78,.91)+.48*diffuse+.14*side);
        c=mix(c,sky,.024+.045*edge+.40*grazing);
        float a=mix(iceOpacity,.85,max(milk,grazing));
        color=vec4(min(c,vec3(1.)),a);
        return;
      }
      float ao=mix(.68,1.,smoothstep(0.,.56,position.y));
      vec3 base=paint.rgb*(vec3(.55,.65,.8)+vec3(.57,.54,.43)*diffuse+vec3(.14,.13,.16)*side);
      base+=vec3(.17,.28,.35)*rim*rim;
      base=min(base,vec3(.86))+.14*(1.-exp(-max(base-.86,vec3(0.))*5.));
      color=vec4(base*mix(ao,1.,paint.a),1.);
    }`);
  function input(slot,size,array,type,normalized=false,divisor=0,stride=0,offset=0){
    if(array){
      gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER,array,gl.STATIC_DRAW);
    }
    gl.enableVertexAttribArray(slot);
    gl.vertexAttribPointer(slot,size,type,normalized,stride,offset);
    gl.vertexAttribDivisor(slot,divisor);
  }
  const yeti=gl.createVertexArray();
  gl.bindVertexArray(yeti);
  input(0,3,unpack(data.positions,Int8Array),gl.BYTE);
  input(1,3,unpack(data.normals,Int8Array),gl.BYTE);
  input(2,3,unpack(data.colors,Uint8Array),gl.UNSIGNED_BYTE,true);
  input(3,1,unpack(data.joints,Uint8Array),gl.UNSIGNED_BYTE);
  const indices=unpack(data.indices,Uint16Array);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,indices,gl.STATIC_DRAW);
  const cube=[],normals=[];
  for(let axis=0;axis<3;axis++)for(const sign of [-1,1]){
    for(const i of [0,1,3,0,3,2]){
      const v=[0,0,0],n=[0,0,0];
      n[axis]=sign;v[axis]=sign*.5;
      v[(axis+1)%3]=sign*((i&1)-.5);v[(axis+2)%3]=(i>>1)-.5;
      cube.push(...v);normals.push(...n);
    }
  }
  function batch(capacity){
    const vao=gl.createVertexArray(),buf=gl.createBuffer(),rows=new Float32Array(13*capacity);
    let used=0;
    gl.bindVertexArray(vao);
    input(0,3,new Float32Array(cube),gl.FLOAT);
    input(1,3,new Float32Array(normals),gl.FLOAT);
    gl.bindBuffer(gl.ARRAY_BUFFER,buf);
    gl.bufferData(gl.ARRAY_BUFFER,rows.byteLength,gl.DYNAMIC_DRAW);
    for(let i=0;i<4;i++)input(4+i,i===3?4:3,null,gl.FLOAT,false,1,52,i*12);
    return {
      reset(){used=0},
      add(x,y,z,w,h,d,r,g,b,exposure=0,ax=0,ay=0,az=0){
        rows.set([x,y,z,w,h,d,ax,ay,az,r,g,b,exposure],used++*13);
      },
      upload(){
        gl.bindBuffer(gl.ARRAY_BUFFER,buf);
        if(used)gl.bufferSubData(gl.ARRAY_BUFFER,0,rows,0,used*13);
      },
      draw(matrix){
        if(!used)return;
        gl.uniformMatrix4fv(solid.u('object'),false,matrix);
        gl.bindVertexArray(vao);
        gl.drawArraysInstanced(gl.TRIANGLES,0,36,used);
      }
    };
  }
  const noise=i=>{const v=sin(i*57.721+1.971)*9014.713;return v-Math.floor(v)};
  const rock=[.20,.30,.39],blue=[.32,.57,.73],ice=[.54,.78,.88],rime=[.77,.91,.95],snow=[.95,.98,.97];
  const chips=batch(850);
  function solidIce(cells,origin){
    const mesh=batch(cells.length);
    for(const [x,y,z,r,g,b] of cells){
      mesh.add(x*.05-origin[0],y*.05-origin[1],z*.05-origin[2],.05,.05,.05,r/255,g/255,b/255,.70);
    }
    mesh.upload();
    return mesh;
  }
  const bomb=solidIce(data.ice,[0,0,0]);
  // The fracture boundaries were cut through the full VOX, including its
  // interior. Each fragment keeps its own pivot and rigid spin until impact.
  const shards=data.shards.map((cells,i)=>{
    const [x,y,z]=[0,1,2].map(axis=>cells.reduce((s,v)=>s+v[axis],0)*.05/cells.length);
    const mesh=solidIce(cells,[x,y,z]),pose=I.slice();
    const speed=2.3+noise(i+64)*3.8;
    const vx=x*speed,vy=1.25+y*2.2+noise(i)*2.65,vz=z*speed+.65;
    const pitch=(noise(i+8)-.5)*15,turn=(noise(i+27)-.5)*9;
    return age=>{
      const t=age;
      const height=target[1]+y+vy*t-4.905*t*t;
      if(height<.11)return;
      const c=cos(pitch*t),s=sin(pitch*t),u=cos(turn*t),v=sin(turn*t);
      pose.set([u,0,-v,0,v*s,c,u*s,0,v*c,-s,u*c,0,x+vx*(t+.028),height,target[2]+z+vz*(t+.028),1]);
      mesh.draw(pose);
    };
  });

  function block(x,y,z,size,rgb,spin=0,yaw=0,roll=0){
    chips.add(x,y,z,size,size,size,...rgb,.75,spin,yaw,roll);
  }
  // Discrete clods, sampled from their point of release. Reverse playback
  // and a seek into the middle of a pulse never depend on prior frames.
  function scatter(t,x0,y0,z0,n,power,speed,seed,broken=false){
    if(t<0||t>1.5)return;
    for(let i=0;i<n;i++){
      const id=seed+i,a=tau*noise(id),r=.12+noise(id+103)*.21+t*speed*(.3+.7*noise(id+24));
      const size=i%9===0?.15:i%3===0?.10:.05;
      const y=y0+size*.5+power*t*(.2+.8*noise(id+51))-4.905*t*t;
      if(y<size*.5)continue;
      const x=x0+r*cos(a),z=z0+r*sin(a);
      const color=broken&&i%3!==0?(i%2?ice:blue):i%4?rime:snow;
      block(x,y,z,size,color,t*6,a,t*3);
    }
  }
  // Two knuckle prints shear a slab in front of the feet. The deep marks
  // remain flat. Lifted pieces collect along the two broken edges only.
  const pit=[];
  for(let i=-15;i<15;i++)for(let j=-9;j<11;j++){
    const x=i+.5,z=j+.5,id=i+30*j,grain=noise(id);
    const seam=abs(x-.4*z+Math.floor(z/4))<1.1||abs(z+.22*x-2)<1;
    const print=abs(abs(x)-10.5)+.84*abs(z+3.5)<5+grain;
    const rim=abs(x)+.67*abs(z)<11+grain&&abs(z+.28*x)>5.6;
    if(!print&&!seam&&!rim)continue;
    const h=!print&&rim&&grain>.23?(grain>.8?2:1):0;
    pit.push({x:x*.1,z:2+z*.1,h,rgb:h?(grain>.73?snow:ice):print?rock:blue});
  }
  function extraction(k){
    if(k>=dig&&k<land+12){
      for(const {x,z,h,rgb} of pit){
        if(k>=land+5+h*3)continue;
        const height=max(.01,.1*min(h,k-dig+1));
        chips.add(x,height/2,z,.1,height,.1,...rgb,.65);
      }
    }
    for(const [at,x,z,n,power,speed] of [[dig,1.12,1.54,20,2.4,1.9],[16,.52,2.17,38,4,1.75],
        [leap,.46,.05,12,1.7,1.6],[land,1.16,2.24,32,2.7,2.6]]){
      const t=(k-at)/fps;
      scatter(t,x,.012,z,n,power,speed,at*40,at===16);
      scatter(t,-x,.012,z,n,power,speed,at*40+60,at===16);
    }
    // A few flakes shear off the underside as the arms reverse, then a
    // short trail breaks away from specific source cells during flight.
    if(k<20||k>=contact+10)return;
    for(let at=20;at<contact;at++){
      const t=(k-at)/fps;
      if(t<0||t>.36)continue;
      const fast=at>=release;
      if(!fast&&at!==21&&at!==23&&at!==36&&at!==39)continue;
      const p=center(at);
      for(let i=0;i<(fast?5:3);i++){
        const id=at*17+i;
        const [x,y,z]=data.ice[Math.floor(noise(id)*data.ice.length)];
        const a=fast?tau*(at-release)/(contact-release):0;
        const px=p[0]+x*(.05+.07*t);
        const py=p[1]+(cos(a)*y-sin(a)*z)*.05-.6*t-4.905*t*t;
        const pz=p[2]+(sin(a)*y+cos(a)*z)*.05+(fast?5.4:0)*t;
        if(py>.05)block(px,py,pz,i===0&&t<.2?.1:.05,i%3?rime:ice,t*7,at);
      }
    }
  }

  // A cross-section sweeps outwards as it tapers, like the overhanging
  // glacier spurs in the world. Consecutive sections overlap by a full cell.
  // Positions, lean and widths are on the ten-centimetre ground lattice.
  const spurs=[
    [-8,-8,-7,-3,16,3.7],[-8,-8,-2,-8,11,2.6],[-9,-6,-7, 2,7,2.2],
    [ 3,-6, 2,-8,20,4.1],[ 4,-6, 7,-4,13,3.1],[ 0,-6,-3,-6,8,2.2],
    [12, 2, 6, 1,12,3.3],[13, 4, 3, 4,7,2.1],
    [-6, 9,-4, 6, 9,3.2],[-8, 8,-6, 2,5,2.1],[ 3,13,2,5,6,2.1]
  ];
  const limit=Math.ceil(radius*10),fieldCells=[],crystals=new Map();
  const cellId=(x,z)=>(x+limit)*limit*2+z+limit;
  for(const [x0,z0,dx,dz,h,w] of spurs){
    for(let y=0;y<h;y++){
      const t=y/h,width=max(1.02,w*(1-t*t));
      const ax=x0+Math.round(dx*t),az=z0+Math.round(dz*t);
      for(let u=-4;u<=4;u++)for(let v=-4;v<=4;v++){
        const a=abs(u),b=abs(v),edge=max(a,b,.72*(a+b));
        if(edge>=width||y===h-1&&a+b>0)continue;
        const i=ax+u,j=az+v,id=cellId(i,j);
        const key=id*32+y;
        // Blue on the fracture plane, pale on the torn edge. The same
        // lateral facet continues from one step to the next.
        const rgb=t>.91||u+v<-width*.96?snow:t>.76||u-v>width*.53?rime:
          u+v>=width*.70?[.38,.68,.84]:t<.38?blue:ice;
        crystals.set(key,{x:(i+.5)*.1,z:8+(j+.5)*.1,y,h,rgb,
          delay:.008*sqrt(x0*x0+z0*z0)+.05});
      }
    }
  }
  const columns=batch(2*(2*limit)**2+crystals.size);
  // The thin sheet marks the entire affected area. Only individual slab
  // edges trap snow. A continuous raised border would read as a wall.
  const plates=Array.from({length:43},(_,i)=>[(noise(150+i)-.5)*2*limit,(noise(520+i)-.5)*2*limit]);
  const shadows=new Set();
  for(const {x,y,z} of crystals.values()){
    shadows.add(cellId(Math.floor(x*10+y*.41),Math.floor((z-8)*10-y*.32)));
  }
  for(let i=-limit;i<limit;i++)for(let j=-limit;j<limit;j++){
    const x=i+.5,z=j+.5,d=sqrt(x*x+z*z),id=cellId(i,j);
    const grain=noise(id+401),rough=noise(47*Math.floor(i/3)+Math.floor(j/3)+82);
    const margin=radius*10-d;
    if(margin<0)continue;
    let nearest=Infinity,next=Infinity,plate=0;
    for(let s=0;s<plates.length;s++){
      const [a,b]=plates[s],value=(x-a)**2+(z-b)**2;
      if(value<nearest){next=nearest;nearest=value;plate=s}
      else if(value<next)next=value;
    }
    const seam=sqrt(next)-sqrt(nearest),split=seam<.76;
    const drift=margin<rough*5+1&&noise(plate+14)>.47&&seam>.64;
    const step=drift?1+(rough>.71?1:0):margin<1.2+rough*3||split?0:noise(plate+771)>.58?1:0;
    const rgb=drift?(grain>.48?snow:rime):split?[.22,.42,.60]:seam<1.32?rime:
      [[.36,.63,.78],[.36,.57,.71],[.53,.77,.87],[.29,.53,.71]][plate%4];
    fieldCells.push({x:x*.1,z:8+z*.1,step,split,drift,rgb,id,grain,shaded:shadows.has(id),
      delay:.007*d+.036*rough+.025*noise(plate),
      thaw:duration-.48+.22*noise(plate+7)+.15*rough+.11*grain});
  }
  function freeze(age){
    if(age<0||age>=duration)return;
    const time=age+1/fps;
    scatter(time,0,.074,8,145,5.7,5.1,820,true);
    // The leading fragments kick snow sideways at the contact plane.
    for(const [x,z] of [[-.55,8],[.55,8],[0,8.58],[0,7.42]])
      scatter(time,x,.012,z,24,2.8,4.3,504+Math.round(300*x+50*z));
    for(const {x,z,step,split,drift,rgb,delay,id,grain,shaded,thaw} of fieldCells){
      const t=time-delay,beat=age%pulse+1/fps-delay;
      if(t<0||age>=thaw)continue;
      const crest=beat>=0&&beat<.16;
      const lift=crest&&(split||drift)?1:0;
      const top=max(.012,.1*(step+lift));
      const base=split&&crest?rime:rgb;
      const shade=shaded&&t>.24&&age<duration-.39?.71:1;
      columns.add(x,top/2,z,.1,top,.1,base[0]*shade,base[1]*shade,base[2]*shade,.6);
      if(beat>=0&&beat<.6&&(split||drift)&&grain>.86){
        const y=top+.05+beat*(1.2+1.65*noise(id+4))-4.905*beat*beat;
        if(y>top+.04)block(x,y,z,grain>.96?.10:.05,snow,beat*4,grain*3);
      }
    }
    for(const {x,z,y,h,rgb,delay} of crystals.values()){
      const t=time-delay;
      if(t<0)continue;
      const beat=t%pulse;
      const build=ramp(0,.22,t);
      const heave=ramp(0,.12,beat)*(1-ramp(.15,.55,beat));
      const full=t<pulse?1-.31*ramp(.44,.87,t):.69+.26*heave;
      const rise=Math.round(h*build*full*ramp(duration,duration-.51,age));
      const level=y+rise-h;
      if(level>=0)columns.add(x,(level+.5)*.1,z,.1,.1,.1,...rgb,.47);
    }
  }
  function draw(k,camera,angles,zoom,fx){
    const aspect=canvas.width/canvas.height,age=(k-contact)/fps;
    const item=camera==='item',active=!item&&k>=dig&&k<contact;
    const p=item?[0,1.04,0]:center(min(contact,k));
    // Hold the whole silhouette through extraction and the arch. Frame the
    // knuckle landing and shattering ice together, then push in on the field.
    const lift=ramp(12,26,k),arch=ramp(21,35,k),wide=ramp(35,contact,k);
    const field=ramp(contact+9,contact+46,k);
    let pivot=blend([0,1.36+.84*lift, .59+.32*ramp(6,17,k)-1.46*arch],[0,1.83,4.85],wide);
    pivot=blend(pivot,[0,.88,8],field);
    let yaw=.77+.29*ramp(7,19,k)-.36*arch+.52*wide-.20*field;
    let tilt=.16-.07*lift+.22*wide+.21*field;
    let half=1.91+.81*lift+.91*wide-1.55*field;
    if(camera==='wide'){pivot=[0,1.96,3.65];yaw=1.28;tilt=.27;half=3.97}
    if(camera==='hand'){pivot=[0,2.16,.25];yaw=.84;tilt=.11;half=2.84}
    if(camera==='burst'){pivot=[0,.74,8];yaw=.36;tilt=.48;half=2.13}
    if(item){pivot=p;yaw=.63;tilt=.34;half=1.24}
    const fit=camera==='wide'?1.83:item?1:camera==='track'?1.48+.21*wide*(1-field):1.48;
    half*=max(1,fit/aspect)/zoom;
    yaw+=angles[0];tilt=max(.065,min(1.52,tilt+angles[1]));
    const right=[cos(yaw),0,-sin(yaw)],eye=[sin(yaw)*cos(tilt),sin(tilt),cos(yaw)*cos(tilt)];
    const up=[-sin(yaw)*sin(tilt),cos(tilt),-cos(yaw)*sin(tilt)];
    function use(shader){
      gl.useProgram(shader.p);
      for(const [name,v] of Object.entries({pivot,right,eye,up}))gl.uniform3fv(shader.u(name),v);
      gl.uniform2f(shader.u('span'),half*aspect,half);
    }
    const show=fx&&!item;
    chips.reset();columns.reset();
    if(show){
      extraction(k);
      freeze(age);
    }
    chips.upload();columns.upload();
    gl.viewport(0,0,canvas.width,canvas.height);
    gl.enable(gl.DEPTH_TEST);gl.clearStencil(0);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT|gl.STENCIL_BUFFER_BIT);
    use(floor);
    gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
    use(solid);
    const frame=k<=end?k:end+1+(k-end-1)%data.idle;
    gl.uniformMatrix4fv(solid.u('skin'),false,poses,frame*384,384);
    const hold=min(k,release)*16;
    const body=item?I.slice():grips.slice(hold,hold+16);
    if(active&&k>release){
      const a=tau*(k-release)/(contact-release),c=cos(a),s=sin(a);
      for(let i=0;i<12;i+=4){
        const y=body[i+1],z=body[i+2];
        body[i+1]=c*y-s*z;body[i+2]=s*y+c*z;
      }
    }
    body.set(p,12);
    function opaque(shadow){
      gl.uniform1i(solid.u('shadow'),shadow);
      gl.uniform1f(solid.u('iceOpacity'),0);
      if(!item){
        gl.uniform1i(solid.u('rig'),true);
        gl.bindVertexArray(yeti);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0);
      }
      gl.uniform1i(solid.u('rig'),false);
      columns.draw(I);chips.draw(I);
      if(show&&age>=0&&age<1.4)for(const shard of shards)shard(age);
    }
    gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.STENCIL_TEST);gl.stencilFunc(gl.EQUAL,0,255);gl.stencilOp(gl.KEEP,gl.KEEP,gl.INCR);
    gl.depthMask(false);opaque(true);
    if(active||item){
      gl.uniform1f(solid.u('iceOpacity'),data.iceOpacity);
      bomb.draw(body);
    }
    gl.depthMask(true);
    gl.disable(gl.STENCIL_TEST);gl.disable(gl.BLEND);
    opaque(false);
    if(active||item){
      // Write the front interface once. With per-cube alpha blending the
      // rear and interior facets would progressively hide the supporting hand.
      gl.uniform1f(solid.u('iceOpacity'),data.iceOpacity);
      gl.colorMask(false,false,false,false);
      bomb.draw(body);
      gl.colorMask(true,true,true,true);
      gl.depthFunc(gl.EQUAL);gl.enable(gl.BLEND);
      bomb.draw(body);
      gl.disable(gl.BLEND);gl.depthFunc(gl.LESS);
    }
  }
  return draw;
}

'use strict';
// Metres in glTF space. Playback, reverse scrubbing and video capture sample the same scene.
function frostScene(canvas, data) {
  const gl = canvas.getContext('webgl2',{alpha:false,antialias:true});
  if(!gl)throw Error('此设备没有 WebGL 2。可切换到视频查看投掷与爆炸。');
  const {fps,dig,leap,land,release,contact,end,radius,duration,pulse}=data;
  const {sin,cos,PI,min,max,abs,sqrt}=Math, tau=2*PI;
  const unpack=(s,T)=>new T(Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer);
  const poses=unpack(data.poses,Float32Array);
  const actorFrames=unpack(data.player.frames,Float32Array);
  const drawHand=unpack(data.player.drawHand,Float32Array);
  const gripsByActor=[data,data.player].map(actor=>unpack(actor.grips,Float32Array));
  const I=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
  const clamp=x=>max(0,min(1,x));
  const ramp=(a,b,x)=>{const t=clamp((x-a)/(b-a));return t*t*(3-2*t)};
  const blend=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
  const target=[0,.8,8],flight=(contact-release)/fps;
  let grips,projectile;
  function center(k) {
    if(k<=release)return Array.from(grips.subarray(k*16+12,k*16+15));
    const start=grips.subarray(release*16+12,release*16+15);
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
    uniform sampler2D shade;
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
      float shadow=texture(shade,(pos.xz-vec2(0.,4.))/16.+.5).r;
      color=vec4(mix(vec3(.071,.11,.16),c,1./(1.+.021*depth))*(1.-shadow),1.);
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
    out vec3 normal,position;
    flat out vec4 paint;
    mat3 rotate(vec3 a){
      vec3 s=sin(a),c=cos(a);
      return mat3(c.z,s.z,0,-s.z,c.z,0,0,0,1)*mat3(c.y,0,-s.y,0,1,0,s.y,0,c.y)*mat3(1,0,0,0,c.x,s.x,0,-s.x,c.x);
    }
    void main(){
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
      }
      if(shadow){
        vec2 projected=position.xz+vec2(.49,-.36)*position.y;
        gl_Position=vec4((projected-vec2(0.,4.))/8.,0.,1.);
        return;
      }
      gl_Position=project(position);
    }`,`
    in vec3 normal,position;
    flat in vec4 paint;
    uniform float iceOpacity;
    uniform bool shadow;
    uniform vec3 eye;
    out vec4 color;
    ${iceSurface}
    void main(){
      if(shadow){color=vec4(iceOpacity>0.?.20:.42);return;}
      vec3 l=normalize(vec3(-.49,1.,.36));
      vec3 n=normalize(normal);
      float diffuse=max(0.,dot(l,n));
      float rim=max(0.,dot(normalize(vec3(.66,.49,-.75)),n));
      float side=max(0.,dot(normalize(vec3(1.,.37,.56)),n));
      if(iceOpacity>0.){
        vec3 lit=paint.rgb*(vec3(.63,.78,.91)+.48*diffuse+.14*side);
        color=iceFace(paint.rgb,lit,n,eye,iceOpacity);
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
      get count(){return used},
      reset(){used=0},
      add(x,y,z,w,h,d,r,g,b,exposure=0,ax=0,ay=0,az=0){
        rows.set([x,y,z,w,h,d,ax,ay,az,r,g,b,exposure],used++*13);
      },
      upload(){
        gl.bindBuffer(gl.ARRAY_BUFFER,buf);
        if(used)gl.bufferSubData(gl.ARRAY_BUFFER,0,rows,0,used*13);
      },
      draw(matrix,count=used){
        if(!used)return;
        gl.uniformMatrix4fv(solid.u('object'),false,matrix);
        gl.bindVertexArray(vao);
        gl.drawArraysInstanced(gl.TRIANGLES,0,36,count);
      }
    };
  }
  const noise=i=>{const v=sin(i*57.721+1.971)*9014.713;return v-Math.floor(v)};
  const blue=[.32,.57,.73],ice=[.54,.78,.88],rime=[.77,.91,.95],snow=[.95,.98,.97];
  const chips=batch(1152),powder=batch(256),splinters=batch(256);
  const terrain=frostGround(gl,data,projection,program,input,unpack,noise);
  let patch;
  function volume(cells,origin=[0,0,0],size=.05){
    const mesh=batch(cells.length);
    for(const [x,y,z,r,g,b] of cells){
      mesh.add(x*size-origin[0],y*size-origin[1],z*size-origin[2],size,size,size,r/255,g/255,b/255,.70);
    }
    mesh.upload();
    return mesh;
  }
  const castModels=new Map();
  function objectFor(source){
    if(castModels.has(source))return castModels.get(source);
    const size=source.pitch||.05,whole=source.ice||source.shards.flat();
    const model={whole,flakes:source.flakes,mesh:volume(whole,undefined,size),size,shards:source.shards.map(fragment),
      tracks:source.tracks?.map(t=>unpack(t,Int16Array))};
    castModels.set(source,model);
    return model;
    function fragment(cells,i){
      const origin=[0,1,2].map(axis=>cells.reduce((s,v)=>s+v[axis],0)*size/cells.length);
      const keep=data.remains.indexOf(i);
      const mesh=keep<0?volume(cells,origin,size):null,pose=I.slice();
      const settled=new Map();
      // Solve contact and erosion once. Shadow, depth and colour see
      // exactly the same surviving cells, even when seeking backwards.
      let surface,visible;
      function sample(age){
        visible=0;
        const track=(model.tracks||patch.tracks)[i],last=track.length-5;
        let frame=Math.round(age*fps);
        if(frame<0||frame*5>last&&keep<0)return;
        const at=min(last,frame*5);
        const t=age/duration;
        const erosion=keep<0?0:ramp(.24+.06*(keep%3),.80+.028*keep,t);
        if(erosion>=1)return;
        // Erosion exposes the actual volume from the top down. Stabilisation
        // can end on different faces on the rock shelf and the snowy apron.
        if(keep>=0&&!settled.has(track)){
          const tilt=track[last+3]*.001;
          const sorted=cells.map(([x,y,z],id)=>[id,cos(tilt)*y-sin(tilt)*z+2.4*noise(id)])
            .sort((a,b)=>a[1]-b[1]).map(([id])=>cells[id]);
          settled.set(track,{mesh:volume(sorted,origin,size),sorted});
        }
        visible=Math.round(cells.length*(1-erosion));
        if(!visible)return;
        const rest=settled.get(track);
        const pitch=track[at+3]*.001,turn=track[at+4]*.001;
        const c=cos(pitch),s=sin(pitch),u=cos(turn),v=sin(turn);
        const x=track[at]*.001,z=track[at+2]*.001;
        let y=track[at+1]*.001;
        // Use the same moving support as the mesh. The pulse under a chunk
        // lifts the entire rigid body, including when scrubbing backwards.
        if(keep>=0){
          const half=.5*size*(abs(c)+abs(s));
          if(at===last)y=-Infinity;
          for(let n=0;n<visible;n++){
            const cell=rest.sorted[n];
            const p=cell[0]*size-origin[0],q=cell[1]*size-origin[1],r=cell[2]*size-origin[2];
            const forward=s*q+c*r;
            const ground=patch.ground(x+u*p+v*forward,target[2]+z-v*p+u*forward);
            y=max(y,ground+half-c*q+s*r);
          }
        }
        pose.set([u,0,-v,0,v*s,c,u*s,0,v*c,-s,u*c,0,x,y,target[2]+z,1]);
        surface=mesh||rest.mesh;
      }
      return {sample,draw(){if(visible)surface.draw(pose,visible)}};
    }
  }

  let outfit;
  function explorer(k,slot){
    if(!outfit)outfit=[...data.player.parts.map(p=>volume(p)),
      ...[data.player.tool,data.player.other].map(p=>volume(p.cells,undefined,p.pitch))];
    for(let i=0;i<outfit.length;i++){
      if(i===7&&slot!=='tool'||i===8&&(slot!=='other'||k<data.player.restore))continue;
      const offset=(min(k,end)*9+i)*16;
      const hand=min(k,end)*16;
      outfit[i].draw(slot==='tool'&&i===4?drawHand.subarray(hand,hand+16):actorFrames.subarray(offset,offset+16));
    }
  }

  function block(material,x,y,z,size,rgb,spin=0,yaw=0,roll=0){
    material.add(x,y,z,size,size,size,...rgb,.75,spin,yaw,roll);
  }
  // Discrete clods, sampled from their point of release. Reverse playback
  // and a seek into the middle of a pulse never depend on prior frames.
  function scatter(t,x0,y0,z0,n,power,speed,seed,broken=false){
    if(t<0||t>1.5)return;
    for(let i=0;i<n;i++){
      const id=seed+i,a=tau*noise(id),r=.12+noise(id+103)*.21+t*speed*(.3+.7*noise(id+24));
      const size=i%9===0?.15:i%3===0?.10:.05;
      const y=y0+size*.5+power*t*(.2+.8*noise(id+51))-4.905*t*t;
      if(y<-.3)continue;
      const x=x0+r*cos(a),z=z0+r*sin(a);
      if(y<patch.ground(x,z)+size*.5)continue;
      const frozen=broken&&i%3!==0;
      const color=frozen?(i%2?ice:blue):i%4?rime:snow;
      block(frozen?splinters:chips,x,y,z,size,color,t*6,a,t*3);
    }
  }
  function extraction(k,player){
    if(!player&&k>=data.detach&&k<=38){
      // The loose shoulder starts in its exact slot on the clod. It
      // separates in small clusters and falls back against the cut banks.
      for(const [x,y,z,r,g,b] of projectile.flakes){
        const id=Math.floor(x/2)*53+Math.floor(z/2);
        const at=min(k,14+Math.floor(4*noise(id)));
        const dt=(k-at)/fps,base=at*16+12;
        const dx=x*.1,dz=z*.1;
        const px=dx*(1+dt*(.73+noise(id*5)));
        const pz=grips[base+2]+dz*(1+dt*(.68+noise(id*3)));
        const py=grips[base+1]+y*.1+dt*(.23+.81*noise(id*7)-4.905*dt);
        if(py>=patch.ground(px,pz)+.049)
          chips.add(px,py,pz,.1,.1,.1,r/255,g/255,b/255,.70,dt*3,dt*noise(id)*8,dt*5);
      }
    }
    const impacts=player?[[38,.21,.06,10,1.42,1.05],[47,.22,.87,16,1.64,1.7]]:
      [[dig,.87,1.94,20,2.4,1.9],[16,.78,grips[data.detach*16+14],38,4,1.75],
       [leap,.46,.05,12,1.7,1.6],[land,1.16,2.24,32,2.7,2.6]];
    for(const [at,x,z,n,power,speed] of impacts){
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
        const [x,y,z]=projectile.whole[Math.floor(noise(id)*projectile.whole.length)];
        const a=fast?tau*(at-release)/(contact-release):0;
        const size=projectile.size;
        const px=p[0]+x*(size+.07*t);
        const py=p[1]+(cos(a)*y-sin(a)*z)*size-.6*t-4.905*t*t;
        const pz=p[2]+(sin(a)*y+cos(a)*z)*size+(fast?5.4:0)*t;
        if(py>.05)block(player||i%3===0?splinters:chips,px,py,pz,i===0&&t<.2?.1:.05,i%3?rime:ice,t*7,at);
      }
    }
  }

  // Loose snow moves in low streaks with a common wind. Gusts cross the
  // footprint in different directions at each pulse, with no radial emitter.
  function drift(age){
    if(age<0||age>=duration)return;
    const clock=age+1/fps;
    scatter(clock,0,.074,8,145,5.7,5.1,820,true);
    for(const [x,z] of [[-.55,8],[.55,8],[0,8.58],[0,7.42]])
      scatter(clock,x,.012,z,24,2.8,4.3,504+Math.round(300*x+50*z));
    for(const [n,i] of data.remains.entries()){
      const track=(projectile.tracks||patch.tracks)[i],end=track.length-5,at=track[end]*.001,z=8+track[end+2]*.001;
      const y=patch.ground(at,z);
      // At the first skip loose powder is pushed out from under the chunk.
      const hit=end/(5*fps)-10/fps;
      const xHit=track[end-50]*.001,zHit=8+track[end-48]*.001;
      scatter(age-hit,xHit,patch.ground(xHit,zHit)+.015,zHit,11,1.35,1.15,721+i*15);
      const beat=1+Math.floor(n/2);
      if(beat*pulse<duration)scatter(age-beat*pulse,at,y+.028,z,16,1.72,1.62,135+i*29,true);
    }
    // Follow the world's wind and crosswind eddies. Each grain breaks free
    // independently. Small drifting flakes do not cast hard ground shadows.
    const beat=Math.floor(age/pulse);
    for(let j=max(0,beat-1);j<=beat;j++){
      const time=age-j*pulse;
      const angle=-.38+.34*noise(270+j),dx=cos(angle),dz=sin(angle);
      for(let n=0;n<122;n++){
        const id=j*150+n;
        const delay=.76*noise(92+id)**2+(j===0?.18:0);
        const t=time-delay;
        if(t<0||t>.95)continue;
        const across=(noise(id+61)-.5)*3.95;
        const half=sqrt(radius*radius-across*across);
        const gust=sin(4.8*across-6.4*time);
        const ripple=sin(6.3*noise(id+85)+9*t+gust);
        const u=t*(4.6+noise(190+id)*2.6)+.13*gust-half;
        const v=across+.17*ripple+.11*sin(3*u+time);
        if(u*u+v*v>radius*radius||age>duration-.34*noise(id+79))continue;
        const x=dx*u-dz*v,z=8+dx*v+dz*u;
        const loft=.035+(.02+.19*noise(id+23))*(1+.42*ripple)*sin(PI*clamp((u+half)/(2*half)));
        powder.add(x,patch.air(x,z)+loft,z,.05,.05,.05,...(n%4?snow:rime),1,t*4,angle,.3*ripple);
      }
    }
  }
  function draw(k,camera,angles,zoom,fx,player=false,slot='tool'){
    const aspect=canvas.width/canvas.height,age=(k-contact)/fps;
    const item=camera==='item',active=!item&&(player||k>=data.detach)&&k<contact;
    const site=camera==='slope'?1:0;
    patch=terrain(site);
    grips=gripsByActor[+player];
    projectile=objectFor(player?data:data.ground[site].chunk);
    target[1]=player?.825:data.ground[site].chunk.bottom;
    const p=item?[0,1.04,0]:center(min(contact,k));
    // Hold the whole silhouette through extraction and the arch. Frame the
    // knuckle landing and shattering ice together, then push in on the field.
    const lift=ramp(12,26,k),arch=ramp(21,35,k),wide=ramp(35,contact,k);
    const field=ramp(contact+9,contact+46,k);
    let pivot=blend([0,1.36+.84*lift, .59+.32*ramp(6,17,k)-1.46*arch],[0,1.83,4.85],wide);
    pivot=blend(pivot,[0,.27,8],field);
    const pass=ramp(contact+28,contact+duration*fps,k);
    let yaw=.77+.29*ramp(7,19,k)-.36*arch+.52*wide-.59*field-.57*pass;
    let tilt=.21-.02*lift+.16*wide+.31*field-.18*pass;
    let half=1.91+.81*lift+.91*wide-1.55*field;
    if(player){
      const out=ramp(37,contact,k);
      pivot=blend(blend([0,1.66,.04-.62*arch],[0,1.27,4.65],out),[0,.27,8],field);
      yaw=.58+.52*arch+.12*out-.59*field-.57*pass;
      tilt=.19+.16*out+.31*field-.18*pass;
      half=1.99+1.51*out-1.42*field;
    }
    if(camera==='wide'){pivot=[0,1.96,3.65];yaw=1.28;tilt=.27;half=3.97}
    if(camera==='hand'){pivot=[0,2.16,.25];yaw=.84;tilt=.20;half=2.84}
    if(camera==='hand'&&player){pivot=[0,1.69,-.15];yaw=.79;tilt=.16;half=2.1}
    if(camera==='back'){pivot=[0,1.53,.10];yaw=2.75;tilt=.19;half=2.02}
    if(camera==='pit'){pivot=[0,.15,grips[data.detach*16+14]];yaw=1.02;tilt=.91;half=1.92}
    if(camera==='burst'||camera==='slope'){pivot=[0,.30,8];yaw=.36;tilt=camera==='slope'?.84:.60;half=2.11}
    if(camera==='rift'){pivot=[0,-.12,8];yaw=-.37;tilt=.46;half=1.18}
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
    chips.reset();powder.reset();splinters.reset();
    patch.update(show?age:-1,!item&&!player&&k>=data.detach);
    if(show){
      patch.rim(age,chips);
      extraction(k,player);
      drift(age);
    }
    chips.upload();powder.upload();splinters.upload();
    const shattered=show&&age>=0&&age<duration;
    if(shattered)for(const shard of projectile.shards)shard.sample(age);
    use(solid);
    const frame=k<=end?k:end+1+(k-end-1)%data.idle;
    gl.uniformMatrix4fv(solid.u('skin'),false,poses,frame*384,384);
    const hold=min(k,release)*16;
    const body=item?I.slice():grips.slice(hold,hold+16);
    if(active&&k>release){
      const a=tau*(k-release)/(contact-release)-(player?ramp(release,contact,k)*32*PI/180:0),c=cos(a),s=sin(a);
      for(let i=0;i<12;i+=4){
        const y=body[i+1],z=body[i+2];
        body[i+1]=c*y-s*z;body[i+2]=s*y+c*z;
      }
    }
    body.set(p,12);
    function opaque(shadow){
      gl.uniform1i(solid.u('shadow'),shadow);
      gl.uniform1f(solid.u('iceOpacity'),0);
      if(!item&&!player){
        gl.uniform1i(solid.u('rig'),true);
        gl.bindVertexArray(yeti);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0);
      }
      gl.uniform1i(solid.u('rig'),false);
      if(!item&&player)explorer(k,slot);
      if(!player&&(active||item))projectile.mesh.draw(body);
      chips.draw(I);
      if(!shadow)powder.draw(I);
      if(!player&&shattered)for(const shard of projectile.shards)shard.draw();
    }
    function drawIce(){
      if(player&&(active||item))projectile.mesh.draw(body);
      if(player&&shattered)for(const shard of projectile.shards)shard.draw();
      splinters.draw(I);
    }
    patch.cast();
    opaque(true);
    const hasIce=player&&(active||item||shattered)||splinters.count>0;
    if(hasIce){
      gl.uniform1f(solid.u('iceOpacity'),data.iceOpacity);
      drawIce();
    }
    patch.paint(use,item?floor:null);
    use(solid);
    opaque(false);
    if(hasIce){
      // Write the front interface once. With per-cube alpha blending the
      // rear and interior facets would progressively hide the supporting hand.
      gl.uniform1f(solid.u('iceOpacity'),data.iceOpacity);
      gl.colorMask(false,false,false,false);
      drawIce();
      gl.colorMask(true,true,true,true);
      gl.depthFunc(gl.EQUAL);gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
      drawIce();
      gl.disable(gl.BLEND);gl.depthFunc(gl.LESS);
    }
  }
  return draw;
}

'use strict';
// Metres in glTF space. Playback, reverse scrubbing and video capture sample the same scene.
function frostScene(canvas, data) {
  const gl = canvas.getContext('webgl2',{alpha:false,antialias:true,stencil:true});
  if(!gl)throw Error('此设备没有 WebGL 2。可切换到视频查看投掷与爆炸。');
  const {fps,dig,leap,land,release,contact,end,radius,duration,pulse}=data;
  const {sin,cos,PI,min,max,abs,pow,sqrt}=Math, tau=2*PI;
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
    uniform vec3 pivot,ball;
    uniform float age, radius, beat, falloff, shine, fracture, imprint;
    out vec4 color;
    float hash(vec2 p){
      vec3 p3=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
      p3+=dot(p3,p3.yzx+33.33);
      return fract((p3.x+p3.y)*p3.z);
    }
    void main(){
      vec2 tile=floor(pos.xz*10.);
      vec2 p=(tile+.5)*.1;
      float snow=hash(floor(tile*.2))*.55+hash(tile)*.25+hash(floor(tile*.05))*.2;
      float ambient=exp(-.025*dot(p-pivot.xz,p-pivot.xz));
      vec3 c=mix(vec3(.056,.106,.182),vec3(.265,.389,.519),ambient*(.81+.26*snow));
      float nearBody=length(p*vec2(.55,1.));
      c*=1.-.38*exp(-1.6*nearBody*nearBody);
      vec2 q=p-vec2(0.,8.);
      float r=length(q),angle=atan(q.y,q.x);
      vec2 b=p-ball.xz;
      c+=vec3(.00,.35,.44)*shine*exp(-dot(b,b)*1.15)/(1.+ball.y*ball.y);
      vec2 torn=p-vec2(0.,1.89);
      float dist=length(torn);
      if(dist<1.9 && imprint>0.){
        float cracks=abs(sin(atan(torn.y,torn.x)*5.+floor(dist*5.)*.23+snow*.6));
        c*=1.-.65*imprint*(1.-smoothstep(.45,.88,dist+snow*.12));
        c+=vec3(.12,.69,.96)*fracture*(1.-smoothstep(.38,1.76,dist))*
           ((1.-smoothstep(.08,.28,cracks))+.32+exp(-8.*abs(dist-.79)));
      }
      if(age>=0. && falloff>0.){
        float wave=radius*(1.-exp(-age*9.));
        float edge=r+.125*(snow-.5);
        float rim=exp(-18.*abs(edge-wave));
        float sector=mod(angle+.523599,1.047198)-.523599;
        vec2 branch=vec2(cos(sector),abs(sin(sector)))*r;
        float forks=abs(mod(branch.x-branch.y*.78+.33,.66)-.33);
        float vein=1.-smoothstep(.012,.122,min(branch.y,max(forks,branch.y-.42)));
        float spread=1.-smoothstep(wave-.09,wave+.04,edge);
        vec3 ice=mix(vec3(.027,.224,.436),vec3(.173,.732,.843),.28+snow*.42+.18*cos(11.*r+angle*3.));
        ice+=vec3(.46,.47,.45)*(vein*.75+pow(r/radius,4.)*.16);
        c=mix(c,ice,spread*falloff);
        float ripple=exp(-9.*abs(r-beat*radius*2.))*(1.-smoothstep(.39,.59,beat));
        c+=falloff*(vec3(.66,.9,1.)*(rim*.76+ripple*.49)+vec3(.26,.69,1.)*exp(-r*r*.26-age*5.));
      }
      color=vec4(c,1.);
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
      if(shadow)position=vec3(position.x+position.y*.49,.004,position.z-position.y*.36);
      gl_Position=project(position);
    }`,`
    in vec3 normal,position;
    flat in vec4 paint;
    uniform vec3 ball;
    uniform float shine,flash;
    uniform bool shadow;
    out vec4 color;
    void main(){
      if(shadow){color=vec4(.028,.067,.139,.45);return;}
      vec3 l=normalize(vec3(-.49,1.,.36));
      vec3 n=normalize(normal);
      float diffuse=max(0.,dot(l,n));
      float rim=max(0.,dot(normalize(vec3(.66,.49,-.75)),n));
      float side=max(0.,dot(normalize(vec3(1.,.37,.56)),n));
      float ao=mix(.68,1.,smoothstep(0.,.56,position.y));
      vec3 base=paint.rgb*(vec3(.55,.65,.8)+vec3(.57,.54,.43)*diffuse+vec3(.14,.13,.16)*side);
      base+=vec3(.17,.28,.35)*rim*rim;
      vec3 delta=ball-position;
      float light=shine*max(dot(n,normalize(delta)),0.)/(.32+dot(delta,delta));
      base+=vec3(.02,.42,.49)*light;
      base+=vec3(.22,.55,.75)*flash/(1.+length(position.xz-vec2(0.,8.)));
      base+=paint.a*vec3(.45,.76,.96);
      base=min(base,vec3(.86))+.14*(1.-exp(-max(base-.86,vec3(0.))*5.));
      color=vec4(base*ao,1.);
    }`);
  const halo=program(projection+`
    out vec2 uv;
    uniform vec3 center;
    uniform float extent;
    void main(){
      uv=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
      gl_Position=project(center+extent*(uv.x*right+uv.y*up));
    }`,`
    in vec2 uv;
    uniform float strength;
    out vec4 color;
    void main(){
      float d=dot(uv,uv);
      color=vec4(vec3(.16,.76,1.)*strength*max(0.,exp(-d*5.)-.007),1.);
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
      add(x,y,z,w,h,d,r,g,b,light=0,ax=0,ay=0,az=0){
        rows.set([x,y,z,w,h,d,ax,ay,az,r,g,b,light],used++*13);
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
  const bomb=batch(data.ice.length),chips=batch(640);
  for(const [x,y,z,r,g,b] of data.ice)bomb.add(x*.05,y*.05,z*.05,.05,.05,.05,r/255,g/255,b/255);
  bomb.upload();
  const noise=i=>{const v=sin(i*57.721+1.971)*9014.713;return v-Math.floor(v)};
  function frost(k,age,p){
    // Two knuckles meet the snow at the same time. The extraction throws
    // coarse clods upwards. The landing throws powder out along the ground.
    for(const [at,x0,z0,n,power] of [[dig,1.12,1.54,54,3.3],[16,.5,2.05,80,5.6],
        [leap,.28,.05,38,2.6],[land,1.16,2.24,64,3.6]]){
      const t=(k-at)/fps;
      if(t<0||t>1.15)continue;
      for(let i=0;i<n;i++){
        const a=i*2.4,r=.16+t*(.65+noise(i)*2.8),w=(.034+.093*noise(i+7))*(1-.42*t);
        const y=.048+t*power*(.25+.75*noise(i+9))-5.3*t*t;
        const cold=at===16&&i%3===0;
        if(y>0)chips.add((i%2?x0:-x0)+r*cos(a),y,z0+r*sin(a),
          w,w*(cold?2:1),w*1.35,cold ? .15 : .67,.85,.96,.17,t*6,a,t*4);
      }
    }
    if(k>=dig&&k<release){
      const s=(k-dig)/(release-dig);
      for(let i=0;i<42;i++){
        const t=(noise(i)+2*s)%1,a=i*2.4+t*4.5+s*4;
        const r=.64+.6*(1-t),w=.024+.05*t;
        const y=p[1]+(t-.5)*1.6;
        if(y>.02)chips.add(p[0]+cos(a)*r,y,p[2]+sin(a)*r,w,w,w,.44,.9,1,.42,a,s);
      }
    }
    if(k>=release&&age<.34){
      for(let i=0;i<54;i++){
        const dt=i/54*.34,at=k-dt*fps;
        if(at<release||at>=contact)continue;
        const v=center(at),a=i*2.387,r=.22+.66*dt+.30*noise(i),w=.118*(1-dt/.34);
        chips.add(v[0]+r*cos(a),v[1]+r*sin(a),v[2],w,w,w*(1+noise(i)*2.7),.24,.68,.98,.53,a,a*.3);
      }
    }
    if(age<0||age>=duration)return;
    if(age<1.5){
      // The core opens first. Heavier, two-tone fragments fall inside the frost ring.
      for(let i=0;i<12;i++){
        const a=i*2.4,r=.31+age*(2.65+1.29*noise(i)),ax=age*(3.8+noise(i+2)*6),az=age*7;
        const y=.51+.57*noise(i+2)+age*(1.3+2.3*noise(i+7))-9.3*age*age;
        const w=.17+.16*noise(i+31);
        if(y<w*.65)continue;
        const x=r*cos(a),z=8+r*sin(a);
        chips.add(x,y,z,w,w*1.3,w*.87,.06,.48,.89,.11,ax,0,az);
        const cap=.76*w;
        chips.add(x-cap*cos(ax)*sin(az),y+cap*cos(ax)*cos(az),z+cap*sin(ax),
          w*.83,w*.25,w*.82,.53,.88,.99,.18,ax,0,az);
      }
      // Chunks fly on independent parabolas. They disappear on first ground contact.
      for(let i=0;i<84;i++){
        const a=i*2.3999,t=age,heavy=i%5===0;
        const r=(.1+(heavy?1:1.5)*t+noise(i+100)*t*3.2);
        const w=(heavy ? .12 : .033)+noise(i)*.065;
        const y=.27+(1.4+4.6*noise(i+83))*t-5.7*t*t;
        if(y<w)continue;
        chips.add(cos(a)*r,y,8+sin(a)*r,w,w*(heavy?1.84:1),w,.16+.62*noise(i+2),.72,.99,.22,a+6*t,a-t*4,t*7);
      }
    }
    const beat=age%pulse;
    // Wet-blue bases, ice blades and white caps erupt in uneven clusters.
    for(let i=0;i<22;i++){
      const a=i*tau/22+.167*noise(i+1),r=radius*(.69+.24*noise(i+5));
      const t=age-.045-r*.047-.075*noise(i),fade=ramp(duration-.64+noise(i)*.24,duration,age);
      if(t<0||fade>=1)continue;
      const peak=ramp(0,.19,t)*(1-ramp(.2,.75,t)),rise=ramp(0,.16,t);
      const h=(.11+.36*noise(i+12)+peak*(.24+1.18*noise(i+26)))*(1-fade)*rise;
      const flash=(.22+peak*.18)*pow(1-clamp(beat/.6),2);
      const x=r*cos(a),z=8+r*sin(a);
      for(let j=0;j<3;j++){
        const b=a+(j-1)*.67,size=j===1?.196:.108,height=h*(j===1?1:.56);
        const tilt=.2+noise(i+j)*.38,c=cos(tilt),s=sin(tilt);
        const bx=x+(j-1)*.19*sin(a),bz=z-(j-1)*.19*cos(a);
        for(let l=0;l<3;l++){
          const low=[0,.37,.84][l],high=[.37,.84,1][l],d=(low+high)*.5*height;
          const w=size*(1-l*.19);
          chips.add(bx+cos(b)*s*d,c*d,bz+sin(b)*s*d,w,(high-low)*height+.01,w,
            [.05,.15,.64][l],[.35,.68,.95][l],[.65,.98,1][l],flash,0,-b,-tilt);
        }
      }
    }
    for(let i=0;i<44;i++){
      const t=beat/pulse,a=i*2.4+.7*t,r=radius*(.82+.15*noise(i+99))*ramp(0,.63,t);
      const w=.08*sin(t*PI);
      chips.add(r*cos(a),.07+sin(t*PI)*(.08+noise(i)*.49),8+r*sin(a),w,.036,w*1.75,
        .22,.79,1,.25,t*3,-a,0);
    }
    for(let i=0;i<88;i++){
      const v=noise(i+2),a=i*2.4+age*.37,t=(noise(i)+age*.85)%1;
      const r=radius*sqrt(v),w=(.025+noise(i+1)*.055)*sin(t*PI);
      if(age*.85<t||age>duration-.8*(1-t))continue;
      chips.add(r*cos(a),.06+t*(.45+.57*noise(i)),8+r*sin(a),w,w,w,.69,.96,1,.43,a,t*4);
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
    const show=fx&&!item,fade=show?1-ramp(duration-.5,duration,age):0;
    const shine=show&&active ? .54+.16*sin(k*1.5) : 0,flash=show&&age>=0 ? Math.exp(-age*6.1) : 0;
    chips.reset();
    if(show)frost(k,age,p);
    chips.upload();
    gl.viewport(0,0,canvas.width,canvas.height);
    gl.enable(gl.DEPTH_TEST);gl.clearStencil(0);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT|gl.STENCIL_BUFFER_BIT);
    use(floor);
    gl.uniform3fv(floor.u('ball'),p);
    const imprint=show&&k>=dig ? 1-ramp(land,land+18,k) : 0;
    const fracture=imprint*ramp(dig-1,dig+2,k)*(1-ramp(17,25,k));
    for(const [name,v] of Object.entries({shine,age,radius,beat:age%pulse,falloff:fade,imprint,fracture}))
      gl.uniform1f(floor.u(name),v);
    gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
    use(solid);
    const frame=k<=end?k:end+1+(k-end-1)%data.idle;
    gl.uniformMatrix4fv(solid.u('skin'),false,poses,frame*384,384);
    gl.uniform3fv(solid.u('ball'),p);
    gl.uniform1f(solid.u('shine'),shine);gl.uniform1f(solid.u('flash'),flash);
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
    function geometry(shadow){
      gl.uniform1i(solid.u('shadow'),shadow);
      if(!item){
        gl.uniform1i(solid.u('rig'),true);
        gl.bindVertexArray(yeti);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0);
      }
      gl.uniform1i(solid.u('rig'),false);
      if(active||item)bomb.draw(body);
      if(!shadow)chips.draw(I);
    }
    gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
    gl.enable(gl.STENCIL_TEST);gl.stencilFunc(gl.EQUAL,0,255);gl.stencilOp(gl.KEEP,gl.KEEP,gl.INCR);
    gl.depthMask(false);geometry(true);gl.depthMask(true);
    gl.disable(gl.STENCIL_TEST);gl.disable(gl.BLEND);
    geometry(false);
    if(shine||flash>.002){
      use(halo);gl.disable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
      gl.uniform3fv(halo.u('center'),p);
      gl.uniform1f(halo.u('extent'),shine?1.71:2.7);
      gl.uniform1f(halo.u('strength'),shine*.29*ramp(-.2,.6,p[1])+flash*1.09);
      gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
      gl.disable(gl.BLEND);
    }
  }
  return draw;
}

'use strict';
// Both openings and ice swells are meshed in the actual valley grid.
// Only the square containing the 2.3 m footprint and its neighbours moves.
function frostGround(gl,data,projection,program,input,unpack,noise){
  const {abs,min,max,floor}=Math;
  const sky=[.34,.423,.518];
  const surface=program(projection+`
    layout(location=0) in vec4 cell;
    layout(location=1) in vec4 face;
    flat out vec3 snow;
    flat out float mist;
    out vec2 shadowUV;
    const vec2 uv[6]=vec2[6](vec2(0,0),vec2(1,0),vec2(1,1),vec2(1,1),vec2(0,1),vec2(0,0));
    void main(){
      vec2 q=uv[gl_VertexID];
      vec3 p=cell.xyz;
      if(cell.w==0.)p+=vec3(q.x,0.,q.y);
      else if(abs(cell.w)==1.)p+=vec3(step(0.,cell.w),-q.y*face.w,q.x);
      else p+=vec3(q.x,-q.y*face.w,step(0.,cell.w));
      p*=.1;
      vec2 middle=(cell.xz+.5)*.1;
      float nearSide=dot(middle-pivot.xz,eye.xz);
      gl_Position=project(p);
      shadowUV=(p.xz+vec2(.49,-.36)*p.y-vec2(0.,4.))/16.+.5;
      float distance=max(abs(middle.x),abs(middle.y-4.)*.80);
      mist=max(smoothstep(7.,10.95,distance),.62*smoothstep(4.,11.,-nearSide));
      snow=face.rgb;
    }`,`
    uniform sampler2D shade;
    uniform vec3 sky;
    flat in vec3 snow;
    flat in float mist;
    in vec2 shadowUV;
    out vec4 color;
    void main(){
      float shadow=texture(shade,shadowUV).r;
      vec3 c=snow*(1.-vec3(.98,.84,.68)*shadow);
      color=vec4(mix(c,sky,mist),1.);
    }`);

  // Project the casting meshes onto one light-space texture, then sample it
  // at the true world height. Shadows cross steps and stay under landed ice.
  const fbo=gl.createFramebuffer(),shadow=gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D,shadow);
  gl.texStorage2D(gl.TEXTURE_2D,1,gl.R8,1024,1024);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.bindFramebuffer(gl.FRAMEBUFFER,fbo);
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,shadow,0);
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('雪地阴影缓冲不可用');
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);

  const {fps,duration,pulse,radius,breach}=data;
  const cuts=unpack(breach.cuts,Int8Array),banks=unpack(breach.banks,Int16Array);
  const extent=24,range=radius*10,limit=duration*fps;
  if(cuts.length!==limit*96||banks.length!==limit*240)throw Error('裂隙采样长度异常');
  function ramp(a,b,t){
    const q=min(1,max(0,(t-a)/(b-a)));
    return q*q*(3-2*q);
  }
  // Every satellite cut starts on one bank. Walk the game's fracture
  // knots in local cell coordinates. Negative widths start a separate spur.
  function branches(){
    const cells=new Map();
    function split(path,beat,u,tx,tz,bend){
      const at=96*fps+(floor(u)+16)*3;
      const v=(cuts[at]+cuts[at+1])*.5;
      const x=tx-u,z=tz-v,len=Math.hypot(x,z);
      let last;
      for(const [side,along,width] of breach.paths[path]){
        const end=[u+x*along*.001+side*bend*z/len,v+z*along*.001-side*bend*x/len];
        if(last&&width>=0){
          const steps=Math.ceil(3*Math.hypot(end[0]-last[0],end[1]-last[1]));
          for(let j=0;j<=steps;j++){
            const t=j/steps;
            const a=floor(last[0]+t*(end[0]-last[0])),b=floor(last[1]+t*(end[1]-last[1]));
            const key=a+b*128;
            if(cells.has(key)||(a+.5)**2+(b+.5)**2>(range-1)**2)continue;
            const reach=Math.hypot(a+.5-u,b+.5-v)/len;
            cells.set(key,{start:beat*pulse+.39*reach,stop:duration-.19-.46*reach,
                           depth:1+Math.round(1-min(1,reach))});
          }
        }
        last=end;
      }
    }
    split(0,1,-7.5,-4,20,.006);
    split(1,2,3.5,13,-17,.006);
    split(2,3,-4.5,-15,-15,.004);
    split(0,4,7.5,19,8,-.006);
    return cells;
  }
  const forks=branches();

  // Interpolated in the plane of the prevailing wind. Sample each grain
  // once, so neither wave travel nor the snow texture crawl with the camera.
  function drift(x,z){
    const a=floor(x),b=floor(z),id=a+b*391;
    const w=x-a,v=z-b;
    return (noise(id)*(1-w)+noise(id+1)*w)*(1-v)+(noise(id+391)*(1-w)+noise(id+392)*w)*v;
  }
  function patch({width,depth,x0,z0,runs,tracks,chunk}){
    const count=width*depth,grid=new Int16Array(count),stream=unpack(runs,Uint16Array);
    let stop=0;
    for(let k=0;k<stream.length;k+=2){
      grid.fill(stream[k+1]-2048,stop,stop+stream[k]);stop+=stream[k];
    }
    if(stop!==count)throw Error('卧兽谷地表长度异常');
    tracks=tracks.map(t=>unpack(t,Int16Array));
    const level=new Float32Array(count),bed=new Int16Array(count);
    const heightIndex=(x,z)=>floor(x*10)+x0+(floor(z*10)+z0)*width;
    const ground=(x,z)=>level[heightIndex(x,z)]*.1;
    const step=[1,-1,width,-width],side=[1,-1,2,-2],sun=[.68,.84,.82,.64];
    const inks={1:[.54,.65,.74],2:[.87,.92,.95],8:[.36,.39,.45],9:[.51,.48,.48],10:[.56,.55,.54]};
    const plain=[.78,.81,.84],motion=[],pigment=new Float32Array(count*3);
    const wallShade=new Float32Array(count);
    let budget=0;
    for(let k=0;k<count;k++)level[k]=bed[k]=grid[k]>>4;
    for(let k=width;k<count-width;k++){
      const column=k%width;
      if(column===0||column===width-1)continue;
      const x=column-x0,z=floor(k/width)-z0,h=bed[k],material=grid[k]&15;
      const grain=noise(k),fold=drift((x+.42*z)/12,z/6),fleck=drift(x/4,(z-.27*x)/3);
      const variation=.83+.17*fold+.08*fleck+.05*grain;
      const dye=inks[material]||plain;
      for(let axis=0;axis<3;axis++)pigment[k*3+axis]=dye[axis]*variation;
      let occlusion=0;
      budget++;
      for(const d of step){
        budget+=max(0,h-bed[k+d]);
        occlusion+=min(2,max(0,bed[k+d]-h));
      }
      wallShade[k]=1-.053*occlusion;
      const row=z-80;
      if(x< -extent||x>=extent||row< -extent||row>=extent)continue;
      const dx=x+.5,dz=row+.5,r=Math.hypot(dx,dz);
      const vein=drift((x+.41*z)/8,z/4);
      const edge=max(0,min(1,(range-r)/2.3+1.45*(vein-.62)+.58*(grain-.35)));
      const powder=material===1?.04:material===2?.91:drift((x-.37*z)/8,(z+.37*x)/2.1);
      const coverage=r<range?edge*min(.98,.49+.41*vein+.24*fold+.08*grain+.04*occlusion):0;
      // The narrow opening is the source. Its ends travel a shorter distance
      // than the centre. Steps delay the front, and striations break its lip.
      const path=Math.hypot(dx*.81,dz);
      const delay=max(0,(path-2)*.031+.115*(vein-.5)+.052*fleck+.025*min(abs(h),4));
      const cleft=x>=-16&&x<16?(x+16)*3:-1;
      motion.push({k,x,z,row,h,cleft,fork:forks.get(x+128*row),delay,coverage,grain,powder,
                   r0:pigment[k*3],g0:pigment[k*3+1],b0:pigment[k*3+2],lift:material>=8?.18:.72+.53*fold});
    }

    // Submit only exposed faces. A lifted or missing column reveals the
    // neighbouring column all the way down to the new surface, even at steps.
    const socket=chunk.cuts.map(([x,z,high,low,m])=>{
      const k=x+x0+(z+z0)*width;
      if(bed[k]!==high||(grid[k]&15)!==m||low>=high)throw Error('取料点与卧兽谷原格不符');
      level[k]=low;
      return {k,x,z,high,low};
    });
    const solid=new Float32Array((budget+socket.length*66)*8);
    const dynamic=new Float32Array((motion.length*8+budget-count+4096)*8);
    let mesh=solid,index=0;
    function face(x,y,z,axis,r,g,b,thickness){
      mesh[index++]=x;mesh[index++]=y;mesh[index++]=z;mesh[index++]=axis;
      mesh[index++]=r;mesh[index++]=g;mesh[index++]=b;mesh[index++]=thickness;
    }
    function column(k,x,z){
      const h=level[k],r=pigment[k*3],g=pigment[k*3+1],b=pigment[k*3+2],shade=wallShade[k];
      const buried=z<36?max(0,bed[k]-h):0;
      const ambient=shade/(1+.103*buried);
      face(x,h,z,0,r*ambient,g*ambient,b*ambient,1);
      for(let j=0;j<4;j++){
        const adjacent=k+step[j],low=level[adjacent];
        const lip=min(bed[k],bed[adjacent]);
        for(let y=h;y>low;){
          const bottom=max(low,Math.ceil(y)-1);
          if(z<36&&y<=lip){
            const value=sun[j]/(1+.085*(lip-y));
            face(x,y,z,side[j],r*value*.87,g*value*.93,b*value,y-bottom);
          }else if(y<=lip){
            // Broken layers of blue ice, individually shaded down the
            // shaft. Occlusion is a function of depth below the old lip.
            const drop=lip-y,grain=noise(k+y*193);
            const exposure=(.84+.24*grain)*sun[j]/(1+.53*drop);
            const film=drop===0?.26:0;
            face(x,y,z,side[j],(.19+film)*exposure,(.56+film)*exposure,(.78+film*.73)*exposure,y-bottom);
          }else{
            const light=sun[j]*max(.74,1-(h-y)*.07);
            face(x,y,z,side[j],r*light,g*light,b*light,y-bottom);
          }
          y=bottom;
        }
      }
    }
    for(let k=width;k<count-width;k++){
      const x=k%width-x0,z=floor(k/width)-z0;
      if(x===-x0||x===width-x0-1)continue;
      if(x>=-extent&&x<extent&&z>=80-extent&&z<80+extent)continue;
      column(k,x,z);
    }
    const fixedCount=index/8;
    // The intact cap is drawn only while it belongs to the ground.
    // The instant the chunk becomes independent the opened banks remain.
    for(const {k,high} of socket)level[k]=high;
    for(const {k,x,z} of socket)column(k,x,z);
    const intactCount=index/8;
    if(index>solid.length)throw Error('取料断面超出缓冲');
    function buffer(rows,usage){
      const vao=gl.createVertexArray(),buf=gl.createBuffer();
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER,buf);
      gl.bufferData(gl.ARRAY_BUFFER,rows,usage);
      input(0,4,null,gl.FLOAT,false,1,32,0);
      input(1,4,null,gl.FLOAT,false,1,32,16);
      return {vao,buf};
    }
    const fixed=buffer(solid.subarray(0,index),gl.STATIC_DRAW);
    const moving=buffer(dynamic.byteLength,gl.DYNAMIC_DRAW);
    mesh=dynamic;
    let previous=-2,excavated=false;
    function update(age,removed){
      if(removed!==excavated){
        excavated=removed;
        for(const {k,high,low} of socket)level[k]=removed?low:high;
      }
      const frame=age>=0&&age<duration?Math.round(age*fps):-1;
      if(frame===previous)return;
      previous=frame;
      for(const cell of motion){
        const {k,h,row,cleft,fork,delay,coverage,grain,powder,r0,g0,b0}=cell;
        level[k]=h;
        pigment[k*3]=r0;pigment[k*3+1]=g0;pigment[k*3+2]=b0;
        if(frame<0||coverage===0)continue;
        const at=frame*96+cleft;
        const mouth=cleft>=0&&row>=cuts[at]&&row<cuts[at+1];
        if(mouth||fork&&age>=fork.start&&age<fork.stop){
          const depth=mouth?-cuts[at+2]:fork.depth;
          level[k]=h-depth;
          const light=(.85+.18*grain)/(1+.43*depth);
          pigment[k*3]=.12*light;pigment[k*3+1]=.31*light;pigment[k*3+2]=.47*light;
          continue;
        }
        // Five distinct pressure fronts. A white rolling lip falls away
        // to clear ice and finally a quieter bed of windblown powder.
        const time=age-delay;
        if(time<0)continue;
        const phase=time%pulse;
        const lift=ramp(0,.11,phase)*(1-ramp(.12,.36,phase));
        const wash=ramp(0,.09,phase)*(1-ramp(.24,.76,phase));
        const thaw=ramp(0,.18,duration-age-.10*powder);
        const amount=coverage*thaw*ramp(0,.07,time);
        level[k]=h+cell.lift*lift*amount;
        const white=min(1,.43*powder+.91*lift);
        const tone=.64+.36*wash,light=.38+.88*(.25*r0+.63*g0+.12*b0);
        const ice=.52+.62*light;
        const glaze=amount*tone;
        const shine=white*glaze*light,clear=(1-white)*glaze;
        pigment[k*3]=r0*(1-glaze)+(.20*ice+.15*r0)*clear+.86*shine;
        pigment[k*3+1]=g0*(1-glaze)+(.39*ice+.21*g0)*clear+.93*shine;
        pigment[k*3+2]=b0*(1-glaze)+(.50*ice+.26*b0)*clear+.98*shine;
      }
      index=0;
      for(const {k,x,z} of motion)column(k,x,z);
      if(index>dynamic.length)throw Error('裂隙断面超出缓冲');
      gl.bindBuffer(gl.ARRAY_BUFFER,moving.buf);
      gl.bufferSubData(gl.ARRAY_BUFFER,0,dynamic,0,index);
    }
    function rim(age,chips){
      if(age<0||age>=duration)return;
      const frame=Math.round(age*fps);
      for(let n=0;n<48;n++){
        const at=frame*240+n*5;
        const x=((n>>1)-11.5)*.1,z=8+banks[at+1]*.001;
        const k=heightIndex(x,z);
        const lift=banks[at]*.001;
        if(lift<=-.05||level[k]<bed[k])continue;
        const shade=.72+.25*noise(n);
        chips.add(x,level[k]*.1+lift,z,.1,.1,.1,.72*shade,.90*shade,shade,.74,
                  banks[at+2]*.001,banks[at+3]*.001,banks[at+4]*.001);
      }
    }
    function cast(){
      gl.bindFramebuffer(gl.FRAMEBUFFER,fbo);
      gl.viewport(0,0,1024,1024);
      gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);
      gl.disable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendEquation(gl.MAX);
    }
    function paint(use,studio){
      gl.bindFramebuffer(gl.FRAMEBUFFER,null);
      gl.viewport(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight);
      gl.blendEquation(gl.FUNC_ADD);gl.disable(gl.BLEND);gl.enable(gl.DEPTH_TEST);
      gl.clearColor(...sky,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
      if(studio){
        use(studio);
        gl.bindVertexArray(null);
        gl.drawArrays(gl.TRIANGLES,0,3);
        return;
      }
      use(surface);
      gl.uniform3fv(surface.u('sky'),sky);
      gl.bindTexture(gl.TEXTURE_2D,shadow);
      gl.bindVertexArray(fixed.vao);
      gl.drawArraysInstanced(gl.TRIANGLES,0,6,excavated?fixedCount:intactCount);
      gl.bindVertexArray(moving.vao);
      gl.drawArraysInstanced(gl.TRIANGLES,0,6,index/8);
    }
    function air(x,z){
      const k=heightIndex(x,z);
      return max(bed[k],level[k])*.1;
    }
    return {air,ground,tracks,update,rim,cast,paint};
  }
  const patches=[];
  return index=>patches[index]??=patch(data.ground[index]);
}

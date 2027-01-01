/* 一个像素只属于实际深度测试通过的那个面。合景坐标要转回各自的 VOX。 */
'use strict';
function mountCampInspector(){
  const bar=el('cellBar'),path=el('cellPath'),solo=el('cellSolo'),tool=el('cellInfo');
  const lid=el('cellLid');
  let current,sources=[],placements=[],cordSlot,selected,isolating=false,remember;
  const names={base:'地面',tuft:'地表草丛',bank:'坡地',plant:'林下植被',tree:'树干',leaves:'树冠',
    fence:'断篱',chest:'箱身',lid:'木箱盖',log:'倒木',player:'玩家'};
  // 角色是合景中的独立对象。按当前三角形、姿势和朝向反查到原网格，
  // 不让角色挡住的墙或另一位角色收到点击。
  function actorHit(actor,{slot,face,u,v},kind){
    if(!actor)return;
    const {mesh,bones,yaw,position}=actor,id=mesh.id;
    const name=actor.retained?'离弦箭':id==='Lumi'?'玩家 · Lumi':jobs[id];
    const owner={actor:id,arrow:!!actor.retained,name,slots:[slot]};
    const info={owner,name,slots:owner.slots,mm:50,source:'角色原面'};
    if(kind!=='inspect')return info;
    const data=mesh.data,base=face*36,tri=[],screen=[];
    if(base+36>data.length)return;
    const angle=yaw*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle);
    for(let i=base;i<base+36;i+=12){
      const v=data.subarray(i,i+3),k=data[i+3]*16;
      tri.push([...v]);
      const [a,h,b]=[0,1,2].map(j=>(bones[k+j]*v[0]+bones[k+4+j]*v[1]+
        bones[k+8+j]*v[2]+bones[k+12+j])*.5);
      screen.push(stage.project(position[0]+c*a-s*b,position[1]+s*a+c*b,position[2]+h));
    }
    info.rgb=data.subarray(base+4,base+7);
    return sourceCell(info,tri,screen,u*stage.w,v*stage.h,
      axis=>data[base+8+axis]>0);
  }
  function slotsOf(owner){
    // 拉紧过程中活动的绳头仍是同一条腰绳的一部分。
    const slots=owner?.slots;
    return stage.cord&&slots?.includes(cordSlot)?[...slots,model.parts.length+1]:slots;
  }
  function selection(){
    if(!selected?.actor)return slotsOf(selected);
    const i=stage.actors.findIndex(a=>a.mesh.id===selected.actor&&!!a.retained===selected.arrow);
    return i<0?null:[model.parts.length+2+i];
  }
  function auxiliary(slot,face){
    const fallen=slot===model.parts.length,data=fallen?stage.treeBytes:stage.endBytes;
    if(!data||face*12>=data.length)return;
    const i=face*12;
    const owner=fallen?{name:'路障倒木',slots:[slot]}:sources[cordSlot]?.owner;
    if(!owner)return;
    return {owner,slots:slotsOf(owner),name:owner.name,layer:fallen?owner.name:'活动绳头',rgb:data.subarray(i+4,i+7),stock:data[i+7],mm:100,
      material:fallen?null:'绳索',source:fallen?'场景色板':'原绳结',side:[0,1,4,5,2,3][data[i+3]]};
  }
  const probe=inspectSurface(canvas,{
    tool,draw:repaint,selected:selection,
    inspect(){
      cancelView();
      if(mode==='motion')replay.pause();
      else if(blowing){blowing=false;syncWind();}
    },
    info(hit,mx,my,kind){
      if(!hit||!model||current!==model||document.body.dataset.ready!=='1')return;
      const {slot,face}=hit,g=model.parts[slot];
      if(!g){
        const i=slot-model.parts.length-2;
        return i<0?auxiliary(slot,face):actorHit(stage.actors[i],hit,kind);
      }
      const source=sources[slot],changed=stage.broken?.key===g.key;
      const part=stage.section&&g.section?g.section:g;
      if(face>=(changed?stage.damagedCount:part.n))return;
      const data=changed?stage.brokenBytes:stage.bytes;
      const i=((changed?0:part.first)+face)*12;
      let x=data[i]-128,y=data[i+1]-128,z=data[i+2]-16;
      let side=data[i+3];
      const rgb=data.subarray(i+4,i+7),stock=data[i+7];
      const owner=source?.owner||placements[slot];
      const pigment=sourceHex(rgb),scenery=owner?.kind==='chest'&&!stock?
        ['云杉木板','SprucePlank']:CAMP_SCENERY[g.key]?.[pigment];
      const binding=source?.colors?.[pigment];
      const material=binding?.name||binding||scenery?.[0];
      if(source){
        if(mode==='camp'){
          const [tx,ty,rot]=model.origins[source.site];
          x-=tx;y-=ty;
          for(let k=0;k<rot;k++){
            [x,y]=[y,-x-1];
            if(side<4)side=[3,2,0,1][side];
          }
          x-=13;y+=12;
        }
        x-=source.origin[0];y-=source.origin[1];z-=source.origin[2];
      }
      const layer=source?.layer||names[g.key]||owner?.name||g.key;
      const info={layer,key:binding?.texture||scenery?.[1],xyz:[x,z,y],side:[0,1,4,5,2,3][side],mm:g.scale*100,rgb,stock,material,
        source:scenery?'场景材质':material?'建模标注':stock?'源材质':'场景色板'};
      if(source||owner||g.key==='fence')info.plane=put=>{
        const rot=source&&mode==='camp'?model.origins[source.site][2]:0,axis=info.side>>1;
        const from=changed?0:part.first*12,to=from+(changed?stage.damagedCount:part.n)*12;
        for(let j=from;j<to;j+=12){
          if(data[j+3]!==data[i+3])continue;
          let a=data[j]-data[i],b=data[j+1]-data[i+1];
          const h=data[j+2]-data[i+2];
          if(Math.abs(a)>8||Math.abs(b)>8||Math.abs(h)>8)continue;
          for(let k=0;k<rot;k++)[a,b]=[b,-a];
          put(axis===0?b:a,axis===1?b:h,data.subarray(j+4,j+7),axis===0?a:axis===1?h:b);
        }
      };
      // Report coordinates in the original VOX, but mark the packed render cell.
      if(owner)return {...info,owner,name:owner.name,slots:slotsOf(owner)};
      return {...info,name:'材料体素',slots:[],passive:!source&&g.key!=='fence',
        cell:[data[i],data[i+1],data[i+2],slot+1]};
    },
    select(info){
      pick(info?.owner||null);
    },
    preview(info){
      for(const [btn,keys] of layerElements)
        btn.classList.toggle('pointing',!!info?.slots?.some(i=>keys.includes(model.parts[i]?.key)));
    }
  });
  function layout(){
    if(current===model)return;
    sources=[];placements=[];
    const slots=new Map(),instances=new Map();
    for(const [i,g] of model.parts.entries()){
      if(g.unit){
        const {id,name,kind}=g.unit;
        if(!instances.has(id))instances.set(id,{name,kind,slots:[]});
        const owner=instances.get(id);
        if(owner.name!==name||owner.kind!==kind)throw Error('场景物件编号冲突 '+id);
        owner.slots.push(i);
        placements[i]=owner;
      }else if(g.key==='player'||g.key.startsWith('guard')){
        placements[i]={name:g.key==='player'?names.player:role[+g.key.slice(5)],slots:[i]};
      }else slots.set(g.key,i);
    }
    cordSlot=slots.get('waist');
    for(const site of index===CAMP_INDEX?SITES.keys():[index]){
      const source=SITES[site],spec=CAMP_UNITS[site];
      const layers=source.parts.filter(g=>source.layers[g.key]);
      const origin=[0,1,2].map(k=>Math.min(...layers.map(g=>g.lo[k])));
      const byLayer=new Map();
      for(const g of layers){
        const key=index===CAMP_INDEX&&g.key!=='banner'?'camp'+(site+1)+'.'+g.key:g.key;
        const i=slots.get(key),layer=source.layers[g.key];
        if(i===undefined||sources[i]||byLayer.has(layer))throw Error('建筑图层不匹配 '+key);
        sources[i]={site,origin,layer,colors:spec.materials[layer]};
        byLayer.set(layer,i);
      }
      function map(row,parent){
        const node={name:row.name,site,parent,slots:[]};
        const target=row.selectWithParent?parent:node;
        if(!target)throw Error('不能选择建筑总览 '+row.name);
        for(const layer of row.layers){
          const i=byLayer.get(layer);
          if(i===undefined||sources[i].owner)throw Error('逻辑件归属不匹配 '+layer);
          sources[i].owner=target;node.slots.push(i);
        }
        for(const child of row.children||[])node.slots.push(...map(child,target).slots);
        return node;
      }
      for(const child of spec.children)map(child,null);
    }
    current=model;
  }
  function refresh(){
    if(parent!==window&&/^https?:$/.test(location.protocol)){
      const file=selected?.site!=null?'模型/'+SITES[selected.site].name+'.vox':null;
      parent.postMessage({type:'model-selection',file,name:selected?.name},location.origin);
    }
    path.replaceChildren();
    const chain=[];
    for(let node=selected;node;node=node.parent)chain.unshift(node);
    if(!chain.length){
      const help=part('span','部件整选 · 材料逐格','cell-help');
      help.title='点材料格查看用料，点部件选整件，点空白处取消，右键或长按查材质';
      path.append(help);
    }
    for(const node of chain){
      const b=action(node.name,()=>pick(node));
      if(node===selected)b.setAttribute('aria-current','true');
      path.append(b);
    }
    if(selected){
      const clear=action('×',()=>pick(null));
      clear.title='取消选择';clear.setAttribute('aria-label','取消选择');
      path.append(clear);
    }
    bar.classList.toggle('picked',!!selected);
    el('stage').classList.toggle('solo',isolating);
    el('stage').classList.toggle('with-flag',isolating&&!!stage.fabric&&!stage.hidden.has(stage.fabric.key));
    lid.hidden=selected?.kind!=='chest';
    solo.hidden=!(selected?.kind||selected?.site!=null)||mode==='motion';
    solo.textContent=isolating?'还原':'单看';
    active(solo,isolating);path.scrollLeft=path.scrollWidth;
    for(const [btn,keys] of layerElements){
      btn.classList.toggle('marked',!!selected?.slots.some(i=>keys.includes(model.parts[i]?.key)));
    }
  }
  function exit(restore=true){
    if(!isolating)return;
    isolating=false;
    if(restore&&remember.model===model){
      stage.hidden=remember.hidden;stage.actors=remember.actors;stage.pose(remember);
      custom=remember.custom;el('hint').hidden=remember.hint;stage.needsShadow=true;syncWind();
    }
    remember=null;
  }
  function pick(node){
    probe.clear(false);
    if(node===selected){repaint();return;}
    if(isolating)exit();
    selected=node;
    refresh();repaint();
  }
  lid.onclick=()=>{
    if(selected?.kind!=='chest')return;
    probe.clear(false);
    toggleLid(!targetLift);
  };
  solo.onclick=()=>{
    if(!selected)return;
    probe.clear(false);
    if(isolating)exit();
    else{
      remember={model,hidden:stage.hidden,actors:stage.actors,custom,hint:el('hint').hidden,width:stage.width,origin:stage.origin.slice(),
        pitch:stage.pitch,yaw:stage.yaw};
      isolating=true;custom=true;cancelView();hideOverlay();
      stage.hidden=new Set(model.parts.filter((_,i)=>!selected.slots.includes(i)).map(g=>g.unit?g:g.key));
      stage.actors=[];
      stage.needsShadow=true;syncWind();
      const visible=selected.slots.map(i=>model.parts[i]);
      const centre=[0,1,2].map(k=>(Math.min(...visible.map(g=>g.lo[k]))+Math.max(...visible.map(g=>g.hi[k])))*.5);
      if(selected.kind==='chest'){
        // 同一取景容下盖板绕后沿旋转 94° 的完整行程。
        const pitch=stage.pitch>60?26:stage.pitch;
        stage.pose({yaw:stage.yaw,pitch,origin:[...model.box,8.5],width:Math.max(26,29*stage.aspect)});
      }else{
        stage.pose(stage.fit(stage.yaw,stage.pitch,visible.includes(stage.fabric)?1.44:1.26));
        stage.anchor(centre);
      }
    }
    refresh();repaint();
  };
  return {
    get solo(){return isolating;},
    clear(restore=true){
      probe.cancel();exit(restore);selected=null;refresh();
    },
    view(flag){
      layout();
      selected=flag?sources[model.parts.indexOf(stage.fabric)]?.owner:
        boxDetail()?placements.find(p=>p?.kind==='chest'):null;
      refresh();
    },
    resize(){probe.clear(false);},
    dispose(){probe.dispose()}
  };
}

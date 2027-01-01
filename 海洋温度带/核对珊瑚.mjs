// 从本机地形试验读取原海床，在内存中核对实际生成的 10 cm 水下竖段。
// 在项目根目录运行 node "ArtSource/待接入/海洋温度带/核对珊瑚.mjs"
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {checkStorage} from '../../../Tools/Verification/VerificationStorage.mjs'
import {surveySource} from '../../../Tools/TerrainPreview/web/relief-library.js'
import {unpackStudy} from '../../../Tools/TerrainPreview/web/land-material.js'
import {connect,grid,sample,sameRevision} from '../../../Tools/TerrainPreview/web/samples.js'
import {selectBand,seaShots,seaSurvey,seaPaths,coastalShelf} from '../../../Tools/TerrainPreview/web/sea-climate.js'
import {colonyDraw,seaPlantName,selectCoral} from '../../../Tools/TerrainPreview/web/sea-ecology.js'
import {layout,tile,bedEdge,fieldAt,cellAt,surveyAt,address,samplePage,frameShot} from '../../../Tools/TerrainPreview/web/relief-field.js'
import {components,connectPages,occupied} from '../../../Tools/TerrainPreview/web/relief-support.js'
import {Geometry} from '../../../Tools/TerrainPreview/web/relief-mesh.js'
import {floraLibrary,plant,coralAt} from '../../../Tools/TerrainPreview/web/relief-flora.js'

checkStorage(undefined,'memory')
globalThis.location=new URL('http://127.0.0.1:17836/terrain/')
const request=globalThis.fetch
globalThis.fetch=(path,options={})=>{
  const url=new URL(path,location)
  assert.equal(url.origin,location.origin)
  return request(url,{...options,headers:{...options.headers,Origin:location.origin}})
}
const [{relief,url},info,source]=await Promise.all([
  surveySource('ocean-belts',2),connect(),fetch('/api/flora').then(r=>r.json())
])
assert(sameRevision(info,source))
const {marine}=relief
const bank=JSON.parse(new TextDecoder().decode(await unpackStudy(url,marine.colonies,1,768*1024)))
const compile=data=>floraLibrary(info.groundCover,source.forms,marine.school,data)
const lib=compile(bank)
const {palette,width,corals}=lib
assert.equal(lib.species.length,6)
const standard=compile(undefined)
const first=lib.library.length-bank.models.length-1
// A compact colour row must preserve every old run, including the fish at the end.
assert.equal(first+1,standard.library.length)
for(const [index,model] of standard.library.entries()){
  const next=lib.library[index===first?lib.library.length-1:index]
  assert.equal(next.parts.length,model.parts.length)
  for(const [n,part] of model.parts.entries()){
    const other=next.parts[n]
    assert.deepEqual([part.x,part.z,part.stems.length],[other.x,other.z,other.stems.length])
    for(const [j,s] of part.stems.entries()){
      const t=other.stems[j]
      assert.deepEqual([s.x,s.y,s.z,s.height],[t.x,t.y,t.z,t.height])
      const a=4*(s.row*standard.width+1),b=4*(t.row*width+1)
      assert.deepEqual(standard.palette.subarray(a,a+4*s.height),palette.subarray(b,b+4*t.height))
    }
  }
}
const poses=new Map(),shapes=new Set(),targetIds=new Set(),variants=new Set()
const groups=[20,21,26,28]
const colors=(s,k)=>{
  const i=4*(s.row*width+1+k)
  assert.equal(palette[i+3],255)
  return palette[i]*65536+palette[i+1]*256+palette[i+2]
}
function signature(data,i){
  const parts=[data[i+7]>>>8]
  for(let n=i;n<i+40;n+=8)parts.push(data[n]-data[i],data[n+1]-data[i+1],data[n+2]-data[i+2],data[n+6]&65535)
  return parts.join()
}
function sourceForm(form){
  const cells=form.index<first?source.forms[form.key]:bank.models[form.index-first].cells
  const expected=new Map(cells.map(([x,y,z,c])=>[[x,y,z].join(),c]))
  for(const s of form.stems){
    assert.equal(palette[4*width*s.row],s.height)
    for(let j=0;j<s.height;j++){
      const key=[s.x,s.y+j,s.z].join()
      assert.equal(colors(s,j),expected.get(key),'错位、缺格或同格多色 '+key)
      expected.delete(key)
    }
  }
  assert.equal(expected.size,0)
  return cells
}
for(const form of [...lib.aquatic,...lib.shore,...lib.hanging]){
  const cells=source.forms[form.key]
  assert.equal(cells.length,form.stems.reduce((n,s)=>n+s.height,0))
  const colorsByPoint=new Map(cells.map(([x,y,z,c])=>[[x,y,z].join(),c]))
  for(const s of form.stems)for(let j=0;j<s.height;j++)
    assert.equal(colors(s,j),colorsByPoint.get([s.x,s.y+j,s.z].join()))
}
for(const [family,group] of corals.entries())for(const [tier,members] of group.entries())for(const form of members){
  const cells=sourceForm(form)
  const groupId=18+form.species
  assert.equal(groupId,groups[family])
  assert(seaPlantName(form.species).includes('珊瑚'))
  const size=[0,1,2].map(i=>Math.max(...cells.map(c=>c[i]))-Math.min(...cells.map(c=>c[i]))+1)
  const [w,h,d]=size
  assert.deepEqual(form.profile,{name:bank.models[form.index-first]?.name??'',width:Math.max(w,d),height:h})
  const alternatives=[]
  targetIds.add(form.index)
  for(const [a,b] of [[1,0],[0,1],[-1,0],[0,-1]]){
    const turn=(x,z)=>[x*a+z*b,z*a-x*b]
    const pos=cells.map(([x,y,z])=>[...turn(x,z),y])
    const ox=Math.min(...pos.map(p=>p[0])),oz=Math.min(...pos.map(p=>p[1]))
    alternatives.push(pos.map(([x,z,y])=>((x-ox)*24+z-oz)*24+y).sort((x,y)=>x-y).join())
    const records=new Uint16Array(8*form.stems.length)
    const [px,py,pz]=form.lower
    for(const [i,s] of form.stems.entries()){
      const [x,z]=turn(s.x-px,s.z-pz)
      records.set([x+24,s.y-py,z+24,x+25,s.y-py+s.height,z+25,32768|s.row,groupId*256+6],i*8)
    }
    assert(records.length>=40)
    const key=signature(records,0)
    const list=poses.get(key)??[]
    list.push({records,form,model:form.index,family,tier,h,span:Math.max(w,d)})
    poses.set(key,list)
  }
  const shape=alternatives.sort()[0]
  assert(!shapes.has(shape),'只换了颜色或朝向')
  shapes.add(shape)
}
assert.equal(shapes.size,34)
assert.equal(targetIds.size,34)
const byDraw=new Set(),matrix=new Uint32Array(16)
for(let x=-120;x<120;x++)for(let z=-120;z<120;z++){
  const draw=colonyDraw(x,z,42)
  matrix[((draw>>>18)&3)*4+((draw>>>28)&3)]++
  for(const large of [false,true])byDraw.add(selectCoral(corals,2,x,z,42,large,35,draw).index)
}
assert.deepEqual(byDraw,targetIds)
assert(matrix.every(n=>n>0))
const bad=structuredClone(bank)
bad.models[0].cells.push(bad.models[0].cells[0])
assert.throws(()=>compile(bad),/重叠/)
assert.throws(()=>compile({...bank,cellMm:50}),/10 厘米/)
const recolored=corals[0][0][0],badByte=4*(width*recolored.stems[0].row+1)
palette[badByte]^=1
assert.throws(()=>sourceForm(recolored),/同格多色/)
palette[badByte]^=1
console.log(JSON.stringify({sampler:info.source,shapes:shapes.size,rows:palette.length/(4*width),matrix:[...matrix],
  matchesPerPrefix:Math.max(...Array.from(poses.values(),list=>list.length))}))

// Decode what the two WebGL vertex programs consume, independently of
// the root lookup. A culled pair must have no exposed cell on either side.
function template(form,packed){
  const [ox,oy,oz]=form.lower
  const occupied=new Set(sourceForm(form).map(([x,y,z])=>[x-ox,y-oy,z-oz].join()))
  const expected=new Set(),columns=[]
  for(const s of form.stems){
    const x=s.x-ox,y=s.y-oy,z=s.z-oz
    for(let axis=0;axis<3;axis++){
      let exposed=axis===1
      for(let j=0;j<s.height&&!exposed;j++)for(const sign of [-1,1]){
        if(!occupied.has([x+(axis===0?sign:0),y+j,z+(axis===2?sign:0)].join()))exposed=true
      }
      if(exposed)expected.add([x,y,z,s.height,s.row,axis].join())
    }
  }
  assert.equal(packed.length%8,0)
  for(let k=0;k<packed.length;k+=8){
    const p=packed[k],t=packed[k+1]
    for(let j=2;j<8;j+=2){
      assert(packed[k+j]===p&&packed[k+j+1]===t,'同一面顶点数据不一致')
    }
    const x=p<<24>>24,y=(p>>>8)&255,z=p<<8>>24,h=p>>>24,row=t&65535,axis=(t>>>16)&3
    assert.equal(t>>>18,18+form.species)
    assert(expected.delete([x,y,z,h,row,axis].join()),'重复面、内面或颜色不符')
    if(axis===1)columns.push({x,y,z,h,row})
  }
  assert.equal(expected.size,0,'模型缺少外露面')
  assert.equal(columns.length,form.stems.length)
  return columns
}
const meshes=lib.reef.map((form,i)=>template(form,lib.rootModels[i]))
assert.equal(Math.min(...meshes.map(m=>m.length)),5)
assert.throws(()=>template(lib.reef[0],lib.rootModels[0].subarray(8)),/外露面/)
const wrong=lib.rootModels[0].slice()
wrong[2]^=1
assert.throws(()=>template(lib.reef[0],wrong),/顶点数据不一致/)
const headings=[[1,0],[0,1],[-1,0],[0,-1]]
function unpackPage(page,batch,data,start){
  const input=new Int16Array(batch.geometry)
  assert.equal(input.length,4*page.coralRoots.length)
  const bounds=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
  let n=start
  for(let k=0;k<input.length;k+=4){
    const x=input[k],y=input[k+1],z=input[k+2],slot=input[k+3]>>>2,turn=input[k+3]&3
    assert.equal(page.coralRoots[k/4],(x-page.x)|((z-page.z)<<9)|(turn<<18)|(slot<<20))
    const [a,b]=headings[turn],group=18+lib.reef[slot].species
    for(const s of meshes[slot]){
      const u=x+a*s.x+b*s.z,v=z+a*s.z-b*s.x,base=y+s.y
      data[n]=u;data[n+1]=base;data[n+2]=v
      data[n+3]=u+1;data[n+4]=base+s.h;data[n+5]=v+1
      data[n+6]=32768|s.row;data[n+7]=group*256+6
      for(let j=0;j<3;j++){
        bounds[j]=Math.min(bounds[j],data[n+j])
        bounds[j+3]=Math.max(bounds[j+3],data[n+j+3])
      }
      n+=8
    }
  }
  assert.equal((n-start)/8,batch.segments)
  assert.deepEqual(bounds.map(v=>v/10),batch.bounds,'整株视锥范围错误')
  return n
}

const contacts={bottom:new Int16Array(tile**2),crown:new Int16Array(tile**2)}
const used=new Uint8Array(Math.ceil(tile*tile*190/8))
const writer=new Geometry([0,0,0],8388608)
function inspect(page,growth,shelf){
  writer.count=0
  writer.batches.length=0
  used.fill(0)
  const stats=plant(writer,page,lib,growth,contacts,shelf)
  const batches=writer.batches.filter(b=>b.kind==='vegetation'||b.kind==='rooted')
  assert.equal(batches.filter(b=>b.kind==='rooted').length,page.coralRoots?1:0)
  const data=new Int16Array(batches.reduce((n,b)=>n+(b.segments??b.boxes)*8,0))
  let n=0
  for(const b of batches){
    if(b.kind==='rooted'){
      n=unpackPage(page,b,data,n)
      continue
    }
    assert(b.originalGrid)
    const raw=new Int16Array(b.geometry)
    for(let i=7;i<raw.length;i+=8)assert(!groups.includes(raw[i]>>>8),'珊瑚重复绘制')
    data.set(raw,n)
    n+=b.boxes*8
  }
  assert.equal(n,data.length)
  assert.equal(writer.count,writer.batches.reduce((sum,b)=>sum+(b.segments??(b.planes+b.boxes)),0))
  const blooms=[]
  const coast={flora:lib,pages:new Map([[address(page.x,page.z),page]])}
  let next=0
  for(let i=0;i<data.length;i+=8){
    const tag=data[i+7]>>>8
    if(!(tag>=18&&tag<=23||tag===26||tag===28))continue
    const u=data[i]-page.x,v=data[i+2]-page.z,y=data[i+1],top=data[i+4]
    assert(u>=0&&v>=0&&u<tile&&v<tile&&data[i+3]-data[i]===1&&data[i+5]-data[i+2]===1)
    assert(top<0&&top>y&&y>=-190)
    const f=fieldAt(page,u,v),k=cellAt(f,u,v)
    assert(!occupied(f,k,y,top)&&(!f.ice?.[k]||top<=f.ice[k]))
    for(let j=y;j<top;j++){
      const bit=(u+v*tile)*190+190+j
      assert(!(used[bit>>>3]&(1<<(bit&7))),'水生占格交叠')
      used[bit>>>3]|=1<<(bit&7)
    }
    if(i<next||!groups.includes(tag))continue
    const matches=poses.get(signature(data,i))??[]
    const match=matches.find(({records:r})=>{
      for(let j=0;j<r.length;j+=8){
        if(data[i+j]-data[i]!==r[j]-r[0]||data[i+j+1]-y!==r[j+1]-r[1]||
           data[i+j+2]-data[i+2]!==r[j+2]-r[2]||data[i+j+4]-y!==r[j+4]-r[1]||
           (data[i+j+6]&65535)!==r[j+6]||data[i+j+7]!==r[j+7])return false
      }
      return true
    })
    assert(match,'不能从已绘制的竖段还原完整模型')
    const {records:r,form,model,tier,family,h,span}=match
    next=i+r.length
    const x=u+24-r[0],z=v+24-r[2],bottom=y-r[1]
    const root=fieldAt(page,x,z)
    assert.equal(root.ground[cellAt(root,x,z)],bottom,'根脚悬空')
    const gx=x+page.x,gz=z+page.z
    assert(surveyAt(growth.marine.temperature,gx+.5,gz+.5)>204)
    // Read the actual first and last emitted stacks, independent of the root index.
    for(const k of [i,next-8]){
      const point=[(data[k]+.5)/10,(data[k+1]+data[k+4])/20,(data[k+2]+.5)/10]
      assert.equal(coralAt(coast,form.species,point),form.profile,'拾取了另一株')
    }
    blooms.push({gx,gz,bottom,model,tier,family,h,span})
  }
  assert.equal(page.coralRoots?.length??0,blooms.length)
  assert.equal(blooms.length,groups.reduce((n,g)=>n+(stats['species'+(g-18)]??0),0))
  return {blooms,data,digest:createHash('sha256').update(data).digest('hex')}
}

function summary(items){
  const count=key=>new Set(items.map(a=>a[key])).size
  const by=key=>[0,1,2,3].map(k=>items.filter(t=>t[key]===k).length)
  const range=key=>[Math.min(...items.map(a=>a[key])),Math.max(...items.map(a=>a[key]))]
  return {n:items.length,types:count('model'),heights:count('h'),h:range('h'),span:range('span'),
    families:by('family'),tiers:by('tier')}
}
function flat(depth,heat,level=0,roof=false){
  const seed=42,stride=1<<level,edge=tile/stride
  const bed=new Int16Array(bedEdge**2).fill(-depth)
  const temperature=new Uint8Array(bed.length).fill(heat)
  const field={x:0,z:0,width:tile,edge,stride,level,bed,seed,ground:new Int16Array(edge*edge).fill(-depth),
    depth:new Uint8Array(edge*edge),layers:[]}
  if(roof){
    field.depth.fill(1)
    field.layers.push({low:new Int16Array(edge*edge).fill(-depth+1),high:new Int16Array(edge*edge).fill(9),label:new Uint8Array(edge*edge).fill(1)})
    field.parts=[null,{active:true}]
  }
  return inspect({x:0,z:0,seed,top:-depth,stride,fields:[field]},{reef:1,marine:{temperature}})
}
// Isolate two touching roots either side of x=0. Never decide a tie by page order.
{
  const a=corals[0][0][0],b=corals[0][0][1]
  const grid={stride:1,edge:tile,width:tile,ground:new Int16Array(tile*tile).fill(-35)}
  const edge=(x,u,form)=>({x,z:0,fields:[grid],coralRoots:new Uint32Array([u|(20<<9)|(form.slot<<20)])})
  const pages=new Map([[address(-1,0),edge(-tile,tile-2,a)],[address(0,0),edge(0,1,b)]])
  const at=x=>coralAt({flora:lib,pages},a.species,[x,-3.25,2.05])
  assert.equal(at(-.05),a.profile)
  assert.equal(at(.05),b.profile)
  assert.equal(at(0),null)
  assert.equal(coralAt({flora:lib,pages},3,[.05,-3.25,2.05]),null)
  assert.equal(coralAt({flora:lib,pages},a.species,[-.05,NaN,2.05]),null)
  pages.delete(address(0,0))
  assert.equal(at(.001),a.profile)
  assert.equal(at(.05),null)
  assert.equal(coralAt({flora:lib,pages},a.species,[-.05,-3.15,2.05]),null,'空隙不能拾取')
}
const base=flat(35,242)
assert(base.blooms.length&&summary(base.blooms).tiers.every(Boolean))
for(const n of [1,2,3]){
  const coarse=flat(35,242,n)
  assert.deepEqual(coarse.blooms.filter(e=>e.tier>=2),base.blooms.filter(e=>e.tier>=2))
}
assert.equal(flat(35,242).digest,base.digest)
for(const [d,c] of [[6,242],[35,204],[35,80],[191,242],[120,242]])assert.equal(flat(d,c).blooms.length,0)
assert.equal(flat(35,242,0,true).blooms.length,0)
const low=flat(7,242)
assert(low.blooms.length&&low.blooms.every(b=>b.h<7))
console.log(JSON.stringify({flat:summary(base.blooms),shallows:summary(low.blooms)}))

const active=selectBand(marine,'tropical'),band=marine.bands[active]
const views=seaShots(relief.shots,band)
const cold=seaShots(relief.shots,marine.bands[selectBand(marine,'cold')])
assert.deepEqual(cold.find(s=>s.id==='channel').eye,[-5.86,-1.2,1.45])
assert.deepEqual(views.map(s=>s.id),cold.map(s=>s.id))
for(const seed of [42,7,0,314159,4294967295]){
  const read=async(x,z,edge,stride)=>grid(await sample({region:2,seed,generation:'continuous',kind:'grid',x,z,edge,stride}),info)
  const {site,bed,marine:study}=await seaSurvey(read,marine,active)
  const {sites}=layout(seaPaths(relief,band,seed,site))
  const shelf=coastalShelf(sites,seed,bed)
  const growth={...band.growth,marine:{temperature:study.temperature}}
  const shots=views.filter(s=>['dive','channel','deep','slope','garden'].includes(s.id))
    .map(v=>frameShot(v,sites,seed,bed,shelf))
  const deep=shots.find(s=>s.id==='deep').eye
  const innerKeys=new Set([address(-1,-1),address(0,-1),address(-1,0),address(0,0)])
  const outerKeys=new Set([address(Math.floor(deep[0]*10),Math.floor(deep[2]*10)),
    address(Math.floor((deep[0]+8)*10),Math.floor((deep[2]-2)*10))])
  const keys=new Set([...innerKeys,...outerKeys])
  // Compare the preview at full resolution with the game's actual moving
  // window, anchored in original world cells rather than the local camera.
  const garden=shots.find(s=>s.id==='garden').eye
  const low=(world,eye)=>(Math.floor((world+eye*10)/32)-11)*32-world
  const x0=low(site.x,garden[0]),z0=low(site.z,garden[2]),extent=23*32
  const bins=new Uint16Array(23*23)
  let large=0,young=0
  for(let x=Math.floor(x0/tile)*tile;x<x0+extent;x+=tile)
    for(let z=Math.floor(z0/tile)*tile;z<z0+extent;z+=tile)keys.add(address(x,z))
  assert(keys.size<=18)
  const pages=new Map()
  for(const key of keys){
    const src=sites.get(key)
    const field=samplePage(src,0,seed,bed,shelf)
    components(field)
    pages.set(key,{x:src.x,z:src.z,seed,key,stride:1,fields:[field]})
  }
  connectPages(pages)
  const inside=[],outside=[],clearance={}
  for(const [key,page] of pages){
    const [field]=page.fields
    page.dry=field.dry
    page.suspended=field.parts.length>1
    page.top=field.top
    const {blooms,data}=inspect(page,growth,shelf)
    for(const b of blooms){
      variants.add(b.model)
      if(innerKeys.has(key))inside.push(b)
      if(outerKeys.has(key))outside.push(b)
      const u=Math.floor((b.gx-x0)/32),v=Math.floor((b.gz-z0)/32)
      if(u<0||u>=23||v<0||v>=23)continue
      bins[u+v*23]++
      if(b.tier>=2)large++
      else young++
    }
    for(const {id,eye:[x,y,z]} of shots){
      if(address(Math.floor(x*10),Math.floor(z*10))!==key)continue
      let d=Infinity
      for(let j=0;j<data.length;j+=8)if(groups.includes(data[j+7]>>>8)){
        const distance=Math.hypot(Math.max(0,data[j]-x*10,x*10-data[j+3]),Math.max(0,data[j+1]-y*10,y*10-data[j+4]),
          Math.max(0,data[j+2]-z*10,z*10-data[j+5]))
        d=Math.min(d,distance)
      }
      clearance[id]=Math.round(d*10)/100
    }
  }
  const close=inside.filter(b=>b.gx>=-50&&b.gx<110&&b.gz>=-170&&b.gz< -10)
  const crowded=bins.filter(n=>n>4)
  const resident={roots:large+young,large,young,peak:Math.max(...bins),crowded:crowded.length,
    overFour:crowded.reduce((s,n)=>s+n-4,0),pages:Math.ceil((large+young)/1024)}
  console.log(JSON.stringify({seed,inner:summary(inside),close:summary(close),outer:summary(outside),clearance,resident}))
  for(const items of [inside,close,outside]){
    const local=summary(items)
    assert(local.families.every(Boolean)&&local.tiers.every(Boolean),'轮廓或尺寸档位缺失')
  }
  for(const id of ['dive','channel','garden']){
    assert(clearance[id]>=.5,seed+' 的 '+id+' 镜头被珊瑚遮住')
  }
}
assert.deepEqual(variants,targetIds,'有造型未在实测海床落位')
console.log('核验完成。实际热带样地出现 '+variants.size+' 款。')

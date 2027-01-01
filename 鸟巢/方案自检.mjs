// 离线方案样例和素材交叉检查。不会启动游戏、改写源文件或模拟服务器的真实调度。
import assert from 'node:assert/strict'
import { runInNewContext } from 'node:vm'
import { reviewOneShotWave } from '../../../Tools/Verification/AudioOnsets.mjs'
import { readFileSync, readdirSync, existsSync } from 'node:fs'

import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

assert.ok(process.argv.slice(2).every(arg=>arg==='--sources'),'用法 node 方案自检.mjs [--sources]')
const dir = new URL('./', import.meta.url)
const read = name => readFileSync(new URL(name, dir), 'utf8')
const list = readdirSync(dir)
const page = read('补充动作.html')
const ui = JSON.parse(page.match(/^const \[groups,faces,clips,models\]=(.+)$/m)[1])
const [groups, faces, clips, models] = ui
const {variants,cellMeters}=JSON.parse(read('巢内适配.json'))
assert.equal(cellMeters,.1)
const gallery = read('造型预览.html')
const [,paletteText,rowText]=gallery.match(/^const ink=(.+),rows=(\[.+\]);$/m)
const ink=JSON.parse(paletteText), galleryRows=JSON.parse(rowText)
assert.deepEqual(galleryRows.map(m=>m.file),variants.map(v=>v.model),'造型页应只包含入选的鸟巢')
for (const ext of ['vox','blend']) assert.ok(gallery.includes('href="${d.file}.' + ext + '" download'))
const photos = [...read('选址预览.html').matchAll(/<img [^>]*src="([^"]+\.jpg)"/g)].map(m=>m[1])
assert.deepEqual(photos.sort(),list.filter(n=>n.endsWith('.jpg')).sort(),'核对选址图与原图')
const key = pt => pt.join(',')
const media = list.filter(n => n.endsWith('.html'))
for (const file of ['接入方案.md', ...media]) {
  const doc = read(file)
  const headings = file.endsWith('.md') ? new Set([...doc.matchAll(/^#{1,6} (.+)$/gm)].map(m=>m[1].replace(/[、，]/g,''))) : null
  const links = file.endsWith('.md') ? /\]\(([^)]+)\)/g : /(?:src|href)="([^"]+)"/g
  for (const [, path] of doc.matchAll(links)) {
    if (path.startsWith('${d.file}')) continue // 每个造型的两个动态下载地址由下文逐项核对
    if (headings && path.startsWith('#')) {
      assert.ok(headings.has(path.slice(1)), file + ' → ' + path)
    } else {
      assert.ok(existsSync(new URL(path.split('#')[0], dir)), file + ' → ' + path)
    }
  }
  if (file.endsWith('.html')) for (const other of media) {
    if (other !== file) assert.ok(doc.includes('href="' + other + '"'), file + ' → ' + other)
  }
}
assert.equal(groups.length, 16)
assert.equal(faces.length, 721)
assert.deepEqual(clips.map(a => a[0]), ['NestDoze','NestWake','NestRise','NestWeave','NestLaunch','NestPick','NestPreen','NestTend','NestAlert'])
const poses = new Map()
let last
for (const [name, frames, count, payload] of clips) {
  const data = Buffer.from(payload, 'base64')
  const width = groups.length * 12
  assert.equal(count, Math.ceil(frames * 30 / 24) + 1)
  assert.equal(data.byteLength, width * count * 4)
  const samples = new Float32Array(data.buffer, data.byteOffset, width * count)
  assert.ok(samples.every(Number.isFinite))
  const first = samples.slice(0,width), end = samples.slice(-width)
  const same = (lhs,rhs) => lhs.every((x,i) => Math.abs(x - rhs[i]) < 1e-5)
  if (['NestWake','NestRise','NestWeave','NestLaunch'].includes(name)) assert.ok(same(last,first), name)
  if (['NestPreen','NestTend','NestAlert'].includes(name)) {
    assert.ok(same(first,end),name)
    assert.ok(same(first,poses.get(name==='NestPreen'?'NestDoze':'NestWeave')),name)
  }
  poses.set(name,first)
  last=end
  assert.ok(last.some((x,i) => Math.abs(x - samples[width * (count >> 1) + i]) > 1e-3), name)
}

function source(file) {
  const b = readFileSync(new URL(file, dir))
  assert.equal(b.toString('ascii', 0, 4), 'VOX ')
  let origin, size, voxels, rgba
  for (let i = 20; i < b.length;) {
    const type = b.toString('ascii', i, i+4), end = i+12+b.readUInt32LE(i+4)
    const chunk = b.subarray(i+12, end)
    i = end + b.readUInt32LE(i+8)
    if (type === 'SIZE') size = [0,4,8].map(k => chunk.readInt32LE(k))
    if (type === 'XYZI') voxels = chunk
    if (type === 'RGBA') rgba = chunk
    if (type === 'nTRN' && chunk.readInt32LE() === 2) {
      const a = chunk.lastIndexOf('_t') + 2
      origin = chunk.toString('ascii',a+4,a+4+chunk.readUInt32LE(a)).split(' ').map(Number)
    }
  }
  const rows = []
  for (let j=0; j<voxels.readUInt32LE(); j++) {
    const v=voxels.subarray(j*4+4,j*4+8), color=(v[3]-1)*4
    rows.push([...origin.map((x,k) => x + v[k] - (size[k]>>1) - Number(k===2)), ...rgba.subarray(color,color+3)])
  }
  return rows
}
function shape(rows, plan) {
  const cells = new Map(rows.map(row => [key(row.slice(0,3)),row.slice(3)]))
  assert.equal(cells.size,plan.sourceVoxels)
  for (const [from,to] of plan.moves) {
    assert.ok(cells.has(key(from)) && !cells.has(key(to)) && from[2]>=0 && to[2]>=0)
    cells.set(key(to),cells.get(key(from)))
    cells.delete(key(from))
  }
  assert.deepEqual([...cells.values()].map(key).sort(),rows.map(r=>key(r.slice(3))).sort())
  const floor = [...cells.keys()].filter(k=>k.endsWith(',-1'))
  const seen = new Set(floor)
  while (floor.length) {
    const p = floor.pop().split(',').map(Number)
    for (const ax of [0,1,2]) for (const d of [-1,1]) {
      const q = p.slice()
      q[ax] += d
      const s = key(q)
      if (!seen.has(s) && cells.has(s)) {seen.add(s);floor.push(s)}
    }
  }
  assert.equal(seen.size,cells.size,'悬空残格 ' + plan.model)
  for (const x of [-2,-1,0,1]) for (const y of [-1,0]) {
    let [u,v] = [x+plan.offsetInBirdAxes[0],y+plan.offsetInBirdAxes[1]]
    for (let r=0; r<plan.quarterTurns; r++) [u,v]=[-v-1,u]
    assert.ok(cells.has(key([u,v,-1])),plan.model + ' 脚下缺格')
  }
  const adjusted=[...cells].map(([loc,rgb])=>[...inBirdAxes(loc.split(',').map(Number),plan),...rgb])
  return {occupied:[...cells.keys()].map(s=>s.split(',').map(Number)),adjusted}
}
// 预览直接执行自身的开关代码。原点摆放不能残留试摆时的朝向或偏移。
const previewCells=runInNewContext(page.slice(page.indexOf('function nestCells('),page.indexOf('function weave('))+'\nnestCells')
function checkPreview(model,adjusted,expected) {
  const shown=Array.from(previewCells(model,adjusted).values(),([p,c])=>key([...p,...c]))
  assert.deepEqual(shown.sort(),expected.map(key).sort(),model.plan.model+(adjusted?' 试摆':' 原点摆放'))
}
const fitted=[]
assert.deepEqual(variants,models.map(m=>m.plan))
assert.deepEqual(variants.map(p=>p.model+'.vox').sort(),list.filter(x=>x.endsWith('.vox')).sort())
for (const [i,{rows,plan}] of models.entries()) {
  assert.equal(plan.model, (i<6?'01-':'02-')+(i%6+1)+(i<6?'-Meadow':'-Briar'))
  assert.ok(list.includes(plan.model+'.blend'))
  assert.deepEqual(rows,source(plan.model+'.vox'))
  const card=galleryRows[i], drawn=[]
  for(const [z,layer] of card.maps.entries()) for(const [y,row] of layer.split('\n').entries()){
    for(const [x,c] of [...row].entries()) if(c!=='.'){
      drawn.push([x+card.lower[0],card.lower[1]-y,z-1,...Buffer.from(ink[c],'hex')])
    }
  }
  assert.equal(drawn.length,card.count)
  assert.deepEqual(drawn.sort(),rows.slice().sort(),plan.model+' 造型页格位或颜色不符')
  const {occupied,adjusted}=shape(rows,plan)
  checkPreview(models[i],false,rows)
  checkPreview(models[i],true,adjusted)
  fitted.push(occupied)
}
assert.equal(models.length,12)
assert.throws(()=>shape(models[7].rows,{...variants[7],moves:[[[0,0,-1],[0,0,1]]]}))
console.log('素材与接点已核对', models.length,'款巢',clips.length,'段补充动作')


// 从六向合面恢复 5 cm 刚性体素。三个方向独立扫描，避免把凹处或镂空填成实心。
function birdCells(axis) {
  const lines=new Map(),u=(axis+1)%3,v=(axis+2)%3
  for(const [g,,normal,points] of faces) {
    if(Math.abs(normal[axis])<.99) continue
    const col=d=>points.map(p=>Math.round(p[d]*20))
    const a=col(u),b=col(v),z=col(axis)
    assert.equal(new Set(z).size,1)
    for(let i=Math.min(...a);i<Math.max(...a);i++) for(let j=Math.min(...b);j<Math.max(...b);j++){
      const id=key([g,i,j])
      if (!lines.has(id)) lines.set(id,[])
      lines.get(id).push([z[0],Math.sign(normal[axis])])
    }
  }
  const cells=groups.map(()=>[])
  for(const [id,edges] of lines) {
    const [g,i,j]=id.split(',').map(Number)
    edges.sort(([a],[b])=>a-b)
    assert.equal(edges.length%2,0,id)
    for(let k=0;k<edges.length;k+=2) {
      const [[start,entry],[stop,exit]]=edges.slice(k,k+2)
      assert.ok(entry===-1 && exit===1 && start<stop,id)
      for(let n=start;n<stop;n++){
        const pt=[]
        pt[axis]=n
        pt[u]=i
        pt[v]=j
        cells[g].push(pt.map(x=>(x+.5)*.05))
      }
    }
  }
  return cells.map(c=>c.sort())
}

// 旋转立方体与轴对齐巢格的分离轴。只扣去 1 微米浮点误差，贴面不算穿入。
const eps=1e-6
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const cross=([x,y,z],[i,j,k])=>[y*k-z*j,z*i-x*k,x*j-y*i]
const axes=[[1,0,0],[0,1,0],[0,0,1]]
function cubeTest(m) {
  const rot=axes.map((_,i)=>[m[i],m[i+4],m[i+8]])
  const normal=cross(rot[0],rot[1])
  assert.ok(Math.abs(dot(normal,rot[2])-1)<1e-5 && rot.every(v=>Math.abs(dot(v,v)-1)<1e-5),'非刚性姿态')
  const radius=a=>.025*(Math.abs(dot(a,rot[0]))+Math.abs(dot(a,rot[1]))+Math.abs(dot(a,rot[2])))
  const extent=axes.map(radius)
  const tests=[]
  for(const a of [...rot,...axes.flatMap(v=>rot.map(w=>cross(v,w)))]) {
    const len=Math.hypot(...a)
    if(len<1e-9) continue
    tests.push([...a,radius(a)+.05*(Math.abs(a[0])+Math.abs(a[1])+Math.abs(a[2]))-eps*len])
  }
  return {extent,tests}
}
function intersects(tests,x,y,z) {
  for(const a of tests) if(Math.abs(a[0]*x+a[1]*y+a[2]*z)>=a[3]) return false
  return true
}

// 轴对齐外包盒会误报旋转翼尖。与格角分开、擦边、穿进三种位置应当可区分。
{
  const c=Math.SQRT1_2
  const {tests}=cubeTest([c,-c,0,0,c,c,0,0,0,0,1,0])
  assert.ok(!intersects(tests,.08,.08,0))
  assert.ok(!intersects(tests,.05+.025*c,.05+.025*c,0))
  assert.ok(intersects(tests,.067,.067,0))
}
const launchOffset=runInNewContext(page.match(/^function launchOffset\(f\) \{[^}]+\}/m)[0]+'\nlaunchOffset')
const rigid=birdCells(0)
for(const axis of [1,2]) assert.deepEqual(birdCells(axis),rigid)
const samePose=(a,b)=>a.length===b.length&&a.every((x,i)=>Math.abs(x-b[i])<1e-5)
const width=groups.length*12
function inspectPoses(motions) {
  // 同一姿态先求鸟身实际覆盖的所有 10 cm 格，再同各款实体格求交。
  const collision=new Map(), stance=new Set()
  let high=-Infinity,low=Infinity,landing,leave
  // 以现有 WildlifeDistanceVerification 的 1 cm 脚掌接触带识别脚底。身体和巢壁没有这项豁免。
  const contactBand=.01
  let sampled=0
  for(const [name,[ticks,samples]] of motions){
    assert.equal(samples.length,width*ticks.length,name)
    assert.ok(samples.every(Number.isFinite),name)
    const takeoff=name==='NestLaunch'
    for(const [i,tick] of ticks.entries()) {
      const [dx,dy,dz]=name==='NestLaunch'?launchOffset(tick/5):[0,0,0]
      const soles=[]
      for(const [g,part] of rigid.entries()) {
        const j=i*width+g*12,m=samples.subarray(j,j+12)
        const {extent:[rx,ry,rz],tests}=cubeTest(m)
        const foot=groups[g]==='LeftFoot' || groups[g]==='RightFoot'
        let bottom=Infinity, support
        for(const [a,b,c] of part) {
          const x=m[0]*a+m[1]*b+m[2]*c+m[3]+dx
          const y=m[4]*a+m[5]*b+m[6]*c+m[7]+dy
          const z=m[8]*a+m[9]*b+m[10]*c+m[11]+dz
          if(foot&&z-rz<bottom) {
            bottom=z-rz
            support=key([Math.floor(x*10),Math.floor(y*10),-1])
          }
          if(name==='NestPick') continue
          // 每轴宽度小于一格。先按世界轴排除，再检验其余十二条轴。
          for(let u=Math.floor((x-rx+eps)*10);u<=Math.floor((x+rx-eps)*10);u++)
            for(let v=Math.floor((y-ry+eps)*10);v<=Math.floor((y+ry-eps)*10);v++)
              for(let w=Math.floor((z-rz+eps)*10);w<=Math.floor((z+rz-eps)*10);w++) {
                if(foot&&w===-1) continue
                const cell=u+','+v+','+w
                if(!collision.has(cell)&&intersects(tests,x-(u+.5)*.1,y-(v+.5)*.1,z-(w+.5)*.1))
                  collision.set(cell,{name,tick,part:groups[g],cell})
              }
        }
        if(foot) soles.push([bottom,support])
      }
      assert.equal(soles.length,2)
      const planted=soles.every(([z])=>Math.abs(z)<=contactBand)
      if(name==='NestReturn' && planted && landing===undefined) landing=tick
      if(takeoff && !planted && leave===undefined) leave=tick
      const expected=name==='NestReturn'?tick>=100:takeoff?tick<=40:true
      for(const [bottom,support] of soles) {
        assert.ok(expected?Math.abs(bottom)<=contactBand:bottom>contactBand,name+' 脚底异常 '+tick+'/120 s '+bottom+'m')
        if(expected && name!=='NestPick'){
          stance.add(support)
          high=Math.max(high,bottom)
          low=Math.min(low,bottom)
        }
      }
    }
    if(name!=='NestPick') sampled+=ticks.length
  }
  return {collision,sampled,stance,low,high,landing,leave}
}
function inBirdAxes([x,y,z],p){
  for(let i=0;i<p.quarterTurns;i++) [x,y]=[y,-1-x]
  return [x-p.offsetInBirdAxes[0],y-p.offsetInBirdAxes[1],z]
}
function readPoses() {
  const bytes=execFileSync('python',['-B',fileURLToPath(new URL('读取巢源.py',dir))],
    {maxBuffer:4*1024*1024,windowsHide:true,env:{...process.env,OPENBLAS_NUM_THREADS:'1'}})
  const source=JSON.parse(bytes)
  assert.deepEqual(source.groups,groups)
  assert.equal(source.surfaces.length,faces.length)
  for(const [i,[g,,,points]] of faces.entries())
    assert.deepEqual(source.surfaces[i],[g,points.map(p=>p.map(x=>Math.round(x*20)||0))],'鸟身刚性分组或形状 面 '+i)
  assert.equal(source.nests.length,models.length)
  for(const [i,nest] of source.nests.entries()) assert.deepEqual(nest.sort(),models[i].rows.slice().sort(),variants[i].model)
  const all=new Map()
  for(const [name,[ticks,payload]] of Object.entries(source.motions)) {
    const data=Buffer.from(payload,'base64')
    const frames=new Float32Array(data.buffer,data.byteOffset,data.length/4)
    all.set(name,[ticks,frames])
  }
  return all
}
const previewPoses=new Map(clips.map(([name,length,n,blob])=>{
  const d=Buffer.from(blob,'base64')
  return [name,[Array.from({length:n},(_,i)=>Math.min(i*4,length*5)),new Float32Array(d.buffer,d.byteOffset,d.length/4)]]
}))
const full=process.argv.includes('--sources')
const motions=full?readPoses():previewPoses
if(full) {
  for(const [name,[ticks,data]] of previewPoses) {
    const [times,source]=motions.get(name)
    for(const [i,tick] of ticks.entries()){
      const j=times.indexOf(tick)
      assert.ok(j>=0&&samePose(source.subarray(j*width,(j+1)*width),data.subarray(i*width,(i+1)*width)),name+' 预览帧 '+i)
    }
  }
}

const {collision,sampled,stance,low,high,landing:landingTick,leave}=inspectPoses(motions)
function reviewCup(name,cells){
  const placed=new Set(cells.map(key))
  for(const cell of stance) assert.ok(placed.has(cell),name+' 落脚投影缺支撑 '+cell)
  for(const cell of placed) {
    const hit=collision.get(cell)
    if(hit) assert.fail(name+' '+hit.name+' '+hit.tick+'/120 秒 '+hit.part+' 穿入巢格 '+cell)
  }
}
let unfitted=0
for(const [i,{rows,plan}] of models.entries()){
  const adjusted=fitted[i].map(p=>inBirdAxes(p,plan))
  reviewCup(plan.model,adjusted)
  const raw=rows.map(r=>r.slice(0,3))
  const hits=raw.map(p=>collision.get(key(p))).filter(Boolean)
  if(hits.length) unfitted++
  const example=hits.find(h=>h.part.startsWith('Wing'))??hits[0]
  console.log(plan.model,'原点相交',hits.length,'格，试摆 0 格',example?
    [example.name,example.part,example.tick+'/120 秒',example.cell].join(' '):'')
}
// 确认能查出站位少一格和实体侵入。注入的障碍只存在于本次断言中。
const clear=fitted[7].map(p=>inBirdAxes(p,variants[7]))
assert.throws(()=>reviewCup('空底',clear.filter(p=>p[2]!==-1)),/缺支撑/)
assert.throws(()=>reviewCup('封口',clear.concat([[0,0,2]])),/穿入巢格/)
assert.equal(leave,44)
if(full) {
  assert.equal(landingTick,100)
  const pose=(name,tick)=>{
    const [ts,raw]=motions.get(name)
    const i=tick===undefined?ts.length-1:ts.indexOf(tick)
    assert.ok(i>=0)
    return raw.subarray(i*width,(i+1)*width)
  }
  for(const [from,to] of [['NestReturn','NestRest'],['NestRest','NestRest'],['NestRest','NestWatch'],
      ['NestWatch','NestRest'],['NestRest','NestDoze'],['NestSettle','NestSleep'],['NestSleep','NestSleep'],
      ['NestDoze','NestSleep'],['NestSleep','NestWake'],['NestWake','NestRest'],['NestRest','NestRise']])
    assert.ok(samePose(pose(from),pose(to,0)),from+' → '+to+' 的接点发生跳变')
  for(const to of ['NestRise','NestWeave','NestLaunch','NestAlert','NestTend']){
    const stand=to==='NestRise'?pose(to):pose(to,0)
    assert.ok(samePose(pose('NestReturn',130),stand),'归巢站稳与 '+to+' 接点不符')
  }
  if(!samePose(pose('NestRise'),pose('NestSettle',0))) console.log('待实机复核：站姿转 NestSettle 必须混合，不能硬切。')
}
console.log(full?'源工程及预览一致':'仅预览动作，源工程需另加 --sources',rigid.flat().length,'个鸟身体素，',
  motions.size-1,'段巢边动作，',sampled,'个采样时刻 ×',variants.length,'款，另验巢外取材')
console.log('原点摆放检出相交',unfitted,'款，试摆后巢壁与非足部穿入 0，站立脚底相对托底面',
  (low*1000).toFixed(4),'至',(high*1000).toFixed(4),'mm')

// 检查预览真正使用的声音和触发器，播放设备用记录调用的替身。正式混音需要进游戏复核。
{
  const plays=[]
  class Clip {
    load() { this.readyState=4 }
    play() {
      plays.push({src:this.src,gain:this.volume,rate:this.playbackRate})
      return Promise.resolve()
    }
    pause() { this.paused=true }
  }
  const tab={hidden:false}
  const sound=runInNewContext(read('巢边声效.js')+'\nNestSound',{Audio:Clip,document:tab})
  assert.ok(read('预览.html').includes('src="巢边声效.js"'))
  assert.ok(!page.includes('巢边声效.js') && !page.includes('NestSound'))
  assert.deepEqual(Object.keys(sound.cues),['NestReturn'])
  const [flap,touch]=sound.cues.NestReturn
  assert.equal(sound.cues.NestReturn.length,2)
  assert.ok(flap.wing && flap.gain===.48 && !touch.wing && touch.gain===.18)
  if(full) assert.equal(touch.frame*4,landingTick,'轻触声未对齐双脚落稳的首个预览帧')
  const library=[...sound.files.hay,...sound.files.twig]
  assert.deepEqual([...library].sort(),list.filter(f=>f.endsWith('.wav')).sort())
  for (const file of [...library,...sound.files.wing]) {
    const bytes=readFileSync(new URL(file,dir))
    reviewOneShotWave(bytes)
    assert.equal(bytes.readUInt32LE(24),48000)
    if(library.includes(file)){
      const padded=Buffer.from(bytes)
      padded.fill(0,44,44+960)
      assert.throws(()=>reviewOneShotWave(padded),/delayed/)
    }
  }
  function preview(model) {
    return sound.create({getAttribute:()=>'true',setAttribute(){}},{},model)
  }
  for(const [i,v] of variants.entries()) {
    const kind=i<6?'hay':'twig'
    const player=preview(v.model)
    plays.length=0
    for (const [name,,count] of clips) {
      player.start(name,0)
      for(let tick=0;tick<count;tick++) player.present(tick)
      assert.equal(plays.length,0,name+' 不应播放声音')
    }
    player.start('NestReturn',0)
    for(let t=0;t<90;t++){
      player.present(t)
      player.present(t)
      assert.equal(plays.length,t<7?0:t<25?1:2)
    }
    assert.ok(sound.files.wing.includes(plays[0].src) && sound.files[kind].includes(plays[1].src))
    assert.ok(plays[1].gain<plays[0].gain)
    player.start('NestReturn',0)
    player.present(7)
    player.present(25)
    assert.equal(plays.length,4)
    assert.notEqual(plays[1].src,plays[3].src)
    player.start('NestReturn',25)
    player.present(26)
    player.start('NestReturn',0)
    player.present(50)
    player.start('NestReturn',90)
    player.present(100)
    player.toggle()
    player.start('NestReturn',0)
    player.present(7)
    player.present(25)
    player.toggle()
    tab.hidden=true
    player.start('NestReturn',0)
    player.present(7)
    player.present(25)
    tab.hidden=false
    assert.equal(plays.length,4)
    player.start('NestReturn',24)
    player.present(25)
    player.present(25)
    player.present(26)
    assert.equal(plays.length,5,'落稳只响一次，不补播进入前的扑翼声')
    assert.ok(sound.files[kind].includes(plays.at(-1).src))
  }
  console.log('起音、十二款巢的扑翼与一次落稳轻响、拖动、静音及九段无声动作通过')
}

// 多鸟同时落巢时只保留最清楚的一声。只看当前发生的事件，不排队补播。
// audible 是本次距离、遮蔽和材质衰减后的响度。翼声、危险提示与玩家交互不走这个选择器。
function nestMix() {
  let busyUntil=0
  return (now,contacts) => {
    if(now<busyUntil) return null
    let best=null
    for(const c of contacts){
      if(!c.confirmed || c.masked || c.audible<=0 || c.action!=='land') continue
      if(!best || c.audible>best.audible ||
        (c.audible===best.audible && c.id<best.id)) best=c
    }
    if(best) busyUntil=now+best.duration
    return best?.id??null
  }
}
{
  const a={id:'a',action:'land',confirmed:true,audible:.2,duration:.111}
  const b={...a,id:'b',audible:.08}
  const c={...a,id:'c',audible:.28,duration:.107}
  const delivery={...a,id:'d',action:'deliver',audible:1}
  for(const batch of [[a,b,c],[c,a,b]]){
    const mix=nestMix()
    assert.equal(mix(0,batch),'c')
    assert.equal(mix(.1,[a]),null)
    assert.equal(mix(.3,[]),null)
    assert.equal(mix(.4,[a,delivery]),'a')
    assert.equal(mix(.7,[b]),'b')
  }
  for(const order of [[a,b],[b,a]]){
    const tied=nestMix()
    assert.equal(tied(0,order.map(x=>({...x,audible:.15}))),'a')
    assert.equal(tied(a.duration-1/48000,[b]),null)
    assert.equal(tied(a.duration,[]),null)
    assert.equal(tied(a.duration,[b]),'b')
  }
  const solo=nestMix()
  assert.equal(solo(0,[{...a,masked:true},{...b,audible:0},{...c,confirmed:false},{...delivery,action:'tend'}]),null)
  assert.equal(solo(.01,[delivery,{...delivery,action:'repair'}]),null)
  assert.equal(solo(.02,[a]),'a')
  console.log('多鸟错峰、遮蔽、无补播和交料修补全程静音样例通过')
}

// 小规模推演。使用真实 VOX 调整格，入口、出口和可达关系由测试提供。
// 同一巢的不同旋转可作为独立候选。该穷举仅用于三鸟三处，不用于世界运行时。
const compare = (a,b) => Number(a>b)-Number(a<b)
function footprint(index,x,y,z,turns=0,corridor=[]) {
  function placed([i,j,k]) {
    for (let t=0;t<turns;t++) [i,j]=[-1-j,i]
    return key([i+x,j+y,k+z])
  }
  return {solid:new Set(fitted[index].map(placed)), corridor:new Set(corridor.map(placed))}
}
const overlap=(a,b)=>[...a].some(x=>b.has(x))
function obstruct(a,b) {
  return overlap(a.solid,b.solid)||overlap(a.solid,b.corridor)||overlap(b.solid,a.corridor)
}
function place(candidates,unavailable,incompatible) {
  const birds=[...candidates.keys()].sort(compare)
  let best=[],bestValue=-Infinity
  const current=[]
  function visit(i,value) {
    if (i===birds.length) {
      if (current.length>best.length || current.length===best.length && value>bestValue) {
        best=current.slice()
        bestValue=value
      }
      return
    }
    const bird=birds[i]
    for (const [site,score] of [...candidates.get(bird)].sort((a,b)=>compare(a[0],b[0]))) {
      if (!Number.isFinite(score) || unavailable.has(site) || current.some(([,other])=>other===site || incompatible(site,other))) continue
      current.push([bird,site])
      visit(i+1,value+score)
      current.pop()
    }
    visit(i+1,value)
  }
  visit(0,0)
  return best
}
const sites=[footprint(7,0,0,0),footprint(7,7,0,0),footprint(7,22,0,0)]
const clash=(i,j)=>obstruct(sites[i],sites[j])
assert.equal([...sites[0].solid].filter(x=>sites[1].solid.has(x)).length,22)
const two=new Map([['A',[[0,1]]],['B',[[1,2]]]])
assert.deepEqual(place(two,new Set(),clash),[['B',1]])
two.get('B').push([2,0])
assert.deepEqual(place(two,new Set(),clash),[['A',0],['B',2]])
const landing=footprint(7,0,0,0,0,[[22,0,-1]])
assert.equal(overlap(landing.solid,sites[2].solid),false)
assert.ok(obstruct(landing,sites[2]) && obstruct(sites[2],landing))
for (let n=0;n<fitted.length;n++) for (let r=0;r<4;r++) {
  const at=footprint(n,-8,-20,9,r)
  assert.ok(obstruct(at,footprint(n,-8,-20,9,r)))
  assert.ok(!obstruct(at,footprint(n,-8,-20,25,r)))
}
const ids=[0,1,2]
const possible=[]
for (const a of [-1,...ids]) for (const b of [-1,...ids]) for (const c of [-1,...ids]) {
  const used=[a,b,c].filter(s=>s!==-1)
  if (new Set(used).size===used.length) possible.push([a,b,c])
}
let matches=0
for(let conflicts=0; conflicts<8; conflicts++) {
  const blocks=(i,j)=>Boolean(conflicts & (1<<(i+j-1)))
  for(let bits=0;bits<512;bits++) for(const blocked of [-1,...ids]) {
    const graph=new Map(ids.map(b=>[b,ids.filter(s=>bits & (1<<(b*3+s))).map(s=>[s,3-Math.abs(s-b)])]))
    const valid=possible.filter(row=>{
      if (!row.every((s,b)=>s===-1 || (s!==blocked && (bits & (1<<(3*b+s)))))) return false
      const mask=row.reduce((m,s)=>s<0?m:m|(1<<s),0)
      return !((conflicts&1)&&(mask&3)===3 || (conflicts&2)&&(mask&5)===5 || (conflicts&4)&&(mask&6)===6)
    })
    const score=row=>row.reduce((v,s,b)=>v+(s<0?0:103-Math.abs(s-b)),0)
    const best=Math.max(...valid.map(score))
    const pairs=place(graph,new Set([blocked]),blocks)
    const row=ids.map(b=>new Map(pairs).get(b)??-1)
    assert.ok(valid.some(q=>q.every((s,b)=>row[b]===s)))
    assert.equal(score(row),best)
    const reversed=new Map([...graph].reverse().map(([b,s])=>[b,s.slice().reverse()]))
    assert.deepEqual(pairs,place(reversed,new Set([blocked]),blocks))
    matches++
  }
}
console.log('独立巢位、入口及冲突配对',matches,'种组合通过')

// 当轮已确认能相遇的鸟，先比较共同活动次数，再比较路径长度和稳定身份。
// 不借用迭代次序，不合并原有两群。这里用字符串模拟会话内的身份。
function group(birds,contacts,visits) {
  const result=new Map(birds.map(b=>[b.id,b.flock??null]))
  const ready=new Set(birds.filter(b=>b.active && !b.alarm).map(b=>b.id))
  const pairs=contacts.filter(p=>p.passable && p.count>=visits && p.a!==p.b && ready.has(p.a) && ready.has(p.b))
    .map(p=>({...p, members:[p.a,p.b].sort()}))
    .sort((p,q)=>q.count-p.count || p.distance-q.distance || compare(p.members[0],q.members[0]) || compare(p.members[1],q.members[1]))
  for (const {members:[a,b]} of pairs) {
    const x=result.get(a),y=result.get(b)
    if (x && y) continue
    const id=x||y||[a,b].join('+')
    result.set(a,id)
    result.set(b,id)
  }
  return result
}
const member=(id,flock=null)=>({id,flock,active:true})
const pair=(a,b,count=2,distance=4)=>({a,b,count,distance,passable:true})
const alone=[member('a'),member('b')]
const together=group(alone,[pair('a','b'),pair('b','a')],2)
assert.deepEqual([...together.values()],['a+b','a+b'])
const birds=[...alone,member('c'),member('e','east'),member('e2','east'),member('w','west'),member('w2','west')]
const contacts=[pair('c','w',2,3),pair('e','c',2,2),pair('a','b'),pair('a','c',1),pair('w','e')]
const flock=group(birds,contacts,2)
assert.equal(flock.get('c'),'east')
assert.equal(flock.get('w'),'west')
assert.equal(flock.get('a'),'a+b')
for (const links of [contacts,[pair('c','w'),pair('e','c')],[pair('w','c',3),pair('c','e',2,1)]]) {
  const reversed=links.slice().reverse().map(p=>({...p,a:p.b,b:p.a}))
  assert.deepEqual(group(birds,links,2),group(birds.slice().reverse(),reversed,2))
}
assert.equal(group(birds,[pair('w','c',3),pair('c','e',2,1)],2).get('c'),'west')
assert.equal(group(birds,[pair('a','b'),pair('b','c')],2).get('c'),'a+b')
for(const invalid of [{active:false},{alarm:true}]) assert.equal(group([{...alone[0],...invalid},alone[1]],[pair('a','b')],2).get('b'),null)
assert.equal(group(alone,[pair('a','b',1),{...pair('b','a'),passable:false}],2).get('b'),null)

// 一行是同一批伙伴完成的一次活动，缺页、临时避险和重复通知都不能凑满分群条件。
function separated(rounds,threshold) {
  const seen=new Set()
  let n=0
  for(const r of rounds) {
    if(!r.observed || r.fleeing || seen.has(r.id)) continue
    seen.add(r.id)
    n=r.distinctRange && !r.reunited ? n+1 : 0
  }
  return n>=threshold
}
const trips=ids.map(id=>({id,observed:true,distinctRange:true}))
const split=(trips,cohort,remaining)=>cohort>=2 && remaining>=1 && separated(trips,3)
assert.ok(split(trips,2,1))
assert.ok(!split(trips,1,2) && !split(trips,2,0))
for(const patch of [{observed:false},{fleeing:true},{id:0},{reunited:true},{distinctRange:false}]) {
  assert.ok(!split([trips[0],{...trips[1],...patch},trips[2]],2,1))
}

// 同一组三鸟可临时分队，也可在确认分群后留下独居者。拆群不修改原巢。
function depart(members,leaving,history) {
  if(!separated(history,3) || !leaving.size || leaving.size>=members.length) return members
  const remaining=members.length-leaving.size
  return members.map(b=>({...b,flock:leaving.has(b.id)?(leaving.size>1?'new':null):(remaining>1?b.flock:null)}))
}
const original=['a','b','c'].map(id=>({...member(id,'old'),home:id}))
for (const leaving of [new Set(['a','b']),new Set(['c'])]) {
  assert.deepEqual(depart(original,leaving,trips.slice(1)),original)
  const splitBirds=depart(original,leaving,trips)
  assert.equal(splitBirds[2].flock,null)
  assert.ok(splitBirds[0].flock && splitBirds[0].flock===splitBirds[1].flock)
  assert.deepEqual(splitBirds.map(b=>b.home),['a','b','c'])
}

// 一次警报分步传播。隔墙、远处同群和已听过该次警报的鸟不能循环转发。
function relay(seen,front,neighbors) {
  const next=new Set()
  for(const id of front) for(const [other,perceived] of neighbors.get(id)??[]) {
    if(perceived && !seen.has(other)) next.add(other)
  }
  for(const id of next) seen.add(id)
  return next
}
const near=new Map([['a',[['b',true],['c',false]]],['b',[['a',true],['c',true]]],['c',[['b',true]]]])
const warned=new Set(['a'])
let wave=relay(warned,['a'],near)
assert.deepEqual([...wave],['b'])
wave=relay(warned,wave,near)
assert.deepEqual([...wave],['c'])
assert.equal(relay(warned,wave,near).size,0)

// 旧家可用时，换群或新址未落成均不能单独释放它。认领不补料，不重置缺口。
function relocate(bird,old,next,oldVersion,version) {
  if (!bird.active || !old.loaded || old.rev!==oldVersion || bird.home!==old.id || old.owner!==bird.id || !bird.persistent ||
    !next.loaded || !next.safe || !next.complete || next.owner || next.reserved!==bird.id || next.rev!==version) return false
  old.owner=null
  old.rev++
  next.owner=bird.id
  next.reserved=null
  next.rev++
  bird.home=next.id
  return true
}
function claim(nest,bird,version) {
  if (bird.home || !bird.active || !nest.loaded || nest.owner || nest.reserved || !nest.safe ||
      !nest.reusable || nest.rev!==version) return false
  bird.home=nest.id
  nest.owner=bird.id
  nest.age=0
  nest.rev++
  return true
}
const resident={...member('a'),home:'old',persistent:true}
const old={id:'old',owner:'a',rev:3,loaded:true,safe:true,reusable:true,age:0,missing:3}
const fresh={id:'new',rev:4,complete:true,reserved:'a',loaded:true,safe:true}
for (const patch of [{loaded:false},{safe:false},{complete:false},{owner:'b'},{reserved:'x'},{rev:5}]) {
  assert.ok(!relocate(resident,old,{...fresh,...patch},3,4))
  assert.equal(old.owner,'a')
}
assert.ok(!relocate({...resident,persistent:false},old,fresh,3,4))
assert.ok(!relocate(resident,old,fresh,2,4))
assert.ok(relocate(resident,old,fresh,3,4))
assert.equal(old.owner,null)
assert.equal(resident.home,'new')
const age=(n,elapsed)=>{if(n.loaded && !n.owner && !n.reserved) n.age+=elapsed}
function weather(n,version,limit) {
  if(!n.loaded || n.owner || n.reserved || n.rev!==version || n.age<limit) return false
  n.age=0
  n.missing++
  n.rev++
  return true
}
old.loaded=false
age(old,10)
assert.equal(old.age,0)
old.loaded=true
age(old,2)
assert.equal(old.age,2)
const unclaimed={...old}
assert.ok(weather(unclaimed,4,2))
assert.equal(unclaimed.missing,4)
assert.ok(!weather(unclaimed,4,2))
assert.ok(!claim(unclaimed,member('b'),4))
assert.ok(!weather({...old,reserved:'a'},4,2))
assert.ok(!claim(old,member('b'),3))
assert.ok(!claim({...old,safe:false},member('b'),4))
assert.ok(claim(old,member('b'),4))
assert.ok(!claim(old,member('c'),4))
assert.ok(!weather(old,4,2))
age(old,5)
assert.equal(old.age,0)
assert.equal(old.missing,3)
console.log('结伴、长期分群、警报、换巢和空巢争用样例通过')

// 排序用相对等级举例，出入口、实物承重和高处净空先单独否决。
// 同一次倒树冲击多个格，只计一次。近处确认安全的活动才消减风险。
function disturbance(events) {
  const seen=new Set()
  let loss=0
  for(const event of events) {
    if(!event.local || !event.active || seen.has(event.id)) continue
    seen.add(event.id)
    loss=event.destroyed ? loss+1 : Math.max(0,loss-1)
  }
  return loss
}
const fall={id:2,local:true,active:true,destroyed:true}
const quiet={...fall,id:3,destroyed:false}
assert.equal(disturbance([fall,fall,{...fall,id:5,local:false},{...quiet,active:false}]),1)
assert.equal(disturbance([fall,quiet]),0)
function rankSite(p,rain) {
  if(!p.supported || !p.clear || !p.elevated || !p.inbound || !p.outbound || p.danger) return -Infinity
  return p.cover*(rain?2:1)+p.concealment+p.food+p.spacing-p.travel-p.traffic-p.recentLoss
}
const branch={supported:true,clear:true,elevated:true,inbound:true,outbound:true,cover:0,concealment:2,food:2,spacing:1,travel:1,traffic:0,recentLoss:0}
const porch={...branch,cover:2,concealment:0,travel:2}
assert.ok(rankSite(branch,false)>rankSite(porch,false))
assert.ok(rankSite(branch,true)<rankSite(porch,true))
assert.ok(rankSite({...branch,recentLoss:2},false)<rankSite(porch,false))
assert.ok(rankSite({...porch,traffic:2},true)<rankSite(branch,true))
for (const patch of [{supported:false},{clear:false},{elevated:false},{danger:true}]) {
  assert.equal(rankSite({...branch,...patch},false),-Infinity)
}
// 排序和分配合在一起测。即使这是唯一的候选，不能用不安全位置填名额。
for(const bad of ['supported','clear','elevated','inbound','outbound']){
  const siteScore=rankSite({...branch,[bad]:false,food:999},false)
  const candidates=new Map([['a',[[0,siteScore]]],['b',[[1,-2]]]])
  assert.deepEqual(place(candidates,new Set(),()=>false),[['b',1]],bad+' 不能参与分配')
}
function guard(nearby,lastId) {
  const available=nearby.filter(b=>b.active && b.awake && !b.busy)
  if(available.length<2) return null
  return available.filter(b=>b.id!==lastId).sort((a,b)=>b.view-a.view || compare(a.id,b.id))[0].id
}
const watching=alone.map(b=>({...b,awake:true,view:1}))
const first=guard(watching,null)
assert.notEqual(first,guard(watching,first))
assert.equal(guard([watching[0],{...watching[1],busy:true}],first),null)
assert.equal(guard(watching.map(b=>({...b,awake:false})),first),null)

// 目的、巢权、实际接触、姿态分别取值。施工点以已确认的施工权和硬支点作为目标。
function activity(s) {
  if (!s.alive) return '解除归属'
  if (s.unsupported) return '真实下落'
  if (!s.ai) return '暂停自主行为'
  if (s.danger) return '避险'
  if (!s.loaded) return '等数据'
  if (s.night && s.carry) return '先安置携料'
  const work=s.night && s.home?.usable ? null : s.site
  const goal=work??s.home
  if (!goal && s.carry) return '先安置携料'
  if (!goal) return s.night?'高处暂栖':s.flock?'群旁选址':'沿途选址'
  if (!goal.loaded) return '等数据'
  if (work ? (goal.reserved!==s.id || goal.owner) : goal.owner!==s.id) return '重选目标'
  if (work && s.night) return '高处暂栖'
  if (s.blocked) return '改道或暂栖'
  const deliver=s.intent==='送材' && (work || s.repair) && s.gap
  if (s.carry && (!deliver || s.carry!==goal.material)) return '先安置携料'
  if (work && !s.carry) return '取材'
  if (s.air) return '进场'
  if (!s.atNest) return '归巢'
  const hit=s.contact
  if (!hit || !hit.settled || !hit.hard || hit.id!==goal.id || hit.rev!==goal.rev) return '复核落点'
  if (!hit.clear || hit.occupied) return '改道或暂栖'
  if (deliver && s.carry) return hit.inReach?'铺材':'调整站位'
  if (work || !hit.inside || !goal.usable) return '调整站位'
  if (s.guard) return '警戒'
  if (s.intent==='睡觉' && s.tired && s.night) return '睡眠'
  return '清醒休息'
}
const home={id:'old',owner:'bird',rev:7,material:'hay',usable:true,loaded:true}
const site={...home,id:'work',owner:null,reserved:'bird',usable:false}
const contact={id:home.id,rev:7,settled:true,inside:true,hard:true,inReach:true,clear:true,occupied:false}
const safe={alive:true,id:'bird',ai:true,loaded:true,home,contact,atNest:true,intent:'休息'}
const sleep={night:true,tired:true,intent:'睡觉'}
const delivery={carry:'hay',repair:true,gap:true,intent:'送材'}
for (const [params,expected] of [
  [{},'清醒休息'],[sleep,'睡眠'],[{...sleep,guard:true},'警戒'],[{...sleep,tired:false},'清醒休息'],
  [{...sleep,air:true},'进场'],[{...sleep,atNest:false},'归巢'],[{...sleep,blocked:true},'改道或暂栖'],
  [{home:null,flock:true},'群旁选址'],[{home:null},'沿途选址'],[{home:null,night:true},'高处暂栖'],
  [{...delivery,home:null,site,contact:{...contact,id:site.id,inside:false}},'铺材'],
  [delivery,'铺材'],[{...delivery,atNest:false},'归巢'],[{...delivery,air:true},'进场'],
  [{...delivery,carry:'birch_log'},'先安置携料'],[{...delivery,night:true},'先安置携料'],
  [{...delivery,gap:false},'先安置携料'],[{...delivery,intent:'理巢'},'先安置携料'],
  [{site,home:null},'取材'],[{site,...sleep},'睡眠'],[{site,home:null,night:true},'高处暂栖'],
  [{loaded:false,home:null},'等数据'],[{danger:true,night:true},'避险'],[{ai:false,carry:'hay'},'暂停自主行为'],
  [{unsupported:true,ai:false},'真实下落'],[{alive:false,unsupported:true},'解除归属']
]) assert.equal(activity({...safe,...params}),expected)
for(const invalid of [{contact:null},{home:{...home,owner:'other'}},
  ...[{id:'other'},{rev:6},{hard:false},{settled:false}].map(c=>({contact:{...contact,...c}}))]) {
  for (const intent of [sleep,delivery]) assert.ok(!['铺材','睡眠','清醒休息'].includes(activity({...safe,...intent,...invalid})))
}
assert.equal(activity({...safe,...sleep,contact:{...contact,inside:false}}),'调整站位')
assert.equal(activity({...safe,...delivery,contact:{...contact,inReach:false}}),'调整站位')
// 同一意图只改变一个事实。触地、能落脚、可睡及可施工不是同一个条件。
const workTrip={...delivery,site,home:null,repair:false,contact:{...contact,id:site.id,inside:false}}
const stopReasons=[
  ['等数据',{loaded:false}],['暂停自主行为',{ai:false}],['避险',{danger:true}],
  ['真实下落',{unsupported:true}],['解除归属',{alive:false}],['进场',{air:true}],
  ['归巢',{atNest:false}],['改道或暂栖',{blocked:true}]
]
const landingProblems=[
  ['复核落点',{hard:false}],['复核落点',{settled:false}],['复核落点',{id:'other'}],
  ['复核落点',{rev:6}],['改道或暂栖',{clear:false}],['改道或暂栖',{occupied:true}]
]
let transitions=0
for(const [intent,normal] of [[{},'清醒休息'],[sleep,'睡眠'],[delivery,'铺材'],[workTrip,'铺材']]){
  const s={...safe,...intent}
  const faults=[...stopReasons,
    ...landingProblems.map(([result,change])=>[result,{contact:{...s.contact,...change}}])]
  for(const [expected,patch] of faults){
    assert.equal(activity({...s,...patch}),expected,normal+' '+JSON.stringify(patch))
    if(patch.alive===false) {
      assert.equal(activity({...s,...patch,loaded:false,ai:false,unsupported:true}),'解除归属')
      continue
    }
    // 危险解除或缺页恢复的同时，旧巢也可能已换版，不能只沿用旧接触。
    const target=intent.site?'site':'home'
    const changed={...s,[target]:{...s[target],rev:s[target].rev+1}}
    assert.equal(activity(changed),'复核落点')
    assert.equal(activity({...changed,contact:{...s.contact,rev:changed[target].rev}}),normal)
    transitions++
  }
}
for(const patch of [{reserved:null},{reserved:'other'},{owner:'other'}])
  assert.equal(activity({...safe,...workTrip,site:{...site,...patch}}),'重选目标')
assert.equal(activity({...safe,...workTrip,site:{...site,loaded:false}}),'等数据')
assert.equal(activity({...safe,...delivery,home:null}),'先安置携料')
assert.equal(activity({...safe,...sleep,home:{...home,usable:false}}),'调整站位')
assert.equal(activity({...safe,...sleep,night:false}),'清醒休息')
assert.equal(activity({...safe,...sleep,site,home:{...home,usable:false}}),'高处暂栖')
assert.equal(activity({...safe,...delivery,carry:'spruce_log',home:{...home,material:'birch_log'}}),'先安置携料')
console.log('可恢复的进巢中断、旧落点拒绝与新接触复核',transitions,'组通过')
const flags=['alive','unsupported','ai','danger','loaded','blocked','night','air','atNest','guard','gap','tired','flock']
let cases=0
for (let i=0;i<2**flags.length;i++) {
  const bits=Object.fromEntries(flags.map((f,j)=>[f,!!(i & (1<<j))]))
  for (const params of [sleep,delivery,{...delivery,home:null,site,contact:{...contact,id:site.id}},{home:null}]) {
    const s={...safe,...params,...bits}
    const a=activity(s)
    if (!s.alive) assert.equal(a,'解除归属')
    else if (s.unsupported) assert.equal(a,'真实下落')
    else if (!s.ai) assert.equal(a,'暂停自主行为')
    else if (s.danger) assert.equal(a,'避险')
    else if (!s.loaded) assert.equal(a,'等数据')
    if (['铺材','睡眠','清醒休息','警戒'].includes(a)) assert.ok(s.atNest && !s.air && s.loaded && !s.danger && !s.blocked)
    if (a==='铺材') assert.ok(s.carry && !s.night && s.gap && (s.site || s.repair))
    if (a==='睡眠') assert.ok(s.home && !s.site && s.tired && s.night && !s.guard && !s.carry)
    if (a==='群旁选址' || a==='沿途选址') assert.ok(!s.home && !s.site && s.loaded && !s.night)
    cases++
  }
}
console.log('目标、落脚与中断约束',cases,'组通过')

// 示例可回收量与造型格数解耦。份额随格的稳定序号不随拆除顺序变化。
// 这里用千分之一份做定点记账，试算值只用于展示，不锁定正式平衡。
const unit=1000
const example={hay:8,spruce_log:5,birch_log:5}
function ledger(i,material,units,id='old') {
  const n=fitted[i].length
  const cumulative=k=>Math.floor(k*units*unit/n)
  const cost=fitted[i].map((_,k)=>cumulative(k+1)-cumulative(k))
  return {id,material,cost,rev:1,present:new Set(cost.keys()),input:units*unit,
    remainder:0,loss:0,ground:0,bag:0,carry:0,loose:0}
}
function balance(s) {
  const solid=[...s.present].reduce((v,k)=>v+s.cost[k],0)
  assert.equal(s.input,solid+s.loss+s.remainder+s.loose+s.carry+(s.ground+s.bag)*unit)
  assert.ok(s.remainder>=0 && s.remainder<unit)
}
function remove(s,indices,burn=false,id=s.id,rev=s.rev) {
  if(s.id!==id || s.rev!==rev) return 0
  let removed=0,parts=0
  for(const k of indices) if(s.present.delete(k)){parts+=s.cost[k];removed++}
  if(!removed) return 0
  if(burn) s.loss+=parts
  else {
    const total=s.remainder+parts
    s.ground+=Math.floor(total/unit)
    s.remainder=total%unit
  }
  if(!s.present.size){s.loss+=s.remainder;s.remainder=0}
  s.rev++
  balance(s)
  return removed
}
function deliver(s,k,id,rev,kind) {
  if(s.id!==id || s.rev!==rev || !s.present.size || s.present.has(k) ||
    kind!==s.material || !s.cost[k] || s.carry<s.cost[k]) return false
  s.present.add(k)
  s.carry-=s.cost[k]
  s.rev++
  balance(s)
  return true
}
function collect(s,free,reachable=true) {
  if(!reachable) return
  const amount=Math.min(s.ground,free)
  s.ground-=amount
  s.bag+=amount
  balance(s)
}
for (let i=0;i<fitted.length;i++) {
  for (const material of i<6?['hay']:['birch_log','spruce_log']) for (const q of [1,example[material],13]) {
    const s=ledger(i,material,q)
    const keys=[...s.present]
    const half=keys.slice(0,keys.length>>1)
    assert.equal(remove(s,[...half,...half]),half.length)
    assert.equal(remove(s,keys,false,'old',1),0)
    const after=structuredClone(s) // 失托后原格交给落木，原所属不再结算
    remove(after,keys.slice().reverse())
    assert.equal(after.ground,q)
    collect(after,0)
    collect(after,q,false)
    assert.equal(after.bag,0)
    collect(after,q-1)
    assert.equal(after.ground,1)
    collect(after,q)
    collect(after,q)
    assert.equal(after.bag,q)
    // 修回缺口再拆一次，只能增加本趟补入的实际份额。
    const repaired=structuredClone(s)
    for (const k of half) {
      repaired.input+=s.cost[k]
      repaired.carry+=s.cost[k]
      assert.ok(deliver(repaired,k,repaired.id,repaired.rev,material))
    }
    assert.ok(!deliver(repaired,half[0],repaired.id,repaired.rev,material))
    remove(repaired,keys)
    assert.equal(repaired.ground,Math.floor(repaired.input/unit))
    const gap=half[0]
    s.loose=s.cost[gap]
    s.input+=s.loose
    s.carry=s.loose-1
    s.loose=1
    const rev=s.rev
    assert.ok(!deliver(s,gap,s.id,rev,material))
    s.carry+=s.loose
    s.loose=0
    assert.ok(!deliver(s,gap,'new',rev,material))
    assert.ok(!deliver(s,gap,s.id,rev,material==='birch_log'?'spruce_log':'birch_log'))
    assert.ok(deliver(s,gap,s.id,rev,material))
    assert.ok(!deliver(s,gap,s.id,rev,material))
    remove(s,[gap],true)
    remove(s,keys)
    assert.equal(s.loss,s.cost[gap])
    assert.equal(s.ground,q)
    const burned=ledger(i,material,q)
    remove(burned,half,true)
    remove(burned,keys)
    assert.ok(burned.ground<q)
    assert.equal(burned.remainder,0)
  }
}
// 用普通 JSON 往返检查样例状态能否继续记账。未接入正式存档编解码器。
function reenter(s) {
  const data=JSON.parse(JSON.stringify({...s,present:[...s.present]}))
  data.present=new Set(data.present)
  assert.deepEqual(data,s)
  balance(data)
  return data
}
let crossings=0
for(const [i,plan] of variants.entries()) for(const kind of i<6?['hay']:['spruce_log','birch_log']){
  const s=ledger(i,kind,example[kind],plan.model)
  const ids=[...s.present]
  const gap=ids[0],cost=s.cost[gap]
  remove(s,[gap])
  assert.equal(s.remainder,cost)
  s.input+=cost
  s.loose=cost
  const taking=reenter(s)
  taking.carry=taking.loose
  taking.loose=0
  const arriving=reenter(taking)
  const rev=arriving.rev
  const lost=reenter(arriving)
  remove(lost,ids)
  const before=structuredClone(lost)
  assert.ok(!deliver(lost,gap,s.id,rev,kind))
  assert.deepEqual(lost,before,'失巢后的旧交付不得吞料')
  assert.equal(lost.carry,cost)
  assert.equal(lost.ground,example[kind])
  assert.ok(deliver(arriving,gap,s.id,rev,kind))
  const built=reenter(arriving)
  assert.ok(!deliver(built,gap,s.id,rev,kind))
  assert.deepEqual(built,arriving,'同一交付重放不得重复写入')
  assert.equal(remove(built,ids,false,s.id,rev),0)
  const current=built.rev
  const left=ids.filter(k=>k%2===0)
  assert.equal(remove(built,left,false,s.id,current),left.length)
  assert.equal(remove(built,ids,false,s.id,current),0)
  assert.equal(remove(built,ids),ids.length-left.length)
  const full=reenter(built)
  collect(full,0)
  assert.equal(full.bag,0)
  collect(full,1)
  const last=reenter(full)
  collect(last,Infinity)
  assert.equal(last.bag,example[kind])
  assert.equal(last.loss,cost)
  assert.equal(last.carry+last.loose+last.ground+last.remainder,0)
  assert.equal(last.present.size,0)
  crossings++
}
console.log('按实物拆取、重叠、失托、补料、焚毁、重复包与背包容量守恒通过，数据往返',crossings,'组')

// 读取现有工具、拾取和配方。鸟巢还没有正式命中数据，下面只比较两种试算范围。
const resources='../../../Assets/SharedCore/Content/GameResources/'
const hammer=read(resources+'Resources/Equipment/small_hammer_blueprint.asset')
const pickup=read(resources+'Resources/InteractionProfile.asset')
const param=(file,name)=>Number(file.match(new RegExp('^\\s*'+name+': ([.\\d]+)','m'))[1])
function recipe(name,output,input) {
  const body=read(resources+'Configurations/GamePrefabs/RecipeConfig/'+name+'.asset').replaceAll('\r\n','\n').split('output: '+output+'\n')[1]
  const [,produces,needs,cost]=body.match(/^\s*amount: (\d+)\s+inputs:\s*-\s*\{?item: (\w+),?\s+amount: (\d+)/)??[]
  assert.equal(needs,input)
  return [Number(cost),Number(produces)]
}
function conversion(n,[need,amount]) {
  return Math.floor(n/need)*amount
}
const hay=recipe('bind_hay','hay','wheat')
const coop=recipe('make_chicken_nest','chicken_nest','hay')
console.log('小麦→干草、干草→鸡窝',hay,coop)
for (const tree of ['spruce','birch']) {
  const log=recipe(tree==='spruce'?'make_plank':'BirchRecipes',tree+'_plank',tree+'_log')
  const stick=recipe('WorkshopRecipes',tree+'_stick',tree+'_plank')
  for (const row of [hay,coop,log,stick]) {
    assert.equal(conversion(row[0]-1,row),0)
    assert.equal(conversion(row[0],row),row[1])
    assert.equal(conversion(2*row[0],row),2*row[1])
  }
  console.log(tree,'原木→木板、木板→木棍',log,stick,'一至三座全额回收制棍',
    [1,2,3].map(n=>conversion(conversion(n*example[tree+'_log'],log),stick)))
}
function estimate(i,charged,units) {
  const tool=name=>param(hammer,name)
  const radius=tool(charged?'chargedGroundRadius':'groundRadius')*tool('groundRadiusScale')
  const scale=(charged?tool('chargedTimeScale'):1)/tool('actionSpeed')
  const wait=charged?tool('chargeSeconds'):0
  const strike=(tool('windupSeconds')+tool('strikeSeconds'))*scale
  const cycle=wait+strike+tool('recoverySeconds')*scale+tool('contactPauseSeconds')
  const material=i<6?'hay':'spruce_log'
  const s=ledger(i,material,units??example[material])
  const cells=fitted[i]
  const hits=[]
  for (const side of [1,-1]) {
    if(!s.present.size) break
    const order=[...s.present].sort((a,b)=>{
      const [x,y,z]=cells[a],[u,v,w]=cells[b]
      return side*(y-v) || Math.abs(x+.5)-Math.abs(u+.5) || w-z || x-u
    })
    const p=cells[order[0]]
    const selected=cells.flatMap((c,k)=>c.reduce((d,x,j)=>d+(x-p[j])**2,0)<=radius**2*100+1e-6?[k]:[])
    const added=remove(s,selected)
    const received=s.ground
    collect(s,Infinity)
    hits.push({added,overlap:selected.length-added,received,total:s.bag,
      time:received?Number((hits.length*cycle+wait+strike+param(pickup,'pickupFlightSeconds')).toFixed(4)):null})
  }
  return hits
}
for (const q of [3,example.spruce_log]) {
  const firstHits=variants.slice(6).map((_,j)=>estimate(j+6,false,q)[0].received)
  console.log('枝巢示例',q,'份，六种首击入包',firstHits)
}
console.log('试算条件：拾取半径',param(pickup,'pickupRadius'),'米。每列为新增格/重叠格/新增入包/累计入包/本击入包秒数')
for (const charged of [false,true]) {
  for (const [i,v] of variants.entries()) {
    const result=estimate(i,charged)
    console.log(v.model,charged?'蓄满':'点按',...result.map(h=>Object.values(h).join('/')))
  }
}
console.log('以上仅为离线方案推演，正式命中、移动、拾取与存档仍待实测。')

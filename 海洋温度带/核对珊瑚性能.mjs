// 在项目根目录启动本机工作终端，再运行 node "ArtSource/待接入/海洋温度带/核对珊瑚性能.mjs"。
// 仅在独立的无界面预览进程观察正常的页和 WebGL 提交，不写截图、事件或几何文件。
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {join} from 'node:path'
import {checkStorage} from '../../../Tools/Verification/VerificationStorage.mjs'

checkStorage(undefined,'memory')
const {chromium}=createRequire(join(process.env.APPDATA,'npm/node_modules/@playwright/cli/package.json'))('playwright')
const host='http://127.0.0.1:17836'
const browser=await chromium.launch({channel:'msedge',headless:true})
const failures=[]
try{
  const page=await browser.newPage({viewport:{width:1920,height:1080},acceptDownloads:false})
  page.setDefaultTimeout(120000)
  page.on('pageerror',error=>failures.push(error.message))
  // Hold the real camera and options of the last paint. Measurement has no
  // route into the game, no alternate mesh builder and no change to density.
  await page.route(host+'/terrain/relief.js*',async route=>{
    const response=await route.fetch()
    await route.fulfill({response,body:await response.text()+'\n'+`
      const render=VolumeRenderer.prototype.draw
      const check=window.reefCheck={move:eye=>{camera.eye=eye;schedule()}}
      VolumeRenderer.prototype.draw=function(view,opts){
        check.renderer=this
        check.view=view
        check.options=opts
        check.survey=survey
        return render.call(this,view,opts)
      }
    `})
  })
  async function ready(id,version){
    await page.waitForFunction(({id,version})=>{
      const error=document.getElementById('error')
      if(!error.hidden)throw Error(error.textContent)
      return document.querySelector('#coverage').dataset.ready==='true'&&
        document.querySelector('#world').dataset.shot===id&&
        (version===undefined||window.reefCheck.survey.serial===version)
    },{id,version})
  }

  async function measure(){
    const s=await page.evaluate(()=>{
      const {renderer:r,view,options,survey}=window.reefCheck
      const gl=r.gl,group=r.rooted
      const byVao=new Map(group.models.map((m,i)=>[m.vao,i]))
      const amounts=survey.stats,models=survey.rootModels
      let roots=0,segments=0,bytes=0,changedBytes=0,pages=0
      for(const item of r.batches.values()){
        if(item.roots){
          roots+=item.roots.length/4
          segments+=item.batch.segments
          bytes+=item.roots.byteLength
          if(item.added===r.revision)changedBytes+=item.roots.byteLength
          pages++
        }
        if(item.batch.kind!=='vegetation')continue
        const raw=new Uint16Array(item.batch.geometry)
        for(let k=7;k<raw.length;k+=8){
          const id=raw[k]>>>8
          if(id===20||id===21||id===26||id===28)throw Error('同一珊瑚仍以竖段提交')
        }
      }
      const species=[2,3,8,10].map(id=>amounts['species'+id]||0)
      if(species.reduce((n,i)=>n+i,0)!==roots)throw Error('勘察与绘制的根数不符')
      const bind=gl.bindVertexArray,submit=r.submit,draw=gl.drawElementsInstanced,upload=gl.bufferData
      const passes={main:[0,0,0],near:[0,0,0],far:[0,0,0]},writes=[0,0]
      let target,slot,frame=0
      gl.bindVertexArray=function(vao){slot=byVao.get(vao);return bind.call(this,vao)}
      gl.drawElementsInstanced=function(mode,n,type,start,instances){
        if(slot!==undefined){
          if(instances!==group.counts[slot]||n!==group.models[slot].count)throw Error('提交与可见分组不符')
          const end=group.ends[slot]
          for(let j=end-instances*4+3;j<end;j+=4)if((group.stream[j]>>2)!==slot)throw Error('款式串组')
          target[0]++
          target[1]+=instances
          target[2]+=instances*n/3
        }
        return draw.call(this,mode,n,type,start,instances)
      }
      gl.bufferData=function(...args){
        if(args[1]===group.stream)writes[frame]+=args[4]*2
        return upload.apply(this,args)
      }
      r.submit=function(shader,camera,...args){
        target=passes[shader!==this.shadow?'main':camera.extent===48?'near':'far']
        return submit.call(this,shader,camera,...args)
      }
      try{
        for(const t of r.cascades)t.revision=-1
        r.draw(view,options)
        gl.drawElementsInstanced=draw
        frame=1
        r.draw(view,options)
      }finally{
        r.submit=submit;gl.bindVertexArray=bind;gl.drawElementsInstanced=draw;gl.bufferData=upload
      }
      const modelBytes=models.reduce((n,data)=>n+data.byteLength,0)
      const indexBytes=Math.max(...group.models.map(m=>m.count))*2
      return {serial:survey.serial,roots,species,pages,segments,bytes,changedBytes,modelBytes,indexBytes,
        passes,writes,meshCount:group.models.length,gl:gl.getError()}
    })
    assert.equal(s.gl,0)
    assert.equal(s.meshCount,34)
    assert.equal(s.bytes,s.roots*8)
    assert.equal(s.writes[1],0,'静止时重传了珊瑚')
    assert(s.roots>0&&s.passes.main[1]>0)
    for(const [draws,instances,triangles] of Object.values(s.passes)){
      assert(draws<=s.meshCount&&instances<=s.roots)
      assert(triangles>0||!instances)
    }
    return s
  }

  async function cost(refresh){
    // Query the whole draw. Do not synchronously stall the GPU for a result.
    const samples=await page.evaluate(async refresh=>{
      const {renderer:r,view,options}=window.reefCheck
      const gl=r.gl,ext=gl.getExtension('EXT_disjoint_timer_query_webgl2')
      if(!ext)return null
      const gpu=[],cpu=[],until=performance.now()+30000
      gl.getParameter(ext.GPU_DISJOINT_EXT)
      for(let i=-3;i<24;i++){
        const camera={...view,eye:view.eye.slice()}
        const x=camera.eye[0]
        camera.eye[0]+=(1-Math.cos(Math.max(i,0)*.35))*.0625*Math.sign(Math.round(x/12)*12-x||1)
        if(refresh)for(const t of r.cascades)t.revision=-1
        const q=gl.createQuery()
        try{
          gl.beginQuery(ext.TIME_ELAPSED_EXT,q)
          const t=performance.now()
          r.draw(camera,options)
          const ms=performance.now()-t
          gl.endQuery(ext.TIME_ELAPSED_EXT)
          gl.flush()
          while(!gl.getQueryParameter(q,gl.QUERY_RESULT_AVAILABLE)){
            if(performance.now()>until||gl.isContextLost())throw Error('GPU 时间样本不可用')
            await new Promise(requestAnimationFrame)
          }
          if(gl.getParameter(ext.GPU_DISJOINT_EXT))throw Error('GPU 计时已失效')
          if(i<0)continue
          if(r.stats.shadowPasses!==(refresh?2:0))throw Error('光源重画次数与取样条件不符')
          gpu.push(gl.getQueryParameter(q,gl.QUERY_RESULT)/1e6)
          cpu.push(ms)
        }finally{gl.deleteQuery(q)}
      }
      r.draw(view,options)
      return {gpu,cpu}
    },refresh)
    if(!samples)return '设备不支持 GPU 计时'
    const pct=a=>{
      a.sort((p,q)=>p-q)
      return [a[12],a[22]].map(n=>+n.toFixed(3))
    }
    return {gpuMs:pct(samples.gpu),cpuMs:pct(samples.cpu)}
  }

  let first,last
  for(const id of ['garden','lagoon','deep','sky','garden']){
    if(!first)await page.goto(host+'/terrain/relief.html?site=ocean-belts&region=2&seed=42&shot=garden&sea=tropical')
    else await page.evaluate(id=>document.querySelector('#shots [data-shot="'+id+'"]').click(),id)
    await ready(id)
    last=await measure()
    first??=last
    console.log(JSON.stringify({id,...last,reuse:await cost(false),redraw:await cost(true)}))
  }
  assert.deepEqual(last.passes,first.passes)
  assert.deepEqual(last.species,first.species)
  const eye=await page.evaluate(()=>window.reefCheck.view.eye)
  let changed=0,uploads=0
  for(let i=1;i<=16;i++){
    await page.evaluate(p=>window.reefCheck.move(p),[eye[0]+8*Math.min(i,16-i),eye[1],eye[2]])
    await ready('garden',last.serial+1)
    last=await measure()
    changed+=last.changedBytes
    uploads+=last.writes[0]
  }
  assert.deepEqual(last.species,first.species)
  assert.deepEqual(last.passes,first.passes)
  assert(changed>0&&changed<16*first.bytes)
  assert.deepEqual(failures,[])
  console.log(JSON.stringify({meters:128,changes:16,changedBytes:changed,fullShadowAndMainBytes:uploads}))
}finally{
  await browser.close()
}

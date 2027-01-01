// Use the same cut and the exact exported buffers. No browser, HTTP server or Unity required.
const fs=require('node:fs'),zlib=require('node:zlib'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const dir=path.resolve(__dirname,'../../哥布林营地');
const env={};env.window=env;
const load=key=>fs.readFileSync(path.join(dir,key+'.js'),'utf8');
// Derive the site-only clip bank directly from the same assignments as playback.
// This mode runs before camp-motion.js exists, with only the real placement and grip marks.
if(process.argv.includes('--clips')){
  env.CAMP_MARKS=JSON.parse(fs.readFileSync(0,'utf8'));
  vm.runInNewContext(load('rehearsal')+'\nwindow.plan={story,scenes,scenarios}',env);
  const {story,scenes,scenarios}=env.plan,roles={};
  for(const [site,scene] of scenes.entries())for(const branch of scenarios){
    for(const step of story(site,branch).steps)step.actions.forEach((a,i)=>{
      (roles[scene.team[i]]??=new Set()).add(typeof a==='string'?a:a.key);
    });
  }
  process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(roles).map(([id,keys])=>[id,[...keys]]))));
  return;
}
vm.runInNewContext(load('visitor-data')+'\n'+load('passerby')+'\n'+load('camp-motion')+'\n'+load('rehearsal')+
  '\nwindow.audit={cut,scenes,scenarios}',env);
const {cut,scenes,scenarios}=env.audit;
const roster=new Map();
const bank={load(id){
  if(roster.has(id))return roster.get(id);
  const src=id==='Lumi'?env.LUMI_WALK:env.CAMP_MOVES[id];
  const pack=JSON.parse(zlib.gunzipSync(Buffer.from(src,'base64')));
  const full=id==='Lumi'?null:JSON.parse(fs.readFileSync(path.join(__dirname,id+'.poses.json'),'utf8'));
  const stride=pack.mesh.count*16;
  if(full)assert.deepEqual(full.mesh,pack.mesh);
  for(const [k,v] of Object.entries(pack.clips)){
    if(full)assert.equal(v.data,full.clips[k].data);
    const buf=Buffer.from(v.data,'base64');
    v.data=new Float32Array(buf.buffer,buf.byteOffset,buf.byteLength/4);
  }
  const actor={id,clips:pack.clips,pose(key,f,position,yaw){
    const c=pack.clips[key];
    assert.ok(f>=0&&f<c.frames&&Number.isInteger(f));
    return {position,yaw,bones:c.data.subarray(f*stride,(f+1)*stride)};
  }};
  roster.set(id,actor);
  return actor;
}};
async function review(){
  const report=[],played=new Map();
  for(let site=0;site<scenes.length;site++)for(const b of scenarios){
    const cutlist=await cut(bank,site,b);
    const marks=cutlist.cues;
    const whistles=marks.filter(c=>c.sound.endsWith('短哨.wav'));
    assert.equal(whistles.length,['withdraw','lost','fight'].includes(b)?1:0);
    assert.equal(cutlist.steps.filter(s=>s.tracks.some(t=>t.key==='Attack'||t.key==='HighShot')).length,b==='fight'?1:0);
    assert.ok(marks.every(c=>c.at>=0&&c.at<c.until&&c.until<=cutlist.total&&env.CAMP_FOLEY[c.sound]));
    const alert=cutlist.steps.find(s=>s.warning);
    if(alert){
      if(b==='fight')assert.equal(alert.duration,32);
      else assert.ok(alert.duration<32);
      assert.equal(whistles[0].at,alert.start+5);
    }
    const acts=cutlist.steps.flatMap(s=>s.tracks.map(t=>t.key));
    if(b==='blocked'){
      assert.equal(cutlist.steps.length,1);
      assert.ok(acts.every(k=>k==='Idle'||k==='Lookout'));
      assert.equal(marks.length,0);
    }
    if(b!=='fight')assert.ok(!acts.some(k=>['BarWay','PlantShield','RaiseShield'].includes(k)));
    if(b==='fight')assert.ok(cutlist.steps.at(-1).tracks.some(t=>['Attack','HighShot'].includes(t.key)));
    if(site===0&&b==='daily')assert.equal(cutlist.steps[1].tracks[0].key,'SlipIn');
    if(site===2&&b!=='blocked'){
      assert.equal(marks.filter(m=>m.label==='绳索收紧').length,1);
      assert.equal(marks.filter(m=>m.label==='松手').length,1);
      const rope=bank.load('Rootseer').clips.Tighten;
      assert.equal(rope.frames,env.CAMP_MARKS.pull.length);
      assert.deepEqual(marks.filter(m=>m.role==='萨满').map(m=>m.label).join(','),'捏住绳结,绳索收紧,架木受力,松手');
    }
    if(b==='noise')assert.equal(marks.filter(m=>m.label==='外来脚步').length,1);
    const runs=new Map(),poses=[];
    for(let i=0;i<cutlist.total;i++){
      const cast=cutlist.at(i);
      if(process.argv.includes('--contacts'))poses.push(cast.filter(p=>!p.retained).map(p=>[p.id,p.key,p.local,p.position,p.yaw,
        ...(p.id==='Lumi'?[Array.from(p.bones.slice(80))]:[])]));
      for(const p of cast){
        if(p.retained){
          assert.ok(site===1&&b==='fight'&&p.key==='HighShot'&&p.local===19);
          continue;
        }
        if(p.id==='Lumi')continue;
        if(!played.has(p.id))played.set(p.id,new Set());
        played.get(p.id).add(p.key);
        const key=JSON.stringify([p.id,p.key,p.position.map(v=>+v.toFixed(5)),+p.yaw.toFixed(6)]);
        if(!runs.has(key))runs.set(key,[]);
        runs.get(key).push(p.local);
      }
    }
    report.push({site:site+1,b,frames:cutlist.total,cues:marks.length,trunk:cutlist.trunk,
      warning:alert?[alert.start,alert.duration]:null,poses,
      runs:Array.from(runs.entries(),([id,fs])=>[...JSON.parse(id),Math.min(...fs),Math.max(...fs)])});
  }
  for(const id of Object.keys(env.CAMP_MOVES))
    assert.deepEqual([...played.get(id)].sort(),Object.keys(bank.load(id).clips).sort(),id+' · unplayed clips');
  process.stdout.write(JSON.stringify(report));
}
review().catch(e=>{console.error(e);process.exitCode=1;});

// Run the same projection and input state used by the local interactive preview.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const read=name=>readFileSync(new URL(name,import.meta.url),'utf8');
const {KIT,Loop,Bench}=runInNewContext(read('models.js')+'\n'+read('rope.js')+'\n;({KIT,Loop,Bench})',{});
const plan=JSON.parse(read('装配.json'));
const spec=JSON.parse(read('staged.json')).items[0];
const legacy=read('../../../Assets/SharedCore/Content/GameResources/Configurations/GamePrefabs/ItemConfig/MechanicalParts.asset');
const recipes=read('../../../Assets/SharedCore/Content/GameResources/Configurations/GamePrefabs/RecipeConfig/MechanicalRecipes.asset');
const old=new Set([...legacy.matchAll(/_id: (\w+)/g)].map(x=>x[1]));
assert.equal(old.size,24);
assert.deepEqual(plan.retire.items,[...old].filter(id=>/_(belt|rope)_drive$/.test(id)).sort());
assert.deepEqual(plan.retire.recipes,plan.retire.items.map(id=>'make_'+id));
for(const name of plan.retire.recipes)assert.ok(recipes.includes('_id: '+name));
for(const k of plan.retire.items)assert.ok(old.delete(k));
const expected=[...old,'spruce_rope_pulley','birch_rope_pulley'].sort();
assert.deepEqual(Object.keys(plan.models).sort(),expected);
assert.deepEqual(Object.keys(KIT.models).sort(),expected);
assert.deepEqual(JSON.parse(JSON.stringify(KIT.links)),plan.links);
assert.equal(spec.variants.length,44);
const files=new Set(spec.variants.map(v=>v.file));
function shape(view){
  const [a,b,c]=view.low;
  const occupied=new Set();
  for(const layer of view.layers){
    const data=Buffer.from(layer.data,'base64');
    assert.equal(data.length%7,0);
    for(let i=0;i<data.length;i+=7){
      const code=(data.readInt8(i)-a)*65536+(data.readInt8(i+1)-b)*256+data.readInt8(i+2)-c;
      assert.ok(!occupied.has(code),'overlap in '+layer.name);
      occupied.add(code);
    }
  }
  return occupied;
}
for(const k of expected){
  const rule=plan.models[k], model=KIT.models[k];
  assert.equal(rule.names['zh-CN'],model.title);
  assert.notEqual(rule.item.vxm,rule.placed.vxm);
  const held=shape(model.item),installed=shape(model.placed);
  assert.ok(held.size!==installed.size||[...held].some(p=>!installed.has(p)),k+' uses identical cell geometry');
  for(const state of ['item','placed']){
    const description=rule[state],view=model[state];
    assert.ok(files.delete(description.vox));
    assert.equal(description.mm,state==='item'?50:100);
    assert.equal(view.mm,description.mm);
    assert.deepEqual(Array.from(view.layers,l=>l.name),description.layers.map(l=>l.name));
    assert.ok(description.layers.every(l=>!/落脚|底座|支架|立柱|横脚/.test(l.name)));
    assert.equal(readFileSync(new URL(description.vxm,import.meta.url)).toString('ascii',0,4),'VXM1');
  }
  if(k.endsWith('water_wheel')){
    assert.equal(model.reference.size[0],16);
    assert.equal(model.placed.size[0],36);
    assert.equal(rule.placed.water.blades,12);
    assert.equal(Math.ceil(rule.placed.sweepRadiusCells),19);
  }
}
assert.equal(files.size,0);
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-8,a+' != '+b);
let samples=0;
for(const gap of Array.from({length:27},(_,i)=>14+i))for(let rise=-12;rise<=12;rise++){
  for(const wrap of ['open','crossed']){
    samples++;
    const t=new Loop(gap,rise,wrap),r=t.radius;
    const cross=wrap==='crossed';
    const d=Math.hypot(gap,rise);
    near(t.length,cross?2*Math.sqrt(d*d-4*r*r)+r*(2*Math.PI+4*Math.asin(2*r/d)):2*d+2*Math.PI*r);
    assert.ok(t.count<=120);
    const points=[0,t.line,t.half,t.half+t.line].map(s=>t.point(s));
    for(const [i,[x,y,z,heading]] of points.entries()){
      const sign=i===0||i===3?-1:1;
      const u=x-sign*gap/2,v=y-sign*rise/2;
      near(Math.hypot(u,v),r);near(z,0);
      near(u*Math.cos(heading)+v*Math.sin(heading),0);
      const winding=Math.sign(u*Math.sin(heading)-v*Math.cos(heading));
      assert.equal(winding,cross&&sign===1?1:-1);
    }
    const [x,y,z]=t.point(t.line/2);
    const [u,v,w]=t.point(t.half+t.line/2);
    if(cross){near(x,u);near(y,v);assert.ok(Math.abs(z-w)>1)}
    else{near(Math.hypot(x-u,y-v),2*r);near(z,w)}
  }
}
for(const first of [0,1])for(const wrap of ['open','crossed']){
  const b=new Bench(),other=1-first;
  b.take();assert.ok(!b.armed);
  b.end(0,'spruce');b.end(1,'birch');
  b.advance(1);near(b.phase[1],0);
  b.take();b.end(first);assert.ok(b.preview&&!b.connected);
  b.cancel();assert.ok(!b.preview&&!b.armed&&b.complete);
  b.take();b.end(first);b.setWrap(wrap);b.blocked=true;
  b.end(other);assert.ok(!b.connected&&b.preview);
  b.advance(.5);near(b.phase[1],0);
  b.blocked=false;b.end(other);assert.ok(b.connected);
  assert.throws(()=>b.setLayout(25,-4),/解绳/);
  b.advance(.8);near(b.phase[1],wrap==='crossed'?-.8:.8);
  b.advance(-.8);near(b.phase[1],0);
  b.untie();b.advance(.5);near(b.phase[1],0);assert.ok(b.complete);
  b.end(other);assert.equal(b.wood[first],first?'birch':'spruce');assert.equal(b.wood[other],null);
}
console.log('Verified 24 source IDs, 22 model pairs,',samples,'layouts and four assembly sequences.');

// 离线回放。只在待接入目录使用，正式输入换版后重新核实算例。
import assert from 'node:assert/strict';
import {readFileSync, readdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
import {createRequire} from 'node:module';
const r = createRequire(import.meta.url)('./rules.js');
const core = fileURLToPath(new URL('../../../Assets/SharedCore/', import.meta.url));
const home = join(core,'Content/GameResources');
const cfg = 'Configurations/', items = cfg+'GamePrefabs/ItemConfig/';
let reads=0, ticks=0;
function read(file) {
  reads++;
  return readFileSync(file,'utf8').replaceAll('\r','');
}
const asset = name => read(join(home,name+'.asset'));
const source = name => read(join(core,'Runtime',name+'.cs'));
const value = (doc, key) => {
  const match = doc.match(new RegExp('^ +'+key+': ([^\\n]+)$','m'));
  assert.ok(match,key);
  return match[1].trim();
};
const num = (doc, key) => Number(value(doc,key));
const approx = (a,b) => assert.ok(Math.abs(a-b)<1e-6, a+' != '+b);
const ids = new Map();
for (const name of readdirSync(join(home,items)).filter(name=>name.endsWith('.asset'))) {
  const doc = read(join(home,items,name));
  for (const row of doc.split(/^    - rid: \d+\n      type: /m)) {
    if (!/^\{class: (EdibleItemConfig|RoastedFoodConfig),/.test(row)) continue;
    const id = value(row,'_id');
    assert.ok(!ids.has(id),id);
    assert.equal(num(row,'stackLimit'),64);
    assert.equal(num(row,'use'),0);
    const input = id.startsWith('roasted_') ? value(row,'ingredient') : '';
    assert.doesNotMatch(row,/^\s*saturation:/m);
    assert.equal(num(row,'nutrition'),r.foods[id][1],id);
    ids.set(id,{input});
  }
}
assert.deepEqual([...ids.keys()].sort(),Object.keys(r.foods).sort());
assert.equal(ids.get('roasted_potato').input,'potato');
assert.equal(ids.get('roasted_pork').input,'raw_pork');
const profile = asset('Resources/Input/PlayerControlProfile');
assert.equal(r.actions.sprint.speed,num(profile,'sprintSpeed'));
assert.equal(r.actions.walk.speed,num(profile,'walkSpeed'));
const food = source('Simulation/PlayerNutrition');
assert.match(food,/Maximum=100/);
assert.match(food,/CanSprint\(int food\)=>food>=sprintMinimum/);
assert.match(source('Simulation/PlayerMovement/PlayerMotionStep'),/profile\.nutrition\.CanSprint/);
for (const [key,expected] of Object.entries({warning:20,sprintMinimum:15,walkSeconds:30,sprintSeconds:15,
  healthPerPoint:5,recoveryDelaySeconds:8,emptyGraceSeconds:60,emptyPulseSeconds:12})) assert.equal(num(profile,key),expected);
assert.match(source('Simulation/Hosting/AuthorityClock'),/Step=1f\/60f/);
const move = (s, seconds, mode='sprint', options) => {
  r.advance(s, mode, seconds, options);
  ticks+=seconds*r.fps;
  assert.ok(s.food>=0 && s.food<=r.maximum && s.used>=0 && s.used<r.cost);
  assert.ok(s.health>=0 && s.health<=s.limit);
};
const assertRun = (meters, seconds) => approx(meters, seconds*r.actions.sprint.speed);
assert.equal(r.maximum,100);
assert.equal(r.sprintMinimum,15);
assert.throws(()=>r.start(-1));
assert.throws(()=>r.start(101));
for (let i=0;i<=r.maximum;i++) {
  const s=r.start(i);
  assert.equal(r.canSprint(i),i>=15);
  assert.equal(r.sprintTime(i),Math.max(0,i-14)*15);
  move(s,1);
  approx(s.travel/r.fps,i>=15?7:4.5);
  approx(s.travelCost/r.cost,i>=15?1/15:i?1/30:0);
}
assert.equal(r.oldRoute(108).speed,7);
assert.equal(r.oldRoute(109).food,6);
assert.equal(r.oldRoute(109).speed,4.5);
assert.throws(()=>assertRun(r.oldRoute(180).meters,180),assert.AssertionError);
let s=r.start();
move(s,180);
assertRun(s.travel/r.fps,180);
assert.equal(s.food,88);
move(s,1110);
assert.equal(s.food,14);
assertRun(s.travel/r.fps,1290);
move(s,420);
assert.equal(s.food,0);
assert.equal(s.emptyTime,0);
approx(s.travel/r.fps,10920);
move(s,71);
assert.equal(s.health,100*r.hp);
move(s,1);
assert.equal(s.health,99*r.hp);
move(s,588);
assert.equal(s.health,50*r.hp);
approx(s.travel/r.fps,13890);
s=r.start(20);
move(s,75);
assert.equal(s.food,15);
assert.equal(r.sprintTime(s.food,s.used),15);
move(s,15);
assert.equal(s.food,14);
assertRun(s.travel/r.fps,90);
// 一次快进跨过门槛，后 30 秒的距离和消耗都按步行计算。
s=r.start(15);
move(s,45);
assert.equal(s.food,13);
approx(s.travel/r.fps,240);
assert.equal(s.travelCost,2*r.cost);
assert.throws(()=>assertRun(s.travel/r.fps,45),assert.AssertionError);
for (const start of [10,11]) {
  s=r.start(start);
  assert.equal(r.eat(s,'strawberry'),4);
  move(s,15);
  assert.equal(s.food,14);
  approx(s.travel/r.fps,start===11?105:67.5);
  assert.equal(s.used,start===11?0:r.cost/2);
}
s=r.start(14);
move(s,15);
r.eat(s,'strawberry');
assert.equal(s.food,18);
assert.equal(r.sprintTime(s.food,s.used),52.5);
move(s,1);
approx(s.travel/r.fps,74.5);
s=r.start(15);
r.hit(s,20);
move(s,13,'rest');
assert.equal(s.food,14);
move(s,1);
approx(s.travel/r.fps,4.5);
s=r.start(0,22);
move(s,900,'fire');
assert.equal(s.health,22*r.hp);
s=r.start(0,86,140);
move(s,500,'rest',{damage:false});
assert.equal(s.health,86*r.hp);
move(s,500,'rest');
assert.equal(s.health,70*r.hp);
s=r.start(1);
move(s,10);
const reloaded=JSON.parse(JSON.stringify(s));
move(s,70,'sprint',{frozen:true});
assert.deepEqual(s,reloaded);
move(s,20);
move(reloaded,20);
assert.deepEqual(s,reloaded);
assert.equal(s.food,0);
move(s,60);
assert.equal(r.eat(s,'strawberry'),r.foods.strawberry[1]);
assert.equal(s.emptyTime,0);
move(s,15);
assert.equal(s.food,4);
assert.equal(s.used,r.cost/2);
move(s,15);
assert.equal(s.food,r.foods.strawberry[1]-1);
s=r.start(30);
move(s,10);
move(s,10,'walk');
assert.equal(s.food,29);
move(s,1800,'rest');
assert.equal(s.food,29);
r.hit(s,20);
move(s,8,'rest');
assert.equal(s.health,80*r.hp);
move(s,20,'rest');
assert.equal(s.health,100*r.hp);
assert.equal(s.food,25);
s=r.start(30);
r.hit(s,20);
move(s,8,'fire');
assert.equal(s.health,84*r.hp);
move(s,11,'fire');
assert.equal(s.health,100*r.hp);
assert.equal(s.natural,10.5*r.hp);
assert.equal(s.healCost/r.cost,2.1);
s=r.start(30,99);
move(s,1,'fire',{equipment:0.5});
assert.equal(s.natural,0);
assert.equal(s.health,s.limit);
assert.equal(s.used,0);
s=r.start(1);
r.hit(s,30);
move(s,12,'rest');
assert.equal(s.food,1);
move(s,1,'rest');
assert.equal(s.food,0);
assert.equal(s.health,75*r.hp);
s=r.start(17);
move(s,7);
r.hit(s,100);
const before=structuredClone(s);
move(s,75);
assert.deepEqual(s,before);
assert.equal(r.eat(s,'potato'),0);
r.respawn(s);
assert.equal(s.food,before.food);
assert.equal(s.used,before.used);
assert.equal(s.health,s.limit);
for (const [id,[,gain]] of Object.entries(r.foods)) {
  assert.ok(Number.isInteger(gain) && gain>0 && gain<=r.maximum);
  for (const start of [0,14]) {
    const meal=r.start(start);
    r.eat(meal,id);
    assert.equal(r.sprintTime(meal.food),Math.max(0,start+gain-14)*15,id);
  }
  for (const gap of [0,gain-1,gain,gain+1]) {
    const x=r.start(r.maximum-gap);
    const expected = Math.min(gap,gain);
    const partial = gap>0 && gap<gain;
    const first = r.eat(x,id,r.holdMs-1);
    assert.equal(first,partial?0:expected,id);
    if (partial) {
      assert.equal(x.food,r.maximum-gap);
      assert.equal(x.eaten[id],undefined);
      assert.equal(r.eat(x,id,r.holdMs),expected);
    }
    assert.equal(r.eat(x,id,2*r.holdMs),0);
    assert.equal(x.food,r.maximum-gap+expected);
    assert.equal(!!x.eaten[id],gap>0);
  }
}
assert.throws(()=>r.portion(s,'raw_pork'));
s=r.start(30);
move(s,11);
const used=s.used;
r.hit(s,20);
assert.ok(r.eat(s,'potato')>0);
assert.equal(s.used,used);
assert.equal(s.health,80*r.hp);
move(s,8,'rest');
assert.equal(s.health,80*r.hp);
console.log('101 档，15 能跑、14 步行、跨线耗粮、进食续跑、旧版反例、18 种食物、计时、恢复、空腹下限及重生通过');
console.log('满格 3 分钟',r.oldRoute(180),'现版',r.actions.sprint.speed*180,'米');

const fire=source('Configuration/CampfireItemConfig');
const cooking=source('Simulation/CampfireCooking');
assert.match(fire,/RoastSeconds = 10/);
assert.match(cooking,/left&&right\?HearthAction.Full:HearthAction.Place/);
assert.match(cooking,/inventory.Take\(selected,1\)/);
assert.match(cooking,/if\(!inventory.Receive\(.+return HearthAction.NoRoom/);
assert.match(asset(cfg+'GamePrefabs/RecipeConfig/MakeCampfire'),/amount: 192, match: 3, tag: timber_log/);
const farming=asset(cfg+'Farming/FarmingProfile');
const day=num(asset(cfg+'GeneralSettings/VoxelEnvironmentProfile'),'dayDurationSeconds');
assert.equal(day,1800);
const farm=source('Farming/FarmingSystem');
assert.match(farm,/if \(hasYield\)/);
assert.match(farm,/extent==0 \? harvests\[index\] : giantHarvests\[index\]/);
assert.match(farm,/EmitReserved/);
assert.match(farm,/Inventory.Exchange/);
const potato=asset(cfg+'Farming/potato'), berries=asset(cfg+'Farming/strawberry');
const potatoYield=num(potato,'harvestAmount'), berryYield=num(berries,'harvestAmount');
assert.equal(num(potato,'seedReturn'),1);
assert.equal(num(potato,'giantSeedReturn'),12);
assert.equal(potatoYield,3);
assert.equal(berryYield,4);
assert.equal(num(berries,'giantHarvestAmount'),27);
const price=id=>r.foods[id][1];
const batch = n => ({n,seconds:Math.ceil(n/2)*10,food:n*price('roasted_potato')});
console.table([potatoYield,2*potatoYield,num(potato,'giantHarvestAmount')].map(batch));
const possible = (available,n,whole) => whole && available<n ? 0 : Math.min(available,n);
assert.equal(possible(3,berryYield,true),0);
assert.equal(possible(4,berryYield,true),4);
assert.equal(possible(64-62,potatoYield,false),2);
assert.equal(possible(64-61,potatoYield,false),3);
const wet=num(farming,'nightGrowth');
const maturity=num(potato,'growthDays')*day;
const dayRate=wet+(1-wet)/Math.PI;
console.log('两株每日理想供给',2*potatoYield*price('roasted_potato')*dayRate*day/maturity);
const dt=num(farming,'updateSeconds');
assert.equal(dt,0.5);
for (const fertilizer of [0,1,2]) {
  let growth=maturity*fertilizer*num(farming,'fertilizerProgress');
  let seconds=day*3/24;
  for (let i=0;i<7200 && growth<maturity;i++) {
    seconds+=dt;
    const dayHour=9/24+seconds/day;
    growth+=dt*(wet+(1-wet)*Math.max(0,Math.sin((dayHour-.25)*2*Math.PI)));
  }
  assert.ok(growth>=maturity);
  console.log('中午播种，施肥',fertilizer,'份，成熟距开局',seconds/60,'分钟');
}
const raw=asset('Resources/Equipment/unarmed_blueprint'),pickup=asset('Resources/InteractionProfile');
const first=num(raw,'windupSeconds')+num(raw,'strikeSeconds');
const next=first+num(raw,'recoverySeconds')+num(raw,'contactPauseSeconds');
const flight=num(pickup,'pickupDelay')+num(pickup,'pickupFlightSeconds');
console.log('单株与两株末次入包估算（秒）',first+flight,first+next+flight);
for (const animal of ['chicken','duck','pig','sheep']) {
  const raw=asset('Resources/Creatures/'+animal).split('  - item: ')[1];
  const meat=raw.split('\n')[0];
  const id=[...ids].find(([,item])=>item.input===meat)[0];
  const range=raw.split('  - item: ')[0];
  assert.equal(num(range,'chance'),10000);
  assert.equal(num(range,'perVoxel'),0);
  console.log(animal,id,[num(range,'minimum'),num(range,'maximum')].map(n=>n*price(id)));
}
const line=source('Simulation/AnglingCast');
assert.match(line,/\.49 \+ \.34 \* math.sin.+2\.7.+\.12 \* math.sin.+5\.1/);
const rod=source('Simulation/PlayerAngling');
assert.match(rod,/\+\+cast.Pulls < 3/);
assert.match(rod,/bag.Add\(next.reward,1\)/);
let last=0;
for(const t of [1.05,1.45,1.85]) {
  const tension=.49+.34*Math.sin(t*2.7)+.12*Math.sin(t*5.1);
  assert.ok(t-last>=.38 && tension<=.64);
  last=t;
}
console.log('离线复核结束', {reads,ticks,foods:ids.size});

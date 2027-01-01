'use strict';
(() => {
  const r = Rations;
  const $ = id => document.getElementById(id);
  const number = n => String(+n.toFixed(2));
  const duration = secs => [Math.floor(secs/60), secs%60].map(n=>String(n).padStart(2,'0')).join(':');
  const amount = v => number(v / r.hp);
  const eat = $('eat'), label = eat.querySelector('span'), choice = $('choice'), slider = $('foodStart');
  const field = document.querySelector('.field');
  field.style.setProperty('--sprint-min', (100 * r.sprintMinimum / r.maximum)+'%');
  const actionButtons = new Map(), foodButtons = new Map();
  const presets = document.querySelectorAll('[data-start]'), steps = document.querySelectorAll('[data-step]');
  let s, action, currentFood, press;
  const say = msg => { $('report').textContent = msg; };
  function afterEating(food) {
    if (!r.canSprint(food)) return '吃完还差 '+(r.sprintMinimum-food)+' 点才能疾跑';
    const time = duration(Math.ceil(r.sprintTime(food,s.used)));
    return (r.canSprint(s.food) ? '吃完后' : '吃完可恢复疾跑，')+'满血时可跑约 '+time;
  }
  function updateMeal() {
    const id = choice.value, p = r.portion(s, id);
    if (currentFood) foodButtons.get(currentFood).setAttribute('aria-pressed','false');
    currentFood = id;
    foodButtons.get(id).setAttribute('aria-pressed','true');
    eat.disabled = ['dead','gone','full'].includes(p.reason);
    $('gain').textContent = eat.disabled ? '0' : '+'+p.gain;
    $('after').textContent = s.food + (eat.disabled ? 0 : p.gain);
    const [detail, button] = {
      dead:['重生后才能进食','无法进食'],
      gone:['这一份已经吃完，换一种食物试试','已吃完'],
      full:['已经吃饱了，食物保留在手中','已经吃饱了'],
      hold:['整份能补 '+p.value+' 点，多出的 '+(p.value-p.gain)+' 点不会保留','按住 '+r.holdMs/1000+' 秒吃下'],
      ready:[afterEating(s.food+p.gain),'吃一份'+p.name]
    }[p.reason];
    $('portion').textContent = detail;
    label.textContent = button;
  }
  function render() {
    const dead = !s.health;
    const pace = r.motion(action,s.food), limited = !r.canSprint(s.food);
    $('initial').value = slider.value;
    for (const b of presets) b.setAttribute('aria-pressed', b.dataset.start === slider.value);
    for (const [key,b] of actionButtons) {
      b.setAttribute('aria-pressed', key === action);
      b.disabled = dead;
    }
    for (const b of steps) b.disabled = dead;
    $('damage').textContent = dead ? '重生' : '受伤 −20';
    $('pace').textContent = dead ? '已倒下' : pace.name;
    $('speed').textContent = dead ? '0' : pace.speed;
    $('meters').textContent = Math.round(s.travel / r.fps);
    $('time').textContent = duration(s.time / r.fps);
    $('points').textContent = s.food;
    $('hp').textContent = amount(s.health);
    $('life').style.width = (s.health*100/s.limit)+'%';
    $('food').style.width = (s.food*100/r.maximum)+'%';
    field.classList.toggle('low', s.food <= r.warning);
    field.classList.toggle('limited', limited);
    field.classList.toggle('empty', s.food === 0);
    $('condition').textContent = dead ? '已倒下' : s.food === 0 ? '空腹' : limited ? '不能疾跑' : s.food <= r.warning ? '饱食度低' : '正常';
    let effect;
    if (dead) effect = '重生时保留饱食度';
    else if (!s.food) effect = '恢复已暂停，'+(s.health*2<=s.limit ? '饥饿不会再扣生命' :
      '距下次失去 1 点生命还有 '+Math.ceil((r.grace+r.pulse-s.emptyTime)/r.fps)+' 秒');
    else if (s.health < s.limit) effect = (s.delay ? '再过 '+Math.ceil(s.delay/r.fps)+' 秒开始养伤' : '自然恢复中，回 5 点生命用 1 点饱食') +
        (action==='fire' ? '，篝火另回 0.5/秒' : '');
    else if (pace === r.actions.sprint) effect = '按当前消耗还能疾跑 '+duration(Math.ceil(r.sprintTime(s.food,s.used)));
    else effect = pace === r.actions.walk ? '每走 '+r.walkSeconds+' 秒消耗 1 点' : '满血静止，不消耗口粮';
    if (limited && !dead) effect = '再补 '+(r.sprintMinimum-s.food)+' 点可疾跑。'+effect;
    $('effect').textContent = effect;
    $('cost').textContent = '行进用粮 '+number(s.travelCost/r.cost)+'　养伤用粮 '+number(s.healCost/r.cost)+'　饥饿失血 '+amount(s.lost);
    updateMeal();
  }
  function reset(value) {
    cancel();
    slider.value = value;
    s = r.start(+value);
    action = 'sprint';
    choice.value = +value >= 80 ? 'roasted_potato' : 'strawberry';
    say(+value === 30 ? '旧版在这里降到步行，现版仍能疾跑' : '');
    render();
  }
  slider.oninput = () => reset(slider.value);
  for (const b of presets) b.onclick = () => reset(b.dataset.start);
  $('reset').onclick = () => reset(slider.value);
  for (const [key,a] of Object.entries(r.actions)) {
    const b = document.createElement('button');
    b.textContent = key === 'sprint' ? '按住疾跑' : a.name;
    b.onclick = () => { cancel(); action = key; say(''); render(); };
    actionButtons.set(key,b);
    $('actions').append(b);
  }
  for (const b of steps) b.onclick = () => {
    cancel();
    const old = s.food;
    r.advance(s, action, +b.dataset.step);
    const msg = old>0 && !s.food ? '吃点东西才能继续养伤' :
      r.canSprint(old) && !r.canSprint(s.food) && action==='sprint' ? '已转为步行，补够后会继续疾跑' :
      old>r.warning && s.food<=r.warning && r.canSprint(s.food) ? '饱食度低于 '+r.sprintMinimum+' 点时会转为步行' : '';
    say(msg);
    render();
  };
  $('damage').onclick = () => {
    cancel();
    if (s.health) r.hit(s,20); else r.respawn(s);
    say('');
    render();
  };
  function selectFood() { cancel(); say(''); updateMeal(); }
  choice.onchange = selectFood;
  function commit(ms) {
    const id = choice.value, before = s.food, gain = r.eat(s,id,ms);
    if (gain) {
      const resumed = !r.canSprint(before) && r.canSprint(s.food);
      say('吃下'+r.foods[id][0]+'，饱食度 +'+gain+(resumed ? (action==='sprint' ? '，已继续疾跑' : '，可以疾跑了') : ''));
      render();
    }
  }
  function cancel(early=false) {
    if (!press) return;
    clearTimeout(press.timer);
    press = null;
    eat.classList.remove('pressing');
    if (early) say('已松开，保留这一份');
  }
  function begin(pointer) {
    if (press || r.portion(s,choice.value).reason !== 'hold') return;
    say('');
    eat.classList.add('pressing');
    press = {pointer, timer:setTimeout(() => { cancel(); commit(r.holdMs); },r.holdMs)};
  }
  eat.style.setProperty('--hold',r.holdMs+'ms');
  eat.onpointerdown = e => {
    if (!e.isPrimary || e.button !== 0 || eat.disabled) return;
    begin(e.pointerId);
    if (press) eat.setPointerCapture(e.pointerId);
  };
  eat.onpointermove = e => {
    if (press?.pointer !== e.pointerId) return;
    const box = eat.getBoundingClientRect();
    if (e.clientX<box.left || e.clientX>box.right || e.clientY<box.top || e.clientY>box.bottom) cancel(true);
  };
  eat.onlostpointercapture = eat.onpointercancel = eat.onpointerup = e => {
    if (press?.pointer === e.pointerId) cancel(true);
  };
  eat.onkeydown = e => {
    if (e.key==='Escape') cancel(true);
    if ((e.key===' ' || e.key==='Enter') && !e.repeat) begin(e.key);
  };
  eat.onkeyup = e => { if (press?.pointer===e.key) cancel(true); };
  eat.onclick = () => { if (r.portion(s,choice.value).reason==='ready') commit(0); };
  eat.oncontextmenu = e => e.preventDefault();
  eat.onblur = () => cancel();
  window.addEventListener('blur',() => cancel());
  window.addEventListener('pagehide',() => cancel());
  document.addEventListener('visibilitychange',() => { if (document.hidden) cancel(); });

  const ids = Object.keys(r.foods);
  for (const id of ids) {
    const [name, value] = r.foods[id];
    choice.add(new Option(name+'　+'+value,id));
  }
  for (let i=0; i<ids.length; i+=9) {
    const table = document.createElement('table');
    const head = table.createTHead().insertRow();
    for (const text of ['一份','补充','空腹吃','14 点吃','步行']) {
      const th = document.createElement('th');
      th.scope = 'col'; th.textContent = text; head.append(th);
    }
    const body = table.createTBody();
    for (const id of ids.slice(i,i+9)) {
      const row = body.insertRow(), b = document.createElement('button');
      const [name, value] = r.foods[id];
      b.textContent = name;
      b.onclick = () => {
        choice.value = id;
        selectFood();
        choice.focus({preventScroll:true});
        $('mealTitle').scrollIntoView({block:'center',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches ? 'instant' : 'smooth'});
      };
      foodButtons.set(id,b);
      b.setAttribute('aria-pressed','false');
      row.insertCell().append(b);
      const emptyTime = r.sprintTime(value), atLimit = r.sprintTime(r.sprintMinimum-1+value);
      for (const val of ['+'+value,emptyTime ? duration(emptyTime) : '不能跑',duration(atLimit),duration(value*r.walkSeconds)])
        row.insertCell().textContent=val;
    }
    $('groups').append(table);
  }
  const fresh = r.start(), before = r.oldRoute(180);
  r.advance(fresh,'sprint',180);
  const meters = fresh.travel/r.fps;
  const sprintMeters = before.running;
  $('beforeSprint').style.width = (100*sprintMeters/meters)+'%';
  $('beforeWalk').style.width = (100*(before.meters-sprintMeters)/meters)+'%';
  $('afterSprint').style.width = '100%';
  $('beforeMeters').textContent = Math.round(before.meters)+' 米';
  $('afterMeters').textContent = meters+' 米';
  $('distance').textContent = '旧版跑到约 '+Math.round(sprintMeters)+' 米，饱食度降到 '+before.food+'/20，余下路程只能步行（斜纹）。现版全程疾跑，结束时还剩 '+fresh.food+'/100。未计起步、障碍或外力。';
  reset(slider.value);
})();

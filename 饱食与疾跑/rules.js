// 本机试算。食物单位为整点，时间为服务端模拟步。页面和 Node 检查共用同一份规则。
'use strict';
const Rations = (() => {
  const fps = 60, maximum = 100, warning = 20, sprintMinimum = 15, holdMs = 450;
  const safe = 8 * fps, pulse = 12 * fps, grace = 60 * fps;
  const walk = 4.5, sprint = 7, maxSeconds = 1800, walkSeconds = 30, sprintSeconds = 15;
  // 1 点 = 1800 个普通移动步 = 5 点实际自然治疗。生命用 1/3000 表示，兼容毫点和火边半点/秒。
  const hp = 3000, cost = 45000, step = cost / (walkSeconds * fps), perHealth = cost / (5 * hp);
  const foods = Object.freeze({
    strawberry:          ['草莓', 4],
    potato:              ['土豆', 6],
    carrot:              ['胡萝卜', 8],
    pumpkin:             ['南瓜', 12],
    cauliflower:         ['花椰菜', 12],
    watermelon:          ['西瓜', 16],
    roasted_mushroom:    ['烤蘑菇', 12],
    roasted_carrot:      ['烤胡萝卜', 16],
    roasted_potato:      ['烤土豆', 20],
    roasted_pumpkin:     ['烤南瓜', 28],
    roasted_cauliflower: ['烤花椰菜', 30],
    roasted_pond_carp:   ['烤鲤鱼', 24],
    roasted_river_trout: ['烤鳟鱼', 26],
    roasted_arctic_char: ['烤北极红点鲑', 28],
    roasted_poultry:     ['烤禽肉', 24],
    roasted_pork:        ['烤猪肉', 30],
    roasted_mutton:      ['烤羊肉', 32],
    charred_meat:        ['烧焦的肉', 2]
  });
  const actions = Object.freeze({
    sprint: {name:'疾跑', speed:sprint, work:walkSeconds/sprintSeconds},
    walk:   {name:'步行', speed:walk, work:1},
    rest:   {name:'站立', speed:0, work:0},
    fire:   {name:'篝火旁', speed:0, work:0, warmth:0.5}
  });
  const canSprint = food => food >= sprintMinimum;
  // 按住疾跑时保留输入，当前速度和扣粮都取本步实际动作。
  function motion(action, food) {
    return action === 'sprint' && !canSprint(food) ? actions.walk : actions[action];
  }
  function sprintTime(food, used = 0) {
    if (!canSprint(food)) return 0;
    const available = (food - sprintMinimum + 1) * cost - used;
    return Math.ceil(available / (actions.sprint.work * step)) / fps;
  }
  function start(food = maximum, health = 100, limit = 100) {
    if (!Number.isInteger(food) || food < 0 || food > maximum ||
        !(health > 0 && health <= limit)) throw Error('试算起点无效');
    return {
      food, limit:Math.round(limit * hp), health:Math.round(health * hp),
      used:0, time:0, travel:0, delay:0, healTime:0, emptyTime:0,
      natural:0, free:0, lost:0, eaten:{}, travelCost:0, healCost:0
    };
  }
  function spend(s, units) {
    s.used += units;
    if (s.used < cost) return;
    s.food--;
    s.used = s.food ? s.used - cost : 0;
    if (!s.food) s.healTime = 0;
  }
  function hit(s, amount) {
    if (!Number.isFinite(amount) || amount <= 0) throw Error('受伤量应为正数');
    s.health = Math.max(0, s.health - Math.round(amount * hp));
    s.delay = safe;
    s.healTime = 0;
  }
  function respawn(s) {
    if (s.health) throw Error('仅倒下后可重生');
    s.health = s.limit;
    s.emptyTime = s.delay = s.healTime = 0;
  }
  function advance(s, action, seconds, {frozen=false, damage=true, equipment=0}={}) {
    if (!Object.hasOwn(actions, action) || !Number.isInteger(seconds) ||
        seconds < 0 || seconds > maxSeconds || !Number.isFinite(equipment) || equipment < 0)
      throw Error('试算参数无效');
    if (frozen || !s.health) return;
    const freeStep = Math.round(((actions[action].warmth || 0) + equipment) * hp / fps);
    for (let t = 0, total = seconds * fps; t < total; t++) {
      const a = motion(action, s.food), weight = a.work * step;
      s.time++;
      s.travel += a.speed;
      const recovering = s.delay === 0;
      if (!recovering) s.delay--;
      if (!s.food) {
        if (!damage) s.emptyTime = 0;
        else if (++s.emptyTime >= grace + pulse) {
          s.emptyTime = grace;
          const loss = Math.min(hp, Math.max(0, s.health - Math.ceil(s.limit / 2)));
          s.health -= loss;
          s.lost += loss;
        }
        continue;
      }
      // 耗尽的这一刻尚未经过第一个空腹步。
      if (weight) {
        s.travelCost += Math.min(weight, cost - s.used + (s.food - 1) * cost);
        spend(s, weight);
        if (!s.food) continue;
      }
      const free = Math.min(s.limit - s.health, freeStep);
      s.free += free;
      s.health += free;
      if (s.health === s.limit) { s.healTime = 0; continue; }
      if (!recovering || ++s.healTime < fps) continue;
      s.healTime = 0;
      // 只用尚未花掉的口粮补缺。最后一笔向下取整到生命最小单位，余量不足时结清。
      const balance = s.food * cost - s.used;
      const heal = Math.min(hp, s.limit - s.health, Math.floor(balance / perHealth));
      s.natural += heal;
      s.health += heal;
      const debit = balance - heal * perHealth < perHealth ? balance : heal * perHealth;
      s.healCost += debit;
      spend(s, debit);
    }
  }
  function portion(s, id) {
    if (!Object.hasOwn(foods, id)) throw Error('不是可直接吃的食物');
    const [name, value] = foods[id];
    const gain = Math.min(value, maximum - s.food);
    const reason = !s.health ? 'dead' : s.eaten[id] ? 'gone' : !gain ? 'full' : gain < value ? 'hold' : 'ready';
    return {name, value, gain, reason};
  }
  function eat(s, id, duration = 0) {
    const p = portion(s, id);
    if (p.reason !== 'ready' && !(p.reason === 'hold' && duration >= holdMs)) return 0;
    s.food += p.gain;
    s.emptyTime = 0;
    s.eaten[id] = true;
    return p.gain;
  }
  // 旧版满血连续跑的理想分段距离，假定开局饱和度 5，按 0.1/米，每 4 点扣 1。
  function oldRoute(seconds) {
    const stride = 4 / 0.1, threshold = 6, initial = 20, hidden = 5;
    const stop = (initial - threshold + hidden) * stride;
    const running = Math.min(stop, seconds * sprint);
    const meters = running + (seconds - running / sprint) * walk;
    const spent = Math.floor(running / stride);
    return {meters, running, food:initial - Math.max(0, spent - hidden), speed:running >= stop ? walk : sprint};
  }
  return {fps, hp, cost, maximum, warning, sprintMinimum, holdMs, grace, pulse, foods, actions, maxSeconds, walkSeconds, sprintSeconds,
    canSprint, motion, sprintTime, start, advance, hit, respawn, portion, eat, oldRoute};
})();
if (typeof module !== 'undefined') module.exports = Rations;

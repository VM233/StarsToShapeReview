'use strict'
// 离线预览用零起算的 30 FPS 画面。每次进场保留扑翼，双脚落稳共用一次轻触声。
const NestSound = (() => {
  const files = {
    hay: ['NestHay1.wav', 'NestHay2.wav'],
    twig: ['NestTwig1.wav', 'NestTwig2.wav'],
    wing: Array.from({length:10}, (_,i) => '../../../Assets/GameResources/Resources/CombatAudio/Wingbeat'+i+'.wav')
  }
  const cues = {
    NestReturn: [{frame:7, wing:true, gain:.48}, {frame:25, gain:.18}]
  }
  function material(model) {
    if (model.endsWith('-Meadow')) return 'hay'
    if (model.endsWith('-Briar')) return 'twig'
    throw Error('未知巢材 '+model)
  }
  function create(button, message, model) {
    const lining = material(model)
    const bank = new Map(), previous = new Map()
    for (const kind of [lining,'wing']) {
      bank.set(kind, files[kind].map(file => {
        const a = new Audio()
        a.preload = 'auto'
        a.preservesPitch = false
        a.src = file
        a.load()
        return a
      }))
    }
    let action, last, voice, enabled = button.getAttribute('aria-pressed') === 'true'
    function quiet() {
      if (voice) voice.pause()
      voice = null
    }
    function start(name, frame) {
      quiet()
      action = name
      last = frame
      message.textContent = ''
    }
    function toggle() {
      enabled = !enabled
      button.setAttribute('aria-pressed',String(enabled))
      button.textContent = enabled ? '关闭声音' : '有声重看'
      if (!enabled) quiet()
      message.textContent = ''
      return enabled
    }
    function emit(kind, gain) {
      const list = bank.get(kind)
      const index = previous.has(kind)
        ? (previous.get(kind) + 1 + Math.floor(Math.random()*Math.min(list.length-1,3)))%list.length
        : Math.floor(Math.random()*list.length)
      const a = list[index]
      if (a.readyState < 3 || a.error) {
        message.textContent = a.error ? '短音读取失败，请检查素材路径。' : '短音尚未就绪，请重播。'
        return
      }
      previous.set(kind,index)
      quiet()
      voice = a
      if (a.currentTime) a.currentTime = 0
      a.volume = gain*(.94 + Math.random()*.12)
      a.playbackRate = .963 + Math.random()*.074
      a.play().catch(() => {
        if (voice === a) {
          enabled=false
          button.setAttribute('aria-pressed','false')
          button.textContent='有声重看'
          message.textContent = '请点「有声重看」开启声音。'
        }
      })
    }
    function present(frame) {
      if (frame <= last) return
      const from = last
      last = frame
      if (!enabled || document.hidden || action !== 'NestReturn') return
      for (const cue of cues[action]) {
        if (from < cue.frame && frame >= cue.frame && frame-cue.frame <= 1)
          emit(cue.wing ? 'wing' : lining, cue.gain)
      }
    }
    return {start, present, quiet, toggle}
  }
  return {files, cues, create}
})()

import { SceneInstrumentation, type Engine, type Scene } from '@babylonjs/core'

export function present(
  engine: Engine,
  scene: Scene,
  lite: boolean,
  held: () => boolean,
) {
  // Measure presented frames, not the browser's requestAnimationFrame rate.
  const debug = document.createElement('output')
  debug.style.cssText =
    'position:fixed;bottom:14vh;left:3vw;background:#051420cd;color:#adf4da;font:12px monospace;padding:8px;pointer-events:none'
  debug.hidden = !new URLSearchParams(location.search).has('stats')
  document.body.append(debug)
  let metrics: SceneInstrumentation | undefined
  function stats() {
    metrics?.dispose()
    metrics = debug.hidden ? undefined : new SceneInstrumentation(scene)
  }
  stats()
  window.addEventListener('keydown', (e) => {
    if (e.code === 'KeyP' && !e.repeat) {
      debug.hidden = !debug.hidden
      stats()
    }
  })
  let activity = performance.now(),
    last = 0,
    since = activity,
    frames = 0
  for (const ev of [
    'mousemove',
    'keydown',
    'keyup',
    'resize',
    'focus',
    'visibilitychange',
  ])
    window.addEventListener(ev, () => (activity = performance.now()))
  engine.runRenderLoop(() => {
    const now = performance.now()
    const hz = !held() && now - activity > 2500 ? 12 : lite ? 30 : 60
    if (document.hidden || now - last < 1000 / hz - 1) return
    last = now
    scene.render()
    frames++
    if (now - since >= 1000) {
      if (metrics) {
        const rate = ((1000 * frames) / (now - since)).toFixed(1)
        debug.value = [
          lite ? 'LITE' : 'FULL',
          engine.getRenderWidth() + '×' + engine.getRenderHeight(),
          rate + ' FPS',
          metrics.drawCallsCounter.current + ' DRAWS',
          'CAP ' + hz,
        ].join('  /  ')
      }
      frames = 0
      since = now
    }
  })
}

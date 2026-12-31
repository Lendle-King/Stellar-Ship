import type { FreeCamera, Scene } from '@babylonjs/core'

// Walkable footprint in Babylon X/Z. Rectangles include clearance for the body.
export function inside(x: number, z: number) {
  if (z < -2.86 || z > 3.39) return false
  if (x < -1.37 || x > 1.35) return false
  if (Math.abs(z) < 2.68 && x < -0.99) return false
  if (Math.abs(z) < 0.48 && x < -0.83) return false
  if (z > -2.59 && z < 1.52 && x > 1.12) return false
  return true
}

export function walk(
  canvas: HTMLCanvasElement,
  camera: FreeCamera,
  scene: Scene,
  toggle: () => void,
) {
  const keys = new Set<string>()
  let drag = false
  function reset() {
    camera.position.set(0, 1.59, 3.21)
    camera.rotation.set(-0.044, 0, 0)
  }
  reset()
  canvas.onpointerdown = (e) => {
    drag = true
    canvas.setPointerCapture(e.pointerId)
    if (
      e.pointerType === 'mouse' &&
      !document.pointerLockElement &&
      canvas.requestPointerLock
    )
      canvas.requestPointerLock()?.catch(() => {})
  }
  canvas.onlostpointercapture = canvas.onpointerup = () => {
    drag = false
  }
  document.onpointerlockchange = () => {
    document.body.classList.toggle('play', !!document.pointerLockElement)
    drag = false
    keys.clear()
  }
  document.onmousemove = (e) => {
    if (!drag && !document.pointerLockElement) return
    // Some browsers report the cursor recenter as a single large movement.
    if (Math.abs(e.movementX) > 450 || Math.abs(e.movementY) > 450) return
    camera.rotation.y -= e.movementX * 0.002
    camera.rotation.x = Math.min(
      1.49,
      Math.max(-1.49, camera.rotation.x - e.movementY * 0.002),
    )
  }
  window.onkeydown = (e) => {
    keys.add(e.code)
    if (e.repeat) return
    if (e.code === 'KeyR') reset()
    if (e.code === 'KeyL') toggle()
    if (e.code === 'KeyH') document.body.classList.toggle('hidden')
  }
  window.onkeyup = (e) => keys.delete(e.code)
  window.onblur = () => {
    keys.clear()
    drag = false
  }
  let previous = performance.now()
  scene.onBeforeRenderObservable.add(() => {
    const now = performance.now()
    const dt = Math.min(0.075, (now - previous) / 1000)
    previous = now
    const forward = +keys.has('KeyW') - +keys.has('KeyS')
    const right = +keys.has('KeyD') - +keys.has('KeyA')
    const speed =
      ((keys.has('ShiftLeft') || keys.has('ShiftRight') ? 2.65 : 1.37) * dt) /
      Math.max(1, Math.hypot(right, forward))
    const s = Math.sin(camera.rotation.y),
      c = Math.cos(camera.rotation.y)
    const p = camera.position
    const x = p.x + speed * (right * c - forward * s)
    const z = p.z - speed * (forward * c + right * s)
    if (inside(x, p.z)) p.x = x
    if (inside(p.x, z)) p.z = z
  })
  return () => keys.size > 0
}

import {
  DynamicTexture,
  MeshBuilder,
  Scene,
  StandardMaterial,
  Color3,
  Vector3,
} from '@babylonjs/core'

type Ctx = CanvasRenderingContext2D
function seeded(seed: number) {
  return () =>
    ((seed = (Math.imul(seed, 1664525) + 1013904223) | 0) >>> 0) / 4294967296
}
function texture(scene: Scene, name: string, w: number, h: number) {
  const tex = new DynamicTexture(name, { width: w, height: h }, scene, true)
  return { tex, c: tex.getContext() as unknown as Ctx }
}

// Seamless paint grain, brushed micro scratches and a woven surface.
export function surface(scene: Scene, fabric: boolean) {
  const { tex, c } = texture(scene, 'grain', 1024, 1024)
  const rng = seeded(82)
  const im = c.createImageData(1024, 1024)
  for (let y = 0; y < 1024; y++)
    for (let x = 0; x < 1024; x++) {
      const n = fabric
        ? 193 + 31 * Math.sin((x * Math.PI) / 2) * Math.cos((y * Math.PI) / 2)
        : 235
      const k = (x + y * 1024) * 4
      im.data[k] = im.data[k + 1] = im.data[k + 2] = n + rng() * 25 - 12
      im.data[k + 3] = 255
    }
  c.putImageData(im, 0, 0)
  if (!fabric)
    for (let j = 0; j < 2300; j++) {
      const x = rng() * 1024,
        y = rng() * 1024,
        l = rng() ** 6 * 101
      c.strokeStyle = rng() > 0.4 ? '#29160428' : '#ffffffb0'
      c.lineWidth = rng() * 0.8
      c.beginPath()
      c.moveTo(x, y)
      c.lineTo(x + l, y + l * (rng() - 0.5))
      c.stroke()
    }
  tex.wrapU = tex.wrapV = 1
  tex.anisotropicFilteringLevel = 8
  tex.update()
  const normal = texture(scene, 'grain-normal', 1024, 1024)
  const bump = normal.c.createImageData(1024, 1024)
  const pixels = c.getImageData(0, 0, 1024, 1024).data
  for (let y = 0; y < 1024; y++)
    for (let x = 0; x < 1024; x++) {
      const k = (x + y * 1024) * 4
      const strength = fabric ? 0.72 : 0.36
      bump.data[k] =
        128 + strength * (pixels[k] - pixels[4 * (y * 1024 + ((x + 1) % 1024))])
      bump.data[k + 1] =
        128 + strength * (pixels[k] - pixels[4 * (((y + 1) % 1024) * 1024 + x)])
      bump.data[k + 2] = 255
      bump.data[k + 3] = 255
    }
  normal.c.putImageData(bump, 0, 0)
  normal.tex.wrapU = normal.tex.wrapV = 1
  normal.tex.gammaSpace = false
  normal.tex.update()
  return { tex, bump: normal.tex }
}

function unlit(scene: Scene, tex: DynamicTexture, alpha = false) {
  const mat = new StandardMaterial(tex.name, scene)
  mat.disableLighting = true
  mat.emissiveColor = Color3.White()
  mat.diffuseTexture = tex
  mat.backFaceCulling = false
  if (alpha) {
    tex.hasAlpha = true
    mat.useAlphaFromDiffuseTexture = true
  }
  return mat
}

// A distant orbital backdrop, generated locally with layered value noise.
export function orbit(scene: Scene) {
  const w = 2048,
    h = 1024
  const { tex, c } = texture(scene, 'terminator', w, h)
  const rng = seeded(1961)
  c.fillStyle = '#030714'
  c.fillRect(0, 0, w, h)
  for (let i = 0; i < 6800; i++) {
    const x = rng() * w,
      y = rng() * h
    const size = rng() ** 8 * 2 + 0.36
    c.fillStyle = 'rgba(203,230,255,' + rng() + ')'
    c.fillRect(x, y, size, size)
  }
  const base = Float32Array.from({ length: 65536 }, rng)
  const at = (x: number, y: number) => base[(x & 255) + ((y & 255) << 8)]
  function noise(x: number, y: number) {
    const i = Math.floor(x),
      j = Math.floor(y)
    let a = x - i,
      b = y - j
    a *= a * (3 - 2 * a)
    b *= b * (3 - 2 * b)
    return (
      (1 - b) * ((1 - a) * at(i, j) + a * at(i + 1, j)) +
      b * ((1 - a) * at(i, j + 1) + a * at(i + 1, j + 1))
    )
  }
  const im = c.getImageData(0, 0, w, h)
  for (let y = 310; y < h; y++)
    for (let x = 0; x < w; x++) {
      const dx = x - 1340,
        dy = y - 1740
      const d = 1300 - Math.hypot(dx, dy)
      if (d < -115) continue
      const k = 4 * (y * w + x)
      const rim = Math.exp(-Math.abs(d) / 19),
        halo = Math.exp(-Math.abs(d) / 4)
      let r = 0,
        g = 0,
        b = 0
      if (d >= 0) {
        const u = dx / 75,
          v = Math.sqrt(d) * 0.64
        const warp = noise(u * 0.8, v * 0.7) * 2
        let f = 0
        for (let i = 1; i <= 64; i *= 2)
          f += (noise((u + warp) * i, (v + warp * 0.33) * i) - 0.5) / i ** 0.54
        const cloud = Math.min(1, Math.max(0, (f + 0.03) * 2.6))
        const sun =
          Math.min(1, Math.max(0.08, (x - 385) / 790)) * Math.exp(-d / 340)
        r = (22 + 216 * cloud) * sun
        g = (104 + 141 * cloud) * sun
        b = (187 + 65 * cloud) * sun
      }
      im.data[k] += r + rim * 50 + halo * 168
      im.data[k + 1] += g + rim * 145 + halo * 155
      im.data[k + 2] += b + rim * 255 + halo * 155
    }
  c.putImageData(im, 0, 0)
  tex.update()
  const sky = MeshBuilder.CreatePlane('orbit', { width: 48, height: 24 }, scene)
  sky.position.set(0, 1.32, -20)
  sky.rotation.y = Math.PI
  sky.material = unlit(scene, tex)
  scene.onBeforeRenderObservable.add(() => {
    const eye = scene.activeCamera!.position
    sky.position.x = eye.x * 0.93
    sky.position.y = eye.y * 0.94 - 0.24
    sky.position.z = eye.z - 20
  })
}

type Mark = [string, number[], number, number, string, string, string]
export async function signage(scene: Scene) {
  const data: Mark[] = await (await fetch('./labels.json')).json()
  const materials = new Map<string, StandardMaterial>()
  for (const [side, [x, y, z], width, height, label, bg, fg] of data) {
    const panel = MeshBuilder.CreatePlane(label, { width, height }, scene)
    panel.position = new Vector3(x, z, -y)
    panel.rotation.y = (
      {
        front: Math.PI,
        back: 0,
        left: -Math.PI / 2,
        right: Math.PI / 2,
        floor: Math.PI,
      } as Record<string, number>
    )[side]
    if (side === 'floor') panel.rotation.x = Math.PI / 2
    const key = label + fg
    if (!materials.has(key)) {
      const display = label.startsWith('@')
      const { tex, c } = texture(scene, label, 1024, display ? 512 : 192)
      if (display) {
        telemetry(c, label, 0)
        let tick = -1
        scene.onBeforeRenderObservable.add(() => {
          const t = Math.floor(performance.now() / 250)
          if (t !== tick) {
            telemetry(c, label, t)
            tex.update()
            tick = t
          }
        })
      } else {
        if (bg !== 'clear') {
          c.fillStyle = bg
          c.fillRect(0, 0, 1024, 192)
        }
        c.font = 'bold 149px monospace'
        c.textAlign = 'center'
        c.fillStyle = fg
        c.fillText(label, 512, 143, 980)
      }
      tex.update()
      tex.uScale = -1
      tex.uOffset = 1
      materials.set(key, unlit(scene, tex, !display))
    }
    panel.material = materials.get(key)!
  }
}

function telemetry(c: Ctx, mode: string, t: number) {
  const aqua = '#a1faff',
    orange = '#ff9956'
  c.fillStyle = '#061a23'
  c.fillRect(0, 0, 1024, 512)
  c.fillStyle = '#143441'
  for (let i = 0; i < 32; i++) c.fillRect(i * 32, 0, 1, 512)
  for (let j = 0; j < 16; j++) c.fillRect(0, j * 32, 1024, 1)
  c.fillStyle = aqua
  c.font = 'bold 36px monospace'
  c.fillText(
    mode === '@orbit' ? '07 / ORBITAL TRACK' : '04 / LIFE SUPPORT',
    34,
    60,
  )
  c.fillStyle = orange
  c.fillText('● ONLINE', 807, 60)
  c.strokeStyle = aqua
  c.lineWidth = 2
  for (let i = 1; i <= 4; i++) {
    c.beginPath()
    c.ellipse(256, 285, 52 * i, 39 * i, -0.41, 0, Math.PI * 2)
    c.stroke()
  }
  const a = t * 0.014
  c.fillRect(
    248 + 191 * Math.cos(a) + 62 * Math.sin(a),
    277 + 143 * Math.sin(a) - 83 * Math.cos(a),
    16,
    16,
  )
  ;['CABIN    101.3 kPa', 'OXYGEN    20.9 %', 'THERMAL   21.8 C'].forEach(
    (l, i) => {
      c.fillStyle = aqua
      c.fillText(l, 540, 158 + i * 108)
      c.fillStyle = '#275166'
      c.fillRect(540, 181 + i * 108, 413, 16)
      c.fillStyle = i === 2 ? orange : aqua
      c.fillRect(540, 181 + i * 108, 363 - 71 * i + Math.sin(a * 6 + i) * 8, 16)
    },
  )
}

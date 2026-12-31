import {
  DynamicTexture,
  MeshBuilder,
  Mesh,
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
// Static markings share one texture and one draw, including serial plates.
function plate(c: Ctx, label: string, fg: string, bg: string) {
  if (label.startsWith('#')) {
    const [title, subtitle] = label.slice(1).split('|')
    c.fillStyle = '#202a30'
    c.fillRect(6, 6, 500, 116)
    c.fillStyle = fg
    c.fillRect(14, 14, 484, 41)
    c.fillStyle = '#14171c'
    c.font = 'bold 34px monospace'
    c.fillText(title, 26, 45, 450)
    c.fillStyle = '#e6e6ce'
    c.font = 'bold 20px monospace'
    c.fillText(subtitle, 23, 82, 302)
    c.font = '18px monospace'
    c.fillText('07   /   KESTREL INDUSTRIES', 23, 107)
    const random = seeded(182)
    for (let i = 343; i < 492; i += 2 + Math.round(random() * 7))
      c.fillRect(i, 67, 1 + random() * 4, 40)
  } else {
    if (bg !== 'clear') {
      c.fillStyle = bg
      c.fillRect(0, 0, 512, 128)
    }
    c.font = 'bold 96px monospace'
    c.textAlign = 'center'
    c.fillStyle = fg
    c.fillText(label, 256, 99, 490)
  }
}
function contactShadows(scene: Scene) {
  const { tex, c } = texture(scene, 'Counter contact', 128, 128)
  const g = c.createRadialGradient(64, 64, 0, 64, 64, 64)
  g.addColorStop(0, 'rgba(0,0,0,.97)')
  g.addColorStop(0.42, 'rgba(0,0,0,.81)')
  g.addColorStop(0.64, 'rgba(0,0,0,.32)')
  g.addColorStop(1, 'rgba(0,0,0,0)')
  c.fillStyle = g
  c.fillRect(0, 0, 128, 128)
  tex.update()
  const mat = unlit(scene, tex, true)
  const geometry = [
    [0.387, 3.31, 0.938, 0.26, 0.26],
    [-0.46, 3.525, 0.938, 0.53, 0.53],
    [1.57, 0.41, 0.992, 0.269, 0.269],
    [1.816, 0.948, 0.992, 0.54, 0.54],
    [1.63, -0.73, 0.992, 0.48, 0.66],
    [1.55, 1.64, 1.1105, 0.24, 0.24],
    [1.91, -0.64, 0.992, 0.33, 1.14],
    [1.88, 1.64, 0.992, 0.93, 1.23],
  ]
  const patches = geometry.map(([x, y, z, width, height]) => {
    const p = MeshBuilder.CreatePlane('soft contact', { width, height }, scene)
    p.position.set(x, z, -y)
    p.rotation.x = Math.PI / 2
    p.material = mat
    return p
  })
  Mesh.MergeMeshes(patches, true)?.freezeWorldMatrix()
}

export async function signage(scene: Scene, lite: boolean) {
  contactShadows(scene)
  const data: Mark[] = await (await fetch('./labels.json')).json()
  for (const [i, y] of [-0.795, 0.08, 0.955, 1.83].entries()) {
    data.push([
      'right',
      [1.457, y + 0.238, 0.755],
      0.202,
      0.057,
      '#G-' + (i + 1) + '  /  LATCH|LOCK DURING TRANSIT',
      'clear',
      '#ffba53',
    ])
  }
  for (const s of [-1, 1]) {
    data.push([
      'front',
      [s * 2.17, 3.756, 0.778],
      0.287,
      0.092,
      '#CAUTION|PRESSURIZED SYSTEM',
      'clear',
      '#ffa744',
    ])
    data.push([
      'left',
      [-1.274, s * 1.18 + 0.6, 2.49],
      0.337,
      0.064,
      '#O₂ SUPPLY|KEEP INTAKE CLEAR',
      'clear',
      '#a1dbdf',
    ])
  }
  data.push([
    'right',
    [1.465, 1.65, 1.511],
    0.315,
    0.05,
    '#THERMAL  /  96 C|DISPENSER   B-07',
    'clear',
    '#ffd25f',
  ])
  const { tex, c } = texture(scene, 'stencils', 2048, 2048)
  const mat = unlit(scene, tex, true)
  const batch: Mesh[] = []
  const screens = new Map<string, StandardMaterial>()
  let index = 0
  for (const [side, [x, y, z], width, height, label, bg, fg] of data) {
    const p = MeshBuilder.CreatePlane(label, { width, height }, scene)
    p.position.set(x, z, -y)
    p.rotation.y = (
      {
        front: Math.PI,
        back: 0,
        left: -Math.PI / 2,
        right: Math.PI / 2,
        floor: Math.PI,
      } as Record<string, number>
    )[side]
    if (side === 'floor') p.rotation.x = Math.PI / 2
    if (!label.startsWith('@')) {
      const ox = (index % 4) * 512,
        oy = Math.floor(index / 4) * 128
      if (oy >= 2048) throw Error('Decal sheet full')
      c.save()
      c.translate(ox, oy)
      plate(c, label, fg, bg)
      c.restore()
      const uv = p.getVerticesData('uv')!
      for (let i = 0; i < uv.length; i += 2) {
        uv[i] = (ox + 512 * (1 - uv[i])) / 2048
        uv[i + 1] = 1 - (oy + 128 * (1 - uv[i + 1])) / 2048
      }
      p.setVerticesData('uv', uv)
      p.material = mat
      batch.push(p)
      index++
    } else {
      if (!screens.has(label)) {
        const scale = lite ? 0.5 : 1
        const display = texture(scene, label, 1024 * scale, 512 * scale)
        display.c.scale(scale, scale)
        display.tex.uScale = -1
        display.tex.uOffset = 1
        let tick = -1
        const draw = () => {
          const t = Math.floor(performance.now() / 250)
          if (t === tick) return
          telemetry(display.c, label, t)
          display.tex.update()
          tick = t
        }
        draw()
        scene.onBeforeRenderObservable.add(draw)
        screens.set(label, unlit(scene, display.tex))
      }
      p.material = screens.get(label)!
      p.freezeWorldMatrix()
    }
  }
  tex.update()
  Mesh.MergeMeshes(batch, true)?.freezeWorldMatrix()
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

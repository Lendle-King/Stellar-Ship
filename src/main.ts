import {
  SSAO2RenderingPipeline,
  Engine,
  Scene,
  FreeCamera,
  Vector3,
  HemisphericLight,
  PointLight,
  Color3,
  ImportMeshAsync,
  PBRMaterial,
  DefaultRenderingPipeline,
  ImageProcessingConfiguration,
} from '@babylonjs/core'
import '@babylonjs/loaders/glTF'
import { orbit, signage, surface } from './art'
import { walk } from './walk'

const canvas = document.querySelector('canvas')!
const status = document.querySelector<HTMLElement>('#status')!
const go = document.querySelector<HTMLElement>('#go')!
async function start() {
  const engine = new Engine(canvas, true, { stencil: true }, true)
  const lite = new URLSearchParams(location.search).has('lite')
  function resize() {
    engine.setHardwareScalingLevel(
      lite
        ? Math.max(1, innerWidth / 1366, innerHeight / 768)
        : Math.max(1 / devicePixelRatio, innerWidth / 2200, innerHeight / 1440),
    )
    engine.resize()
  }
  resize()
  window.addEventListener('resize', resize)
  const scene = new Scene(engine)
  scene.clearColor.set(0.01, 0.025, 0.065, 1)
  scene.useRightHandedSystem = true
  const camera = new FreeCamera('eye', new Vector3(0, 1.59, 3.21), scene)
  camera.minZ = 0.025
  camera.maxZ = 60
  camera.fov = 1.19
  const response = await fetch('./hab.bin')
  if (!response.ok || !response.body) throw Error('hab.bin missing')
  const glb = await new Response(
    response.body.pipeThrough(new DecompressionStream('gzip')),
  ).arrayBuffer()
  const { meshes } = await ImportMeshAsync(new Uint8Array(glb), scene, {
    pluginExtension: '.glb',
  })
  const paint = surface(scene, false),
    fabric = surface(scene, true)
  const lamps: PBRMaterial[] = []
  for (const mesh of meshes) {
    const m = mesh.material
    if (!(m instanceof PBRMaterial)) continue
    m.backFaceCulling = true
    m.twoSidedLighting = false
    m.maxSimultaneousLights = 6
    if (['lamp', 'ice', 'led', 'amber'].includes(m.name)) {
      m.emissiveColor = m.albedoColor.clone()
      m.emissiveIntensity = 2.2
      if (m.name === 'lamp') lamps.push(m)
    } else {
      const surfaceMap = ['linen', 'canvas'].includes(m.name) ? fabric : paint
      m.albedoTexture = surfaceMap.tex
      m.bumpTexture = surfaceMap.bump
    }
    mesh.freezeWorldMatrix()
  }
  orbit(scene)
  await signage(scene)
  const ambient = new HemisphericLight(
    'bounce',
    new Vector3(0.22, 1, 0.14),
    scene,
  )
  ambient.diffuse = new Color3(0.83, 0.91, 1)
  ambient.groundColor = new Color3(0.65, 0.68, 0.76)
  ambient.intensity = 0.61
  function point(p: number[], rgb: number[], power: number) {
    const l = new PointLight('practical', Vector3.FromArray(p), scene)
    l.diffuse = Color3.FromArray(rgb)
    l.specular = l.diffuse
    l.intensity = power
    l.range = 6
    l.radius = 0.29
    return l
  }
  const cabin = [-2.38, 0, 2.4].map((z) =>
    point([0, 2.54, z], [1, 0.84, 0.66], 4.2),
  )
  point([0.1, 1.66, -3.03], [0.27, 0.64, 1], 3.1)
  point([1.64, 1.77, -0.32], [1, 0.76, 0.49], 1.1)
  if (!lite && SSAO2RenderingPipeline.IsSupported) {
    const ao = new SSAO2RenderingPipeline(
      'contact',
      scene,
      { ssaoRatio: 0.6, blurRatio: 1 },
      [camera],
    )
    ao.radius = 0.26
    ao.totalStrength = 1.25
    ao.samples = 12
    ao.expensiveBlur = false
  }
  const fx = new DefaultRenderingPipeline('lens', true, scene, [camera])
  fx.bloomEnabled = !lite
  fx.bloomWeight = 0.21
  fx.bloomThreshold = 0.92
  fx.bloomKernel = 48
  fx.fxaaEnabled = true
  const image = scene.imageProcessingConfiguration
  image.toneMappingEnabled = true
  image.toneMappingType = ImageProcessingConfiguration.TONEMAPPING_ACES
  image.exposure = 1.15
  image.vignetteEnabled = true
  image.vignetteWeight = 1.14
  let night = false
  walk(canvas, camera, scene, () => {
    night = !night
    for (const l of cabin) l.intensity = night ? 0.22 : 4.2
    ambient.intensity = night ? 0.16 : 0.61
    for (const m of lamps) m.emissiveIntensity = night ? 0.11 : 2.2
    status.textContent = night ? 'NIGHT SHIFT' : 'DAY SHIFT'
  })
  scene.onAfterRenderObservable.addOnce(() => {
    status.textContent = 'DAY SHIFT'
    go.textContent = '点击进入漫游  ↗'
  })
  engine.runRenderLoop(() => scene.render())
}
start().catch((error) => {
  console.error(error)
  go.textContent = '加载失败，请检查 WebGL 和资源文件'
  status.textContent = 'OFFLINE'
})

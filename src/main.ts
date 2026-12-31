import {
  Engine,
  Scene,
  FreeCamera,
  Vector3,
  HemisphericLight,
  PointLight,
  Color3,
  ImportMeshAsync,
  DefaultRenderingPipeline,
  ImageProcessingConfiguration,
} from '@babylonjs/core'
import '@babylonjs/loaders/glTF'
import { orbit, signage } from './art'
import { fitOut } from './lighting'
import { present } from './performance'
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
        : Math.max(1 / devicePixelRatio, innerWidth / 1920, innerHeight / 1080),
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
  const response = await fetch(lite ? './lite.bin' : './hab.bin')
  if (!response.ok || !response.body) throw Error('GLB missing')
  const glb = await new Response(
    response.body.pipeThrough(new DecompressionStream('gzip')),
  ).arrayBuffer()
  const { meshes } = await ImportMeshAsync(new Uint8Array(glb), scene, {
    pluginExtension: '.glb',
  })
  const shift = await fitOut(scene, meshes, lite)
  orbit(scene)
  await signage(scene, lite)
  const ambient = new HemisphericLight(
    'bounce',
    new Vector3(0.22, 1, 0.14),
    scene,
  )
  ambient.diffuse = new Color3(0.83, 0.91, 1)
  ambient.groundColor = new Color3(0.65, 0.68, 0.76)
  ambient.intensity = 0.38
  function point(p: number[], rgb: number[], power: number) {
    const l = new PointLight('practical', Vector3.FromArray(p), scene)
    l.diffuse = Color3.FromArray(rgb)
    l.specular = l.diffuse
    l.intensity = power
    l.range = 6
    l.radius = 0.29
    return l
  }
  const cabin = point([0, 2.61, 0.54], [1, 0.8, 0.62], 3.65)
  point([0.1, 1.8, -3.1], [0.23, 0.57, 1], 1.9)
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
  const held = walk(canvas, camera, scene, () => {
    night = !night
    shift(night)
    cabin.intensity = night ? 0.22 : 3.65
    ambient.intensity = night ? 0.105 : 0.38
    status.textContent = night ? 'NIGHT SHIFT' : 'DAY SHIFT'
  })
  scene.onAfterRenderObservable.addOnce(() => {
    status.textContent = 'DAY SHIFT'
    go.textContent = '点击进入漫游  ↗'
  })
  await scene.whenReadyAsync()
  present(engine, scene, lite, held)
}
start().catch((error) => {
  console.error(error)
  go.textContent = '加载失败，请检查 WebGL 和资源文件'
  status.textContent = 'OFFLINE'
})

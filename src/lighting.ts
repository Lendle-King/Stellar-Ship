import {
  AbstractMesh,
  Color3,
  CubeTexture,
  PBRMaterial,
  Scene,
  Texture,
  Vector3,
} from '@babylonjs/core'

function map(scene: Scene, file: string, gamma: boolean, repeat = 1) {
  const tex = new Texture(
    './' + file,
    scene,
    false,
    false,
    Texture.TRILINEAR_SAMPLINGMODE,
  )
  tex.gammaSpace = gamma
  tex.uScale = tex.vScale = repeat
  tex.anisotropicFilteringLevel = 4
  return tex
}

export async function fitOut(
  scene: Scene,
  meshes: AbstractMesh[],
  lite: boolean,
) {
  const positions: Record<string, number> = await (
    await fetch('./probes.json')
  ).json()
  const probes = new Map<string, CubeTexture>()
  const sheets = new Map<string, Texture[]>()
  const lit: PBRMaterial[] = [],
    lamps: PBRMaterial[] = []
  const bounce = map(scene, 'bounce.png', true)
  bounce.coordinatesIndex = 1
  bounce.wrapU = bounce.wrapV = Texture.CLAMP_ADDRESSMODE
  for (const mesh of meshes) {
    if (!(mesh.material instanceof PBRMaterial)) continue
    const zone = lite ? 'mid' : mesh.name.split('_').at(-1)!
    if (!(zone in positions)) throw Error('Unknown probe ' + zone)
    const name = mesh.material.name
    const m = mesh.material.clone(mesh.name)
    mesh.material = m
    mesh.freezeWorldMatrix()
    mesh.isPickable = false
    m.backFaceCulling = true
    m.twoSidedLighting = false
    m.maxSimultaneousLights = 3
    if (['lamp', 'ice', 'led', 'amber'].includes(name)) {
      m.emissiveColor = m.albedoColor.clone()
      m.emissiveIntensity = 2.2
      if (name === 'lamp') lamps.push(m)
      continue
    }
    if (!probes.has(zone)) {
      const probe = CubeTexture.CreateFromPrefilteredData(
        './' + zone + '.env',
        scene,
      )
      probe.boundingBoxPosition = new Vector3(0, 1.56, -positions[zone])
      // Center the box on the actual capture point, and keep all assigned meshes inside.
      probe.boundingBoxSize = new Vector3(
        5.2,
        3.32,
        lite || zone === 'mid' ? 8.25 : 4.15,
      )
      probes.set(zone, probe)
    }
    m.reflectionTexture = probes.get(zone)!
    m.lightmapTexture = bounce
    m.useLightmapAsShadowmap = false
    const kind = ['linen', 'canvas'].includes(name)
      ? 'fabric'
      : name === 'deck'
        ? 'tread'
        : ['brass', 'nickel', 'alloy', 'slate'].includes(name)
          ? 'brush'
          : 'enamel'
    if (!sheets.has(kind)) {
      const scale = kind === 'fabric' ? 2.5 : kind === 'brush' ? 1.6 : 1
      sheets.set(kind, [
        map(scene, kind + '-base.png', true, scale),
        map(scene, kind + '-orm.png', false, scale),
        ...(!lite ? [map(scene, kind + '-normal.png', false, scale)] : []),
      ])
    }
    const [base, orm, normal] = sheets.get(kind)!
    m.albedoTexture = base
    m.metallicTexture = orm
    m.useRoughnessFromMetallicTextureAlpha = false
    m.useRoughnessFromMetallicTextureGreen = true
    m.useMetallnessFromMetallicTextureBlue = true
    m.useAmbientOcclusionFromMetallicTextureRed = true
    if (normal) m.bumpTexture = normal
    if (name === 'nickel') m.metallic = 0.91
    if (name === 'shell')
      m.albedoColor = Color3.FromHexString('#e8e0cf').toLinearSpace()
    lit.push(m)
  }
  function shift(night: boolean) {
    bounce.level = night ? 0.21 : 1.62
    for (const m of lit) m.environmentIntensity = night ? 0.24 : 1.08
    for (const m of lamps) m.emissiveIntensity = night ? 0.07 : 2.45
  }
  shift(false)
  return shift
}

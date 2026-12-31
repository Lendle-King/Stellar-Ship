import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import assert from 'node:assert/strict'
import { inside } from '../src/walk.ts'

const glb = gunzipSync(readFileSync('public/hab.bin'))
assert.equal(glb.toString('ascii', 0, 4), 'glTF')
assert.equal(glb.readUInt32LE(4), 2)
assert.equal(glb.readUInt32LE(8), glb.length)
const info = JSON.parse(glb.toString('utf8', 20, 20 + glb.readUInt32LE(12)))
let triangles = 0
for (const mesh of info.meshes) {
  for (const part of mesh.primitives) {
    for (const attr of ['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0']) {
      assert.ok(
        info.accessors[part.attributes[attr]],
        mesh.name + ' missing ' + attr,
      )
    }
    triangles += info.accessors[part.indices].count / 3
  }
}
assert.ok(triangles > 0)
const labels = JSON.parse(readFileSync('public/labels.json', 'utf8'))
assert.ok(labels.some((mark) => mark[4] === '@orbit'))
for (let i = -28; i <= 33; i++) assert.ok(inside(0, i / 10))
for (const [x, z] of [
  [0, 3.6],
  [0, -3.1],
  [-1, 0],
  [-1.2, 1.2],
  [1.3, -1],
  [1.5, 3],
])
  assert.ok(!inside(x, z))
console.log({ triangles, batches: info.meshes.length, labels: labels.length })

// Each zone must have its own prefiltered, complete RGBD cube.
const probes = JSON.parse(readFileSync('public/probes.json', 'utf8'))
assert.deepEqual(Object.keys(probes).sort(), ['aft', 'bow', 'mid'])
for (const zone of Object.keys(probes)) {
  const bytes = readFileSync('public/' + zone + '.env')
  assert.equal(bytes.subarray(0, 8).toString('hex'), '86168796f6d69636')
  const end = bytes.indexOf(0, 8)
  const manifest = JSON.parse(bytes.toString('ascii', 8, end))
  assert.equal(manifest.version, 2)
  const { width, specular } = manifest
  assert.equal(specular.mipmaps.length, 6 * (Math.log2(width) + 1))
  for (const [i, { position, length }] of specular.mipmaps.entries()) {
    const start = end + 1 + position
    assert.ok(start + length <= bytes.length)
    const size = width >> Math.floor(i / 6)
    verifyPng(bytes.subarray(start, start + length), size)
    assert.equal(bytes[start + 25], 6, 'RGBD requires alpha')
  }
}
function verifyPng(bytes, size) {
  assert.equal(bytes.subarray(0, 8).toString('hex'), '89504e470d0a1a0a')
  assert.equal(bytes.readUInt32BE(16), size)
  assert.equal(bytes.readUInt32BE(20), size)
  assert.equal(
    bytes.toString('ascii', bytes.length - 8, bytes.length - 4),
    'IEND',
  )
}
for (const key of ['brush', 'fabric', 'tread', 'enamel']) {
  for (const channel of ['base', 'normal', 'orm'])
    verifyPng(readFileSync('public/' + key + '-' + channel + '.png'), 512)
}
const bounce = readFileSync('public/bounce.png')
const side = bounce.readUInt32BE(16)
assert.ok(side >= 1024)
verifyPng(bounce, side)
const start = 28 + glb.readUInt32LE(12)
let mapped = 0
for (const mesh of info.meshes) {
  assert.ok(mesh.name.split('_').at(-1) in probes)
  for (const part of mesh.primitives) {
    const uv = info.accessors[part.attributes.TEXCOORD_1]
    assert.ok(uv && uv.type === 'VEC2' && uv.componentType === 5126)
    const view = info.bufferViews[uv.bufferView]
    for (let k = 0; k < uv.count; k++) {
      const offset =
        start +
        (view.byteOffset || 0) +
        (uv.byteOffset || 0) +
        k * (view.byteStride || 8)
      const u = glb.readFloatLE(offset),
        v = glb.readFloatLE(offset + 4)
      assert.ok(u >= 0 && u <= 1 && v >= 0 && v <= 1)
      if (u > 0) mapped++
    }
  }
}
assert.ok(mapped > 10000)
console.log({ mapped, atlas: side, probes: Object.keys(probes) })
const compact = gunzipSync(readFileSync('public/lite.bin'))
assert.equal(compact.toString('ascii', 0, 4), 'glTF')
assert.equal(compact.length, compact.readUInt32LE(8))
const mobile = JSON.parse(
  compact.toString('utf8', 20, 20 + compact.readUInt32LE(12)),
)
const dataStart = 28 + compact.readUInt32LE(12)
assert.equal(mobile.meshes.length, info.meshes.length)
let liteTriangles = 0
for (const m of mobile.meshes) {
  for (const p of m.primitives) {
    const indices = mobile.accessors[p.indices]
    const count = mobile.accessors[p.attributes.POSITION].count
    assert.equal(mobile.accessors[p.attributes.TEXCOORD_1].count, count)
    assert.equal(indices.count % 3, 0)
    const offset = dataStart + mobile.bufferViews[indices.bufferView].byteOffset
    const type = indices.componentType === 5123 ? Uint16Array : Uint32Array
    for (const id of new type(
      compact.buffer,
      compact.byteOffset + offset,
      indices.count,
    ))
      assert.ok(id < count)
    liteTriangles += indices.count / 3
  }
}
assert.ok(liteTriangles > 0 && liteTriangles < triangles)
console.log({ liteTriangles })

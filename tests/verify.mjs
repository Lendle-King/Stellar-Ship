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

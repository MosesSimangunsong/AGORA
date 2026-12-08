// Run at AGORA root with Node 24 or Node 22 supporting --experimental-strip-types.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const { NavGrid } = await import(pathToFileURL(resolve('frontend/src/lib/navigation.ts')).href)
const data = JSON.parse(readFileSync(process.argv[2], 'utf8'))
const grid = new NavGrid(data)
assert.equal(data.spawns.length, 50)
const positions = []
for (const { position: [x, y, z], zone } of data.spawns) {
  assert.equal(y, 0)
  assert(!grid.isBlocked(x, z), 'Blocked spawn')
  for (const [u, v] of positions) {
    assert(Math.hypot(x-u, z-v) >= data.clearance.spawnSpacing-1e-6, 'Spawn overlap')
  }
  positions.push([x, z])
  assert(grid.segmentClear(x, z, ...data.zones[zone].center), 'Spawn isolated')
}
let routes = 0
const zones = Object.values(data.zones)
assert.equal(zones.length, 5)
for (const a of zones) {
  for (const b of zones) {
    if (a === b) continue
    const path = grid.findPath(...a.center, ...b.center)
    let prev = a.center
    for (const next of path) {
      assert(grid.segmentClear(...prev, ...next), 'Blocked route')
      prev = next
    }
    assert.deepEqual(prev, b.center, 'Unreachable zone')
    routes++
  }
}
console.log(JSON.stringify({freeSpawns: positions.length, directedRoutes: routes}))

import load from './occt.mjs'

export type Cad = Awaited<ReturnType<typeof load>>

export async function start() {
  const cad = await load({ print: () => {}, printErr: () => {} })
  cad.initResources()
  return cad
}

function check(value: unknown, reason: string): asserts value {
  if (!value) throw new Error(reason)
}

function near(actual: number, expected: number, tolerance = 1e-6) {
  check(Math.abs(actual - expected) <= tolerance, `expected ${expected}, got ${actual}`)
}

export function block(cad: Cad, radius: number) {
  const id = cad.cut()
  check(id, 'cut failed')
  const volume = 6000 - 10 * Math.PI * radius ** 2
  const inspect = () => {
    const stats = cad.stats(id)
    check(stats, 'missing body')
    near(stats.volume, volume, 1e-5)
    const m = cad.measure(id)
    check(m, 'measurement failed')
    near(m.distance, 30)
    for (const [i, p] of [m.first, m.second].entries()) {
      near(p[0], i * 30)
      check(p[1] >= -1e-6 && p[1] <= 20 + 1e-6 && p[2] >= -1e-6 && p[2] <= 10 + 1e-6, 'bounds')
    }
    near(Math.hypot(...m.first.map((x, i) => x - m.second[i])), m.distance)
    return stats.volume
  }
  const actual = inspect()
  let previous = 0
  let curved = 0
  for (const d of [0.2, 0.01]) {
    const mesh = cad.mesh(id, d)
    check(mesh, 'mesh failed')
    const {positions, indices, faceOffsets} = mesh
    check(positions instanceof Float32Array && indices instanceof Uint32Array, 'typed buffers')
    check(positions.length % 3 === 0 && positions.every(Number.isFinite), 'positions')
    check(indices.length % 3 === 0 && indices.every(i => i < positions.length / 3), 'indices')
    check(faceOffsets.length === 8 && faceOffsets[0] === 0 && faceOffsets[7] === indices.length, '7 faces')
    let wall = 0
    for (let i = 1; i < faceOffsets.length; ++i) {
      const count = faceOffsets[i] - faceOffsets[i-1]
      check(count > 0 && count % 3 === 0, 'face group')
      const group = indices.subarray(faceOffsets[i-1], faceOffsets[i])
      if (group.every(j => Math.abs(Math.hypot(positions[3*j]-15, positions[3*j+1]-10)-radius) < 1e-4))
        wall = count
    }
    check(indices.length > previous && wall > curved, 'refine the cylindrical face')
    previous = indices.length
    curved = wall
    inspect()
  }
  check(cad.release(id) && !cad.release(id) && cad.stats(id) === null, 'released handle')
  return {actual, id}
}

export function exercise(cad: Cad, radius: number, progress: (label: string) => void) {
  progress('cut, measure, mesh')
  const {actual, id} = block(cad, radius)
  const step = cad.exportFixture()
  check(step.includes('ISO-10303-21'), 'missing STEP')
  progress('malformed STEP')
  check(!cad.openStep('ISO-10303-21;\nHEADER;\nBROKEN;'), 'accepted malformed STEP')
  const fresh = cad.cut()
  check(fresh && fresh !== id && !cad.measure(id) && cad.measure(fresh), 'stale ID alias')
  cad.close()
  check(!cad.stats(fresh) && !cad.live(), 'closed handle')
  let peak = cad.heapBytes()
  for (let i = 0; i < 100; ++i) {
    progress(`STEP cycle ${i}`)
    const part = cad.openStep(step)
    const data = cad.stats(part)
    check(data && data.definitions === 1 && data.offsets.length === 2, 'shared definition')
    near(data.volume, 48, 1e-5)
    near(Math.min(...data.offsets), 0)
    near(Math.max(...data.offsets), 12)
    const mesh = cad.mesh(part, 0.2)
    check(mesh, 'missing STEP mesh')
    const xs = mesh.positions.filter((_, j) => j % 3 === 0)
    near(Math.min(...xs), 0)
    near(Math.max(...xs), 14)
    if (i % 2) check(cad.release(part), 'missing instance')
    cad.close()
    check(cad.live() === 0 && !cad.stats(part), 'retained instance')
    peak = Math.max(peak, cad.heapBytes())
  }
  return {actual, step, peak, live: cad.live(), build: cad.version()}
}

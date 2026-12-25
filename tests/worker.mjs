import { start, exercise, block } from './probe.mjs'

const node = typeof process !== 'undefined' && process.versions?.node
const port = node ? (await import('node:worker_threads')).parentPort : self
const progress = label => port.postMessage({label})

async function run({data}) {
  try {
    progress('initialization')
    const t = performance.now()
    const cad = await start()
    const init = performance.now() - t
    let result
    if (data.mode === 'start') result = {init}
    else if (data.mode === 'edit') result = block(cad, data.radius)
    else result = exercise(cad, data.radius, progress)
    port.postMessage({result})
  } catch (error) {
    port.postMessage({error: String(error?.stack ?? error)})
  }
}
if (node) port.once('message', data => run({data}))
else self.onmessage = run

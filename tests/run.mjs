import { Worker } from 'node:worker_threads'
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { brotliCompressSync, constants } from 'node:zlib'
import { chromium } from 'playwright'

const dir = resolve(process.argv[2])
const mode = process.argv[3] ?? 'check'
const radius = Number(process.argv[4] ?? 2)
const file = name => join(dir, name)

async function nodeWorker(mode) {
  const worker = new Worker(file('worker.mjs'))
  let timer
  try {
    return await new Promise((ok, fail) => {
      const watchdog = label => {
        clearTimeout(timer)
        timer = setTimeout(() => fail(new Error('Node timeout in ' + label)), 30000)
      }
      watchdog('worker bootstrap')
      worker.on('error', fail)
      worker.on('exit', code => fail(new Error('worker exited ' + code)))
      worker.on('message', msg => {
        if (msg.label) watchdog(msg.label)
        else if (msg.error) fail(new Error(msg.error))
        else ok(msg.result)
      })
      worker.postMessage({radius, mode})
    })
  } finally {
    clearTimeout(timer)
    await worker.terminate()
  }
}

async function browserWorker() {
  const browser = await chromium.launch()
  try {
    const context = await browser.newContext({offline: true, serviceWorkers: 'block'})
    const origin = 'https://local.invalid/'
    const assets = ['occt.mjs', 'worker.mjs', 'probe.mjs', 'occt.wasm']
    await context.route('**/*', route => {
      const url = route.request().url()
      if (url === origin) return route.fulfill({body: '<!doctype html>', contentType: 'text/html'})
      const name = assets.find(n => url === origin + n)
      if (!name) return route.abort()
      return route.fulfill({path: file(name), contentType: name.endsWith('wasm')
        ? 'application/wasm' : 'text/javascript'})
    })
    const page = await context.newPage()
    await page.goto(origin)
    const result = await page.evaluate(radius => new Promise((ok, fail) => {
      const worker = new Worker('./worker.mjs', {type: 'module'})
      let timer
      const watchdog = label => {
        clearTimeout(timer)
        timer = setTimeout(() => fail(new Error('Chromium timeout in ' + label)), 30000)
      }
      watchdog('worker bootstrap')
      worker.onerror = event => fail(new Error(event.message))
      worker.onmessage = ({data}) => {
        if (data.label) return watchdog(data.label)
        clearTimeout(timer)
        worker.terminate()
        if (data.error) fail(new Error(data.error))
        else ok(data.result)
      }
      worker.postMessage({radius})
    }), radius)
    return {version: browser.version(), ...result}
  } finally {
    await browser.close()
  }
}

function summarize(samples) {
  const sorted = [...samples].sort((a, b) => a-b)
  const mid = Math.floor(samples.length / 2)
  return {median: (sorted[mid] + sorted[(samples.length-1)>>1]) / 2,
    p95: sorted[Math.ceil(samples.length * .95)-1], samples}
}

async function benchmark() {
  const init = []
  for (let i = 0; i < 10; ++i) init.push((await nodeWorker('start')).init)
  const {start} = await import(pathToFileURL(file('probe.mjs')))
  const cad = await start()
  const shared = resolve(process.argv[5])
  if (!existsSync(shared)) writeFileSync(shared, cad.exportFixture())
  const input = readFileSync(shared)
  const times = {import: [], cut: [], mesh: [], export: [], total: []}
  let heap = 0
  for (let i = -5; i < 30; ++i) {
    const t0 = performance.now()
    const assembly = cad.openStep(input)
    const t1 = performance.now()
    const id = cad.cut()
    const t2 = performance.now()
    const coarse = cad.mesh(id, .2)
    const fine = cad.mesh(id, .01)
    const t3 = performance.now()
    const step = cad.exportFixture()
    const t4 = performance.now()
    if (!assembly || !id || !coarse || !fine || !step) throw new Error('invalid benchmark')
    cad.close()
    heap = Math.max(heap, cad.heapBytes())
    if (i < 0) continue
    times.import.push(t1-t0)
    times.cut.push(t2-t1)
    times.mesh.push(t3-t2)
    times.export.push(t4-t3)
    times.total.push(t4-t0)
  }
  const rssKiB = process.resourceUsage().maxRSS
  const wasm = readFileSync(file('occt.wasm'))
  const brotli = brotliCompressSync(wasm, {params: {[constants.BROTLI_PARAM_QUALITY]: 6}})
  const report = {node: process.version, heap, rssKiB, raw: wasm.length, brotli6: brotli.length,
    timingsMs: Object.fromEntries(Object.entries({...times, init}).map(([k,v]) => [k, summarize(v)]))}
  writeFileSync(file('benchmark.json'), JSON.stringify(report, null, 2))
  console.log({median: report.timingsMs.total.median, heap, rssKiB, raw: wasm.length, brotli6: brotli.length})
}

if (mode === 'coverage') {
  for (const [name, result] of [['node', await nodeWorker(mode)], ['browser', await browserWorker()]]) {
    const {outputs, ...report} = result
    mkdirSync(file(name), {recursive: true})
    for (const [ext, bytes] of Object.entries(outputs)) {
      writeFileSync(join(dir, name, 'result.' + ext), bytes)
    }
    console.log(name, report)
    writeFileSync(file(name + '.json'), JSON.stringify(report))
  }
} else if (mode === 'bench') {
  await benchmark()
} else {
  const {step, ...node} = await nodeWorker(mode)
  console.log({node})
  if (mode === 'check') {
    writeFileSync(file('assembly.step'), step)
    const {step: browserStep, ...browser} = await browserWorker()
    console.log({browser})
    writeFileSync(file('browser.step'), browserStep)
    writeFileSync(file('checks.json'), JSON.stringify({node, browser}))
  }
}

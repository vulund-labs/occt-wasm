# Use the runtime offline

Keep occt.mjs and occt.wasm together. Import the module in Node 24+ or a browser ES module worker with SIMD and WebAssembly exceptions. Serve the local files with the WASM MIME type application/wasm in a browser. TypeScript users can use the bundled NodeNext declarations.

```js
import load from './occt.mjs'
const occt = await load()
occt.initResources()
console.log(occt.version())
const part = occt.openStep(occt.exportFixture())
if (!part) throw new Error('STEP import failed')
try {
  console.log(occt.stats(part), occt.mesh(part, 0.1)?.indices.length)
} finally {
  occt.release(part)
  occt.close()
}
```

- `version()` reports occt, vulund, emscripten, architecture, simd and optimization.
- `initResources()` configures embedded resources. `openStep(bytes)` imports STEP into a new model, returning zero on failure. `exportFixture()` generates STEP for a fixed two-instance assembly.
- `cut()` creates the example drilled block. `measure(id)` checks its end faces. Neither operation edits imported geometry.
- `stats(id)` reports volume, instance offsets and definition count. `mesh(id, deflection)` returns copied positions, triangle indices and face offsets. Inspection can return null.
- `release(id)` frees one model. `close()` frees all. `live()` counts current handles and `heapBytes()` reports the WASM heap size.

Treat inputs as trusted and isolate expensive calls in a disposable worker. The runtime is a small example API. Link your own C++ operations against the matching SDK for the other toolkits. See NOTICE.md for sources and relinking.

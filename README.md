# OCCT for WebAssembly

Build Open CASCADE Technology once and link your own C++ operations into a WebAssembly module. Edit a consumer source file and Ninja recompiles that file and relinks the module. JavaScript loads the result locally.

The default is `-Os`. See the [comparison and raw measurements](benchmarks/README.md) for the selection and its limits.

## Use the prebuilt SDK

Open [Build and verify SDK](https://github.com/vulund-labs/occt-wasm/actions/workflows/sdk.yml), choose a successful main build and download the **occt-wasm-sdk** artifact. [GitHub requires sign-in for Actions downloads](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts). Unzip the artifact into `out/`. Verify the archive against its SHA-256 sidecar before extraction. Skip the OCCT build and follow [Link a C++ consumer](#link-a-c-consumer) with a matching Emscripten toolchain.

## Source and rights

The build retrieves [official OCCT](https://github.com/Open-Cascade-SAS/OCCT) at the immutable revision in [dependencies.lock.json](dependencies.lock.json). OCCT is distributed under the [GNU LGPL v2.1](https://github.com/Open-Cascade-SAS/OCCT/blob/V8_0_2/LICENSE_LGPL_21.txt) with the [OCCT exception](https://github.com/Open-Cascade-SAS/OCCT/blob/V8_0_2/OCCT_LGPL_EXCEPTION.txt). The SDK carries these notices. See [source and relinking](NOTICE.md) before redistribution.

Original Vulund Labs code is licensed under [Apache 2.0](LICENSE).

## Build

Activate Emscripten 6.0.12 and install Python 3.12+, CMake 3.25+ and Ninja on Linux or macOS. The lock records the exact [emsdk](https://github.com/emscripten-core/emsdk) revision and a Linux image digest. From the matching emsdk checkout, run `./emsdk install 6.0.12`, `./emsdk activate 6.0.12` and `source ./emsdk_env.sh`. Then return here.

```sh
python3 tools/sdk.py -j 4
cd out
shasum -a 256 -c occt-wasm-0.1.0-Os.tar.gz.sha256
tar -xzf occt-wasm-0.1.0-Os.tar.gz
```

The first build downloads the pinned archive. Later builds verify and reuse the SDK under `.cache/`. Keep that directory private to trusted builds. A damaged entry fails verification. Move it aside to rebuild. Each profile (O2, O3 or Os) has a separate key. Cold builds run in sequence on a single Linux runner. The candidate artifacts contain the archive, checksum and timing report.

## Link a C++ consumer

Extract the checked archive anywhere. Install Node 24+ and npm for the TypeScript compiler used by Emscripten during linking. Set `OcctWasm_DIR` to the directory containing its CMake package. This example uses the archive extracted under `out` above. From the repository root run

```sh
npm ci --ignore-scripts
export PATH="$PWD/node_modules/.bin:$PATH"
export SDK="$PWD/out/occt-wasm-0.1.0-Os"
emcmake cmake -S examples/consumer -B build -G Ninja \
  -DOcctWasm_DIR="$SDK/lib/cmake/OcctWasm"
cmake --build build
```

For shorter edit cycles, add `-DFAST_LINK=ON` to the configure command. This uses `-O1` at the final link only. The SDK and consumer objects keep their optimization flags. The resulting development WASM is larger. Set it back to `OFF` for measurement or distribution.

Load the module in Node or an ES module worker. Keep the generated `cad.mjs` and `cad.wasm` together. Copy `cad.d.ts` to `cad.d.mts` beside them for TypeScript's NodeNext resolver.

```js
import load from './build/cad.mjs'

const cad = await load()
cad.initResources()
const id = cad.cut()
if (!id) throw new Error('Boolean operation failed')
try {
  console.log(cad.stats(id), cad.measure(id))
  const mesh = cad.mesh(id, 0.01)
  if (!mesh) throw new Error('Tessellation failed')
  console.log(mesh.indices.length / 3)
} finally {
  cad.release(id)
}
```

The sample cuts a centered through hole in a 30 × 20 × 10 mm block. `measure` selects its two x-end faces and returns the distance in mm and both witnesses. `stats` reports exact volume in mm³. `mesh` returns owned typed arrays with one index interval per face. Positions are XYZ triples. Face i covers `indices.subarray(faceOffsets[i], faceOffsets[i + 1])`.

`openStep(bytes)` reads a local STEP file. `exportFixture()` produces the two-instance control assembly. The example summarizes direct component references and x offsets. It does not reconstruct a full product tree or edit arbitrary assemblies. A failed creation returns zero. Failed queries and released IDs return null. IDs belong to one module instance. Release them after use or call `close()` to invalidate all live handles. Run one module per worker and enforce time and input limits when processing external files.

### Add an operation

1. Declare a function in [model.hpp](examples/consumer/model.hpp) and implement it in [operations.cpp](examples/consumer/operations.cpp). A new source file also belongs in the example CMake target.
2. Expose it in [bindings.cpp](examples/consumer/bindings.cpp) with an Embind function. Use the existing registry for model lifetimes and copy any borrowed mesh views before returning.
3. Run `cmake --build build -v`. A change to just the implementation recompiles one object and relinks the final module. An edit to a shared header can recompile multiple objects.

For a separate project use `find_package(OcctWasm CONFIG REQUIRED)` and `target_link_libraries(your_target PRIVATE OcctWasm::SDK)`. The target supplies C++17, wasm32 SIMD, exception flags and static archives. The linker resolves referenced members and drops unused code. The SDK covers primitive modeling, booleans, healing, meshing, XCAF, STEP and their dependencies. It omits Draw and OpenGL rendering. Use a matching Emscripten toolchain. Keep browser or desktop code outside the producer cache.

## Verify and benchmark

Run `python3 tests/cache.py` with Emscripten active. To check an archive in a fresh directory with local tools, install Chromium with `npx playwright install chromium` after npm setup. Then run

```sh
python3 tests/verify.py out/occt-wasm-0.1.0-Os.tar.gz out/Os --bench
sh tests/readback.sh out/Os/bin
```

The final command needs a native OCCT installation. On Ubuntu 24.04 install `libocct-data-exchange-dev`. On macOS set `OCCT_PREFIX` to a native OCCT 8 installation.

On Linux with Docker, `sh tools/check.sh out Os` provisions the test image and runs verification with networking disabled. The runner receives the consumer sources, verification scripts and compressed SDK. It cannot see the producer's OCCT checkout. The browser worker uses Playwright's local route interception for every asset.

To compare releases, run **Cold SDK builds** on main, then run **Compare candidates** with its successful run ID. Alternatively build O2, O3 and Os sequentially in a clean checkout with identical parallelism and run `sh tools/check.sh out O2 O3 Os` with a fresh output directory containing those three archives and their sidecars.

- Check volume, two witnesses, cylindrical mesh refinement, STEP shared instances and native readback before comparing results. Exercise 100 STEP open, inspect and close cycles in each runtime and require zero live handles after every close.
- Measure ten fresh Node worker module initializations. Use the same generated STEP input for every profile. Warm up five times, then take thirty samples of import, cut, two mesh resolutions and export. The total spans those four phases. Time five implementation edits separately and require one compilation and one link each.
- Report median and nearest-rank p95, peak linear memory, peak Node RSS, archive bytes and raw and Brotli quality 6 WASM bytes. The SDK archive is a developer download. The final application's WASM size depends on which operations it links.
- Among correct builds within 5% of the fastest median total, choose the smallest Brotli payload. Repeat close measurements before changing the default.

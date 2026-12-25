# Release history

## occt-8.0.2-vulund-0.2.0

OCCT 8.0.2, Vulund SDK 0.2.0, Emscripten 6.0.12. The wasm32 build uses SIMD and WebAssembly exceptions, static archives and one thread. Rebuild C++ consumers with the matching SDK and compiler.

- Nine more C++ toolkits support fillets, chamfers, offsets, prismatic features, explicit meshing, coordinate conversion, IGES, STL, OBJ and uncompressed glTF/GLB. Includes pinned RapidJSON. Draco is disabled.
- Public SDK downloads in two formats and an ES module runtime with TypeScript declarations. The demonstration runtime offers version information, STEP import, tessellation, inspection, a drilled block and a generated STEP fixture. It cannot edit or export arbitrary imported models. Expanded operations require a custom C++ consumer.
- Existing SDK consumers can keep linking OcctWasm::SDK. The sample now emits occt.mjs and occt.wasm in place of cad.mjs and cad.wasm.

## v0.1.0

OCCT 8.0.2, Vulund SDK 0.1.0. The initial SDK-only release includes 24 archives.

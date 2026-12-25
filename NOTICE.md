# Source and relinking

OCCT for WebAssembly
Copyright Vulund Labs

Original SDK code and examples are licensed under Apache 2.0.

Open CASCADE Technology is copyright Open CASCADE SAS and contributors. The source archive URL, revision and SHA-256 are in dependencies.lock.json. The SDK includes LICENSE_LGPL_21.txt and OCCT_LGPL_EXCEPTION.txt. Preserve the upstream copyright and license notices. The default build uses unmodified OCCT source. The build settings in cmake/kernel.cmake suppress POSIX signal conversion for WebAssembly.

To rebuild with modified OCCT, retrieve the locked source, place your changes as unified diffs in patches/ in lexical order, rebuild the SDK and configure a fresh consumer build against that installation. Retain the consumer sources or relinkable objects, toolchain, settings and notices needed to reproduce a combined module. Review the applicable license terms before distributing combined works.

The build uses [Emscripten](https://github.com/emscripten-core/emscripten/blob/6.0.12/LICENSE). The SDK contains OCCT static libraries, separate from the final application runtime.

Design references include [Moket](https://github.com/moket-io/occt-wasm/tree/45ebaa368fc01347d4275cc6e007223a5ff91367) and [Andy Mai](https://github.com/andymai/occt-wasm/tree/v5.28.0). No implementation files from either project are included.

RapidJSON headers come from [Tencent/rapidjson](https://github.com/Tencent/rapidjson/tree/297637bc0a0f00dc504dbc1a47ebdaa577f8ae19/include/rapidjson). See RapidJSON-license.txt for the MIT license and third-party notices including BSD terms for msinttypes. The SDK excludes bin/jsonchecker. The exact revision and archive checksum are in dependencies.lock.json.

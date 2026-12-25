# OCCT for WebAssembly

Build Open CASCADE Technology once and link your own C++ operations into a WebAssembly module. Edit a consumer source file and Ninja recompiles that file and relinks the module. JavaScript loads the result locally.

## Source and rights

The build retrieves [official OCCT](https://github.com/Open-Cascade-SAS/OCCT) at the immutable revision in [dependencies.lock.json](dependencies.lock.json). OCCT is distributed under the [GNU LGPL v2.1](https://github.com/Open-Cascade-SAS/OCCT/blob/V8_0_2/LICENSE_LGPL_21.txt) with the [OCCT exception](https://github.com/Open-Cascade-SAS/OCCT/blob/V8_0_2/OCCT_LGPL_EXCEPTION.txt). The SDK carries these notices. See [source and relinking](NOTICE.md) before redistribution.

Original Vulund Labs code is licensed under [Apache 2.0](LICENSE).

## Build

Activate Emscripten 6.0.12 and install Python 3.12+, CMake 3.25+ and Ninja on Linux or macOS. The lock records the exact [emsdk](https://github.com/emscripten-core/emsdk) revision and a Linux image digest. From the matching emsdk checkout, run `./emsdk install 6.0.12`, `./emsdk activate 6.0.12` and `source ./emsdk_env.sh`. Then return here.

```sh
python3 tools/sdk.py --profile O2 -j 4
cd out
shasum -a 256 -c occt-wasm-0.1.0-O2.tar.gz.sha256
tar -xzf occt-wasm-0.1.0-O2.tar.gz
```

The first build downloads the pinned archive. Later builds verify and reuse the SDK under `.cache/`. Keep that directory private to trusted builds. A damaged entry fails verification. Move it aside to rebuild. Each profile (O2, O3 or Os) has a separate key. Cold builds run in sequence on a single Linux runner. The candidate artifacts contain the archive, checksum and timing report.

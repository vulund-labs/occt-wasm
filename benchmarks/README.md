# Drilled block and STEP benchmark

The [cold builds](https://github.com/vulund-labs/occt-wasm/actions/runs/51849070095) ran sequentially with four build jobs on one Linux runner. The [offline comparison](https://github.com/vulund-labs/occt-wasm/actions/runs/51850951067) consumed those exact archives sequentially on a second Linux runner. All three passed the same geometry, lifetime, offline, compatibility and incremental tests. Native OCCT read back two shared solids at x offsets 0 and 12 mm.

| Profile | Cold build | Median edit | Init median | Workload median | Workload p95 | WASM bytes | Brotli bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| [O2](O2.json) | 308 s | 33.89 s | 80.64 ms | 36.24 ms | 61.18 ms | 14,976,795 | 4,034,547 |
| [O3](O3.json) | 308 s | 63.53 s | 64.45 ms | 35.69 ms | 55.18 ms | 15,058,211 | 4,093,801 |
| [Os](Os.json) | 282 s | 35.00 s | 57.88 ms | 26.24 ms | 61.24 ms | 10,863,116 | 3,551,185 |

**Os** had the smallest compressed payload and the lowest median workload in this run. O3 had a lower p95, and O2 had slightly faster release edits. The [selection rule](../README.md#verify-and-benchmark) uses the median and compressed size. Timings depend on host load and workload. For example, [a separate O2 check](https://github.com/vulund-labs/occt-wasm/actions/runs/51850330598) on another runner measured 23.28 ms. These numbers do not establish a universal speed ranking.

The runtime runner reported four logical CPUs on AMD EPYC 7763 and initial load averages of 0.20, 0.11 and 0.04. The toolchain was Emscripten 6.0.12 and OCCT 8.0.2. Node 24.19.0 timed the workload and Chromium 156.0.8078.4 checked the same model in a worker. The workload imports the [same generated assembly](shared.step), cuts a block, meshes at two resolutions and exports the assembly. Timings use milliseconds except for edits and cold builds, which use seconds. Heap values are bytes and process peak RSS is KiB. See the [summary](summary.json) for archive sizes, hashes and memory. Linked profile files contain the raw samples.

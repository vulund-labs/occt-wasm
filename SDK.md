# Use the C++ SDK offline

Activate the Emscripten version in dependencies.lock.json with its wasm32 system libraries provisioned. Install CMake 3.25+, Ninja and Node 24+. Set SDK to the absolute extracted directory containing lib and include. In your own project, write a CMakeLists.txt like this.

```cmake
cmake_minimum_required(VERSION 3.25)
project(MyOperations LANGUAGES CXX)
find_package(OcctWasm CONFIG REQUIRED)
add_executable(operations main.cpp)
target_link_libraries(operations PRIVATE OcctWasm::SDK)
target_compile_options(operations PRIVATE -Os -DNDEBUG)
target_link_options(operations PRIVATE -Os -sALLOW_MEMORY_GROWTH=1 -sSTACK_SIZE=8388608)
```

For a smoke test use the following main.cpp.

```cpp
#include <BRepPrimAPI_MakeBox.hxx>
int main() { return BRepPrimAPI_MakeBox(2, 3, 4).Shape().IsNull(); }
```

```sh
emcmake cmake -S . -B build -G Ninja -DOcctWasm_DIR="$SDK/lib/cmake/OcctWasm"
cmake --build build
node build/operations.js
```

Change main.cpp and repeat the build. For exchange support embed OcctWasm_RESOURCES as /occt and initialize resource paths as in examples/consumer. See NOTICE.md for source and relinking details.
